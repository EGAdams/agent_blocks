"""The Level-3 watchdog's adapters: systemd, the lock files, /proc, its own state file, and the cron watch.

Each never raises: a tool that cannot run is a failed or unknown answer the watchdog can report.
"""
from __future__ import annotations

import fcntl
import os
import signal
from datetime import datetime, timezone
from pathlib import Path

from ..models import LockHolder, Ran, UnitStatus, WatchdogState
from .runtime import run


class SystemdUserUnits:
    """IUnitControl over `systemctl --user`."""
    def look(self, unit: str) -> UnitStatus:
        ran = run(["systemctl", "--user", "show", unit, "-p", "LoadState,ActiveState,Result,ExecMainStatus,UnitFileState,MainPID"],
                  20)
        fields = dict(line.split("=", 1) for line in ran.out.splitlines() if "=" in line)
        status = fields.get("ExecMainStatus", "0")
        pid = fields.get("MainPID", "0")
        return UnitStatus(unit=unit, pid=int(pid) if pid.isdigit() else 0, active=fields.get("ActiveState") or "unknown", result=fields.get("Result", ""),
                          exit_status=int(status) if status.isdigit() else 0, enabled=fields.get("UnitFileState", ""),
                          loaded=fields.get("LoadState") or "loaded")

    def restart(self, unit: str) -> Ran:
        run(["systemctl", "--user", "reset-failed", unit], 20)     # a unit past its start limit will not restart without it
        return run(["systemctl", "--user", "restart", unit], 120)


class LockFileHolders:
    """ILockHolders over FlockLock's folder: a lock is held when it cannot be taken; its holder wrote "pid epoch"."""
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def held(self) -> list[LockHolder]:
        found: list[LockHolder] = []
        for path in sorted(self._folder.glob("*.lock")):
            try:
                with open(path, "a+") as stream:
                    try:
                        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        stream.seek(0)
                        words = stream.read(200).split()
                    else:
                        fcntl.flock(stream, fcntl.LOCK_UN)
                        continue
            except OSError:
                continue
            if len(words) < 2 or not (words[0].isdigit() and words[1].isdigit()):
                continue                    # held by a process from before holders recorded themselves
            pid = int(words[0])
            found.append(LockHolder(name=path.stem, pid=pid, command=_command(pid),
                                    since=datetime.fromtimestamp(int(words[1]), timezone.utc)))
        return found


def _command(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()[:300]
    except OSError:
        return ""


class PosixProcesses:
    def alive(self, pid: int) -> bool:
        """A zombie has ended (and let go of its lock); only its parent has not read its exit status yet."""
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            pass
        try:
            stat = Path(f"/proc/{pid}/stat").read_text()
            return stat[stat.rindex(")") + 2:].split()[0] != "Z"
        except (OSError, ValueError, IndexError):
            return True

    def stop(self, pid: int, force: bool) -> bool:
        """Stop the hung ADW and what it started. A detached spawn leads its own process group, so the group is
        signalled -- that reaches a claude child even after it was reparented. A holder that shares its parent's
        group (run by the Bridge worker, say) is never signalled by group: only it and its descendants are."""
        sig = signal.SIGKILL if force else signal.SIGTERM
        try:
            if os.getpgid(pid) == pid:
                os.killpg(pid, sig)
                return True
        except (ProcessLookupError, PermissionError):
            return False
        reached = False
        for one in [*_descendants(pid), pid]:
            try:
                os.kill(one, sig)
                reached = reached or one == pid
            except (ProcessLookupError, PermissionError):
                pass
        return reached


def _descendants(pid: int) -> list[int]:
    """Every process below `pid`, read from /proc's parent links."""
    parents: dict[int, list[int]] = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            text = stat.read_text()
            parent = int(text[text.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        parents.setdefault(parent, []).append(int(stat.parent.name))
    found, todo = [], [pid]
    while todo:
        for child in parents.get(todo.pop(), []):
            if child not in found:
                found.append(child)
                todo.append(child)
    return found


class FileWatchdogState:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> WatchdogState:
        try:
            return WatchdogState.model_validate_json(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return WatchdogState()

    def save(self, state: WatchdogState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        part = self._path.with_suffix(".part")
        part.write_text(state.model_dump_json(indent=1), encoding="utf-8")
        part.replace(self._path)


class CronWatch:
    """IWatchFreshness: the watch's state file, its crontab line, and one direct run of it."""
    def __init__(self, state_file: Path, argv: list[str]) -> None:
        self._state_file, self._argv = state_file, argv

    def age(self) -> float | None:
        try:
            return max(0.0, datetime.now().timestamp() - self._state_file.stat().st_mtime)
        except OSError:
            return None

    def scheduled(self) -> bool:
        ran = run(["crontab", "-l"], 20)
        return ran.ok and any("adw_machine_watch.py" in line and not line.lstrip().startswith("#")
                              for line in ran.out.splitlines())

    def run_once(self) -> Ran:
        return run(self._argv, 600)
