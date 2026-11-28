"""Installing and publishing the app, as steps for the same ADW harness. Run on Dad's computer."""
from __future__ import annotations

import json
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

from .interfaces import ICommandRunner, IPlanStore
from .kit import PACKAGE, REPO, Settings
from .operations import Context, Step

UNIT = "dad-home.service"
SEED = [("completed", "Set up Dad's computer on the Bridge"),
        ("in_progress", "New home page for Dad's computer: Notes, Terminal, Worker Q, SSH, PC Monitor, Debugger"),
        ("current", "Turn on the https web address"),
        ("current", "Dad tries transcribing a first note")]


def _must(runner: ICommandRunner, args: list[str], timeout: float = 60) -> str:
    code, out = runner.run(args, timeout)
    if code != 0:
        raise RuntimeError(f"{' '.join(args[:3])} failed: {out[-700:]}")
    return out


def install_steps(runner: ICommandRunner, settings: Settings, plan: IPlanStore) -> list[Step]:
    python = str(settings.whisper_python)

    def venv(context: Context) -> str:
        if not settings.whisper_python.is_file():
            _must(runner, [sys.executable, "-m", "venv", str(settings.home / "venv")], 120)
        _must(runner, [python, "-m", "pip", "install", "--quiet", "--only-binary=:all:",
                       "faster-whisper==1.2.1", "av>=14,<17"], 900)     # av 19 breaks faster-whisper 1.2.1
        return "faster-whisper is installed in its own venv"

    def model(context: Context) -> str:
        _must(runner, [python, str(PACKAGE / "whisper_worker.py"), settings.model, "--download"], 900)
        return f"speech model {settings.model} is on this computer"

    def prove(context: Context) -> str:
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / "silence.wav"
            with wave.open(str(sample), "wb") as audio:
                audio.setparams((1, 2, 16000, 16000, "NONE", "NONE"))
                audio.writeframes(bytes(32000))
            _must(runner, [python, str(PACKAGE / "whisper_worker.py"), settings.model, str(sample)], 600)
        return "a one-second recording was decoded and transcribed"

    def seed(context: Context) -> str:
        if plan.list():
            return "the plan already has items; left alone"
        for state, title in SEED:
            plan.add(title, state)
        return f"started the plan with {len(SEED)} items"

    def unit(context: Context) -> str:
        path = Path.home() / ".config/systemd/user" / UNIT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[Unit]\nDescription=Dad's computer home page (loopback "
                        f":{settings.port})\nAfter=default.target\n\n[Service]\n"
                        f"WorkingDirectory={REPO / 'adws'}\nExecStart={sys.executable} -m dad_home.service\n"
                        "Environment=PYTHONUNBUFFERED=1\nRestart=on-failure\nRestartSec=5\n\n"
                        "[Install]\nWantedBy=default.target\n", encoding="utf-8")
        _must(runner, ["systemctl", "--user", "daemon-reload"])
        _must(runner, ["systemctl", "--user", "enable", UNIT])
        _must(runner, ["systemctl", "--user", "restart", UNIT])
        return f"{UNIT} is enabled and restarted"

    def health(context: Context) -> str:
        base = f"http://127.0.0.1:{settings.port}"
        paths = ["/", "/dad/api/page/monitor", "/dad/api/page/queue", "/dad/api/page/ssh", "/od/api/health",
                 "/od/dist/bundle.js", "/api/adw-debugger/feed", "/vendor/adw-run-sequence/adw-run-sequence.js"]
        for attempt in range(20):
            try:
                urllib.request.urlopen(base + "/", timeout=2).close()
                break
            except OSError:
                time.sleep(0.5)
        for path in paths:
            with urllib.request.urlopen(base + path, timeout=20) as answer:
                body = answer.read()
            if path.endswith("/feed") and not json.loads(body).get("ok"):
                raise RuntimeError("the ADW feed cannot read the trace")
        context["line"] = f"installed: {len(paths)} pages and services answer on {base}"
        return context["line"]

    return [Step("install_transcription", "Install local speech-to-text without sudo, in a private venv.", venv),
            Step("fetch_speech_model", "Download the Whisper model once, so Notes works straight away.", model),
            Step("prove_transcription", "Decode and transcribe a sample, so a broken library cannot pass install.",
                 prove),
            Step("start_plan", "Put today's work on the Plan for Today page.", seed),
            Step("start_service", "Run the app as a user service that comes back after a reboot.", unit),
            Step("check_health", "Prove every page and both debugger services answer.", health)]


def publish_steps(runner: ICommandRunner, settings: Settings) -> list[Step]:
    def look(context: Context) -> str:
        status = json.loads(_must(runner, ["tailscale", "serve", "status", "--json"]) or "{}")
        context["name"] = json.loads(_must(runner, ["tailscale", "status", "--json"]))["Self"]["DNSName"].rstrip(".")
        if any((status.get("AllowFunnel") or {}).values()):
            raise RuntimeError("Funnel is on, so this computer is open to the public internet; turn it off first")
        context["done"] = False
        for entry in (status.get("Web") or {}).values():
            proxy = (entry.get("Handlers") or {}).get("/", {}).get("Proxy", "")
            if proxy and not proxy.endswith(f":{settings.port}"):
                raise RuntimeError(f"the address already serves {proxy}; not replacing it")
            context["done"] = context["done"] or bool(proxy)
        return f"the address will be https://{context['name']}/"

    def serve(context: Context) -> str:
        if context["done"]:
            context["line"] = f"already published for your Tailscale devices only: https://{context['name']}/"
            return context["line"]
        code, out = runner.run(["tailscale", "serve", "--bg", str(settings.port)], 40)
        if code != 0:
            raise RuntimeError(f"Tailscale refused. Run once on Dad's computer: sudo tailscale serve --bg {settings.port}  "
                               f"then run this ADW again to confirm it. ({out[-200:].strip()})")
        context["line"] = f"published for your Tailscale devices only: https://{context['name']}/"
        return context["line"]

    return [Step("check_address", "Make sure nothing else is already published at this computer's name.", look),
            Step("publish_https", "Serve the app over https to the tailnet only, never to the public internet.", serve)]
