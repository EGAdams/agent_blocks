"""Put a reviewed sequence-diagram build live on Dad's computer, with the old one back if the service is not well.

The staged files sit in the app's own `staging/adw-run-sequence/` folder; an ADW takes no path from its caller.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from .interfaces import ICommandRunner
from .operations import Context, Step

FILES = ("adw-run-sequence.js", "adw-run-sequence.css")
UNIT = "object-inspector.service"
BASE = "http://127.0.0.1:8790"


def http(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=15) as answer:
        return answer.read()


class DebuggerRelease:
    def __init__(self, runner: ICommandRunner, staged: Path, live: Path, backups: Path,
                 fetch: Callable[[str], bytes] = http, wait: Callable[[float], None] = time.sleep) -> None:
        self._runner, self._staged, self._live, self._backups = runner, staged, live, backups
        self._fetch, self._wait = fetch, wait

    def steps(self) -> list[Step]:
        return [Step("check_build", "Both staged files exist and the inspector's own tests pass.", self._check),
                Step("keep_old", "Copy the live files aside before touching them.", self._keep),
                Step("install_and_prove", "Install, restart the inspector, and check it serves the new build; "
                                          "otherwise put the old one back.", self._install)]

    def _must(self, args: list[str], timeout: float = 120) -> None:
        code, out = self._runner.run(args, timeout)
        if code != 0:
            raise RuntimeError(f"{' '.join(args[-2:])} failed: {out[-600:]}")

    def _check(self, context: Context) -> str:
        for name in FILES:
            if not (self._staged / name).is_file() or not (self._staged / name).stat().st_size:
                raise RuntimeError(f"nothing staged: {name} is missing or empty")
        root = Path(__file__).resolve().parents[2] / "lancedb_memory" / "object_trace" / "tests"
        for test in ("test_object_trace.py", "test_sssf_reader_handles.py"):
            self._must([sys.executable, str(root / test)])
        return "the staged build is complete and the inspector tests pass"

    def _keep(self, context: Context) -> str:
        folder = self._backups / datetime.now().strftime("%Y%m%dT%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            shutil.copy2(self._live / name, folder / name)
        context["backup"] = folder
        return f"old files kept in {folder.name}"

    def _put(self, source: Path) -> None:
        for name in FILES:
            part = self._live / (name + ".new")
            shutil.copyfile(source / name, part)
            part.replace(self._live / name)

    def _install(self, context: Context) -> str:
        try:
            self._put(self._staged)
            self._must(["systemctl", "--user", "restart", UNIT])
            self._healthy()
        except Exception as error:
            self._put(context["backup"])
            self._runner.run(["systemctl", "--user", "restart", UNIT], 60)
            raise RuntimeError(f"not healthy, the old build was put back: {error}") from error
        context["line"] = "the new sequence diagram is live and the inspector is healthy"
        return context["line"]

    def _healthy(self) -> None:
        for attempt in range(20):
            try:
                if not json.loads(self._fetch(f"{BASE}/api/health")).get("ok"):
                    raise RuntimeError("health is not ok")
                break
            except (OSError, ValueError):
                if attempt == 19:
                    raise
                self._wait(0.5)
        for name in FILES:
            if self._fetch(f"{BASE}/vendor/adw-run-sequence/{name}") != (self._staged / name).read_bytes():
                raise RuntimeError(f"the inspector does not serve the new {name}")
