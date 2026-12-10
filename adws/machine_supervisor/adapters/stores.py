"""Small file-backed pieces: watch state, incidents, the mail outbox, locks, the run log, the clock, the waker.

Everything lives under one folder outside the repository (`~/.local/share/machine_supervisor/`), so a `git pull`
or a rollback of the code never touches a machine's own record.
"""
from __future__ import annotations

import contextlib
import fcntl
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..models import EscalationLedger, FollowUpLedger, Incident, Mail, WatchState


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def detach(argv: list[str], log: Path, env: dict[str, str]) -> None:
    """Start a child in its own session and never wait for it. A program that cannot start is a log line."""
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a") as out:
        try:
            subprocess.Popen(argv, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             start_new_session=True, env=env)
        except OSError as error:
            out.write(f"could not start {argv[0]}: {error}\n")


class FileWatchState:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> WatchState:
        try:
            return WatchState.model_validate_json(self._path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return WatchState()

    def save(self, state: WatchState) -> None:
        write_atomic(self._path, state.model_dump_json(indent=2))


class FileFollowUpLedger:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> FollowUpLedger:
        try:
            return FollowUpLedger.model_validate_json(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:                   # a damaged ledger raises: starting empty would repeat every run
            return FollowUpLedger()

    def save(self, ledger: FollowUpLedger) -> None:
        write_atomic(self._path, ledger.model_dump_json(indent=2))


class FileEscalationLedger:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> EscalationLedger:
        try:
            return EscalationLedger.model_validate_json(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:                   # a damaged ledger raises: starting empty would mail it all again
            return EscalationLedger()

    def save(self, ledger: EscalationLedger) -> None:
        write_atomic(self._path, ledger.model_dump_json(indent=2))


class FileIncidentStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def save(self, incident: Incident) -> None:
        write_atomic(self._folder / f"{incident.id}.json", incident.model_dump_json(indent=2))

    def get(self, incident_id: str) -> Incident:
        try:
            return Incident.model_validate_json((self._folder / f"{incident_id}.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise KeyError(f"no incident {incident_id}") from None


SENT = "sent_ids"           # one empty file per notification id already sent


class FileOutbox:
    """Mail that could not be sent. The next watch run tries again; nothing is dropped unsent."""
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def hold(self, mail: Mail) -> str:
        """A mail with a notification id is held once, under that id, and never again after it was sent. Every key
        starts with the time it was held, so keys sort oldest first and a key says how long its mail has waited."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        if mail.notification_id:
            self._stamp_legacy()
            held = self._holding(mail.notification_id)
            if held:
                return held.name
            key = f"{stamp}_n_{mail.notification_id}.json"
            if not (self._folder / SENT / mail.notification_id).exists():
                write_atomic(self._folder / key, mail.model_dump_json(indent=2))
            return key
        key = f"{stamp}_{uuid.uuid4().hex[:8]}.json"
        write_atomic(self._folder / key, mail.model_dump_json(indent=2))
        return key

    def pending(self) -> list[tuple[str, Mail]]:
        self._stamp_legacy()
        found = []
        for path in sorted(self._folder.glob("*.json")) if self._folder.exists() else []:
            with contextlib.suppress(ValueError, FileNotFoundError):
                found.append((path.name, Mail.model_validate_json(path.read_text(encoding="utf-8"))))
        return found

    def drop(self, key: str) -> None:
        """Called once a held mail was sent. A notification id is remembered as sent before the copy goes."""
        notification = _notification_id(key)
        if notification:
            (self._folder / SENT).mkdir(parents=True, exist_ok=True)
            (self._folder / SENT / notification).touch()
        (self._folder / key).unlink(missing_ok=True)

    def _holding(self, notification: str) -> Path | None:
        if not self._folder.exists():
            return None
        legacy = self._folder / f"n_{notification}.json"
        return next(iter(sorted(self._folder.glob(f"*_n_{notification}.json"))), legacy if legacy.exists() else None)

    def _stamp_legacy(self) -> None:
        """A mail held as `n_<id>.json` (before keys carried the time) gets the time it was written put in front."""
        for path in self._folder.glob("n_*.json") if self._folder.exists() else []:
            with contextlib.suppress(FileNotFoundError):
                stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                path.rename(path.with_name(f"{stamp}_{path.name}"))


def _notification_id(key: str) -> str:
    if not key.endswith(".json"):
        return ""
    if key.startswith("n_"):
        return key[2:-5]
    return key.split("_n_", 1)[1][:-5] if "_n_" in key else ""


class FlockLock:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    @contextlib.contextmanager
    def hold(self, name: str):
        """The holder writes "pid epoch" into the lock file, so the watchdog can tell a hung holder from a busy one.
        Opened for append: a process that only tests the lock must not wipe the holder's record."""
        self._folder.mkdir(parents=True, exist_ok=True)
        with open(self._folder / f"{name}.lock", "a+") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            try:
                stream.seek(0)
                stream.truncate()
                stream.write(f"{os.getpid()} {int(time.time())}\n")
                stream.flush()
                yield True
            finally:
                stream.seek(0)
                stream.truncate()
                stream.flush()
                fcntl.flock(stream, fcntl.LOCK_UN)

    def busy(self, name: str) -> bool:
        with self.hold(name) as mine:
            return not mine


class FileRunLog:
    def __init__(self, path: Path, echo: bool = True) -> None:
        self._path, self._echo = path, echo

    def quiet(self) -> None:
        """Stop echoing: for a run whose stdout is read by a program."""
        self._echo = False

    def line(self, text: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "a", encoding="utf-8") as stream:
            stream.write(f"{datetime.now().strftime('%F %T')} {text}\n")
        if self._echo:
            print(text, flush=True)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


class DetachedWaker:
    """IWaker: starts adw_machine_supervise.py in its own session and never reads its exit status, so the cron
    run that woke it ends at once. The supervisor's own lock stops a second one starting beside it."""
    def __init__(self, python: str, script: Path, log: Path, env: dict[str, str]) -> None:
        self._python, self._script, self._log, self._env = python, script, log, env

    def wake(self, incident_id: str) -> None:
        detach([self._python, str(self._script), "--incident", incident_id], self._log, self._env)


class DetachedNudge:
    """INudge: starts one fixed command the same way. The command takes its own lock, so a second nudge is harmless."""
    def __init__(self, argv: list[str], log: Path, env: dict[str, str]) -> None:
        self._argv, self._log, self._env = argv, log, env

    def nudge(self) -> None:
        detach(self._argv, self._log, self._env)
