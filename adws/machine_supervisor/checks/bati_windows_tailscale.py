"""Command check: is BATI's *Windows* Tailscale running, and can this WSL still reach Windows as admin? Exit 0 = yes.

Run by `adw_machine_watch.py` as a `command` check (cron, no model, stdlib only). It repairs, and tells EG.

Why it exists: on 2026-12-22 BATI's Windows browser could not open the dashboard on SQMC while every check
here passed, because the checks watch this WSL's tailscaled, not the Windows client. The Windows client was
stuck in `NoState` ("Tailscale is starting"): unattended mode was off and no Tailscale window was open, so each
time a client disconnected the "desktop-sessions" extension set WantRunning=false. `tailscale set --unattended`
then `tailscale up` fixed it.

Three things are looked at, one line each, so the failure line names the blocker:
  * state     `tailscale.exe status --json` (works unelevated through WSL interop) says Running
  * sqmc      SQMC's tailnet address is an online peer
  * admin     the dedicated SSH key still opens an elevated PowerShell on Windows, and `ForceDaemon` is true
              (the "unattended" setting; if it is false the fault comes back the next time a client closes)

Self-repair (EG, 2026-12-22): when the client is not Running or unattended mode is off, and the admin channel
works, it runs exactly one fixed command over that channel -- `tailscale set --unattended` then `tailscale up`
-- and looks again. Nothing else is ever run: no logout, no reinstall, no text from outside this file. At most
one attempt per REPAIR_COOLDOWN. EG gets a mail through `adw_machine_mail.py` (the configured recipient only)
when a repair worked, and when one is needed but cannot be done; the second is sent at most once per
MAIL_COOLDOWN so a fault that stays does not mail every two minutes. A repaired run exits 0; the mail is
started detached because the Gmail connector can take longer than this check's own timeout.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

TAILSCALE = "/mnt/c/Program Files/Tailscale/tailscale.exe"
SQMC_IP = "100.102.209.100"
KEY = Path.home() / ".ssh/id_ed25519_bati_admin"
WINDOWS_USER = "NewUser"
CALL_TIMEOUT = 20
STATE = Path.home() / ".local/state/bati_windows_tailscale.json"
REPAIR_COOLDOWN = 10 * 60
MAIL_COOLDOWN = 6 * 3600
SETTLE = 12                       # seconds for Tailscale to come up after `up`
MAIL_ADW = Path(__file__).resolve().parents[2] / "adw_machine_mail.py"
MAIL_PYTHON = Path.home() / "agent_blocks/lancedb_memory/.venv/bin/python"
TS_WIN = "C:\\Program Files\\Tailscale\\tailscale.exe"
PREFS_CMD = f"powershell -NoProfile -Command \"& '{TS_WIN}' debug prefs\""
REPAIR_CMD = f"powershell -NoProfile -Command \"& '{TS_WIN}' set --unattended; Start-Sleep 3; & '{TS_WIN}' up\""


def state_line(status: dict) -> tuple[bool, str]:
    """`tailscale status --json` -> (ok, sentence)."""
    backend = status.get("BackendState", "unknown")
    return backend == "Running", f"state: Windows Tailscale is {backend}"


def sqmc_line(status: dict) -> tuple[bool, str]:
    for peer in (status.get("Peer") or {}).values():
        if SQMC_IP in (peer.get("TailscaleIPs") or []):
            online = bool(peer.get("Online"))
            return online, f"sqmc: {peer.get('HostName', 'SQMC')} is {'online' if online else 'offline'} from Windows"
    return False, "sqmc: not in the Windows peer list"


def admin_line(prefs: dict | None) -> tuple[bool, str]:
    """`tailscale debug prefs` read over the admin SSH channel (None = it could not be read) -> (ok, sentence)."""
    if prefs is None:
        return False, "admin: the SSH key did not open an elevated PowerShell on Windows (or gave no JSON)"
    if not prefs.get("ForceDaemon"):
        return False, "admin: unattended mode is off (ForceDaemon=false); Tailscale will drop when a client closes"
    return True, "admin: elevated channel works and unattended mode is on"


def windows_gateway() -> str | None:
    """The Windows host as seen from WSL: the default route's gateway. `localhost` is WSL's own sshd."""
    try:
        out = subprocess.run(["ip", "route"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    for line in out.splitlines():
        parts = line.split()
        if parts[:1] == ["default"] and "via" in parts:
            return parts[parts.index("via") + 1]
    return None


def run_json(argv: list[str]) -> dict | None:
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=CALL_TIMEOUT)
        text = done.stdout
        return json.loads(text[text.index("{"):]) if "{" in text else None
    except Exception:
        return None


def ssh_argv(gateway: str | None, remote: str) -> list[str] | None:
    if not gateway or not KEY.exists():
        return None
    return ["ssh", "-i", str(KEY), "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
            f"{WINDOWS_USER}@{gateway}", remote]


def look(gateway: str | None) -> tuple[list[tuple[bool, str]], bool]:
    """All three lines, and whether the admin channel answered (repair needs it)."""
    status = run_json([TAILSCALE, "status", "--json"])
    if status is None:
        return [(False, "state: tailscale.exe gave nothing (Windows interop down, or Tailscale not installed)")], False
    argv = ssh_argv(gateway, PREFS_CMD)
    prefs = run_json(argv) if argv else None
    return [state_line(status), sqmc_line(status), admin_line(prefs)], prefs is not None


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state), encoding="utf-8")


def due(state: dict, key: str, cooldown: int, now: float) -> bool:
    return now - float(state.get(key, 0)) >= cooldown


def needs_repair(lines: list[tuple[bool, str]]) -> bool:
    """The client is down or unattended mode is off. A peer that is merely offline is not ours to fix."""
    return any(not ok and text.startswith(("state:", "admin: unattended")) for ok, text in lines)


def mail(subject: str, body: str) -> None:
    """Start the mail ADW and walk away: held and retried by its outbox if the connector is down."""
    try:
        subprocess.Popen([str(MAIL_PYTHON), str(MAIL_ADW), "--subject", subject, "--body", body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def summary(lines: list[tuple[bool, str]]) -> str:
    return " | ".join(text for _, text in lines)


def main() -> int:
    gateway = windows_gateway()
    lines, channel = look(gateway)
    if all(ok for ok, _ in lines):
        print("OK: " + summary(lines))
        return 0
    state, now = load_state(), time.time()
    if needs_repair(lines) and channel and due(state, "repair_at", REPAIR_COOLDOWN, now):
        before = summary([line for line in lines if not line[0]])
        state["repair_at"] = now
        save_state(state)
        argv = ssh_argv(gateway, REPAIR_CMD)
        try:
            subprocess.run(argv, capture_output=True, text=True, timeout=45)
        except Exception:
            pass
        time.sleep(SETTLE)
        lines, channel = look(gateway)
        if all(ok for ok, _ in lines):
            mail("BATI's Windows Tailscale was down and has been repaired",
                 "The bati-windows-tailscale check found BATI's Windows Tailscale unhealthy and repaired it by itself "
                 "(tailscale set --unattended, then tailscale up).\n\nBefore: " + before + "\n\nNow: " + summary(lines)
                 + "\n\nNothing was logged out or reinstalled. If this repeats, the cause has not been found.")
            print("OK: repaired. Was: " + before + " | Now: " + summary(lines))
            return 0
    if due(state, "failed_mail_at", MAIL_COOLDOWN, now):
        state["failed_mail_at"] = now
        save_state(state)
        mail("BATI's Windows Tailscale is down and was not repaired",
             "The bati-windows-tailscale check could not get BATI's Windows Tailscale healthy by itself.\n\n"
             + summary([line for line in lines if not line[0]])
             + "\n\nThe fix, when the admin channel works: run the bati-windows-admin skill's "
               "tailscale_unattended_repair.ps1 through run_elevated.sh. If the channel is the problem, restore its "
               "key with execute_for_debug.ps1 (see the skill's references/setup.md). I will not mail again about "
               "this for six hours.")
    print("FAIL: " + summary([line for line in lines if not line[0]]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
