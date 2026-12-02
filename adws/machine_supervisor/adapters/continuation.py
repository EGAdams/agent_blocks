"""The concretes behind the continuation: the Gateway's supervise route, throwaway clones, and the box the agent runs in."""
from __future__ import annotations

import json
import shutil
import urllib.error
import urllib.request
from pathlib import Path
from time import sleep

from ..interfaces import IBox, IBriefWriter, ICliFactory
from ..models import AgentReport, Machine
from .agent import to_report
from .runtime import run

BRANCH = "supervisor/"


class GatewayRequestDesk:
    """POST /requests/{id}/supervise with this machine's supervisor token. A 409 means the owner got there first."""
    def __init__(self, base_url: str, token_file: Path) -> None:
        self._base_url, self._token_file = base_url.rstrip("/"), token_file

    def claim(self, request_id: str, seconds: int) -> bool:
        return self._post(request_id, {"action": "claim", "lease_seconds": seconds})

    def report(self, request_id: str, finding: str, needs: str, owner: str) -> bool:
        return self._post(request_id, {"action": "report", "finding": finding, "blocked_on": needs,
                                       "blocked_owner": owner})

    def release(self, request_id: str, reason: str) -> bool:
        return self._post(request_id, {"action": "release", "reason": reason})

    def _post(self, request_id: str, body: dict) -> bool:
        try:
            self.call(f"/requests/{request_id}/supervise", body)
            return True
        except urllib.error.HTTPError as error:
            if error.code == 409:
                return False
            raise

    def call(self, path: str, body: dict | None = None, *, retries: int = 0) -> dict:
        request = urllib.request.Request(
            self._base_url + path, data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": "Bearer " + self._token_file.read_text().strip(),
                     "Content-Type": "application/json", "User-Agent": "request-supervisor/1"})
        # Callers opt in only for reads and idempotency-keyed submissions.
        for attempt in range(retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=30) as reply:
                    return json.load(reply)
            except urllib.error.HTTPError as error:
                if error.code < 500 or attempt == retries:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == retries:
                    raise
            sleep(2 ** attempt)


class Bubblewrap:
    """IBox. Inside it the home folder is empty except for what is listed: no Bridge or SSH keys, no .env files,
    no live checkouts. /mnt and /run are empty, so there is no Windows (and no printer), no systemd and no docker.
    Only `writable` can be changed. The network stays open: the model needs it."""
    def __init__(self, home: Path, readable: list[Path], writable: list[Path], program: str = "/usr/bin/bwrap") -> None:
        self._home, self._readable, self._writable, self._program = home, readable, writable, program

    def argv(self, folder: Path, command: list[str]) -> list[str]:
        args = [self._program, "--die-with-parent", "--unshare-pid", "--ro-bind", "/", "/", "--dev", "/dev",
                "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/mnt", "--tmpfs", "/run", "--tmpfs", str(self._home)]
        resolver = Path("/etc/resolv.conf").resolve()
        if str(resolver).startswith(("/mnt/", "/run/")):
            args += ["--ro-bind", str(resolver), str(resolver)]
        for path in self._readable:
            args += ["--ro-bind-try", str(path), str(path)]
        for path in [*self._writable, folder]:
            args += ["--bind-try", str(path), str(path)]
        return [*args, "--chdir", str(folder), "--", *command]


class CloneWorkspace:
    """IWorkspace: one folder per request holding a full clone of each source repository on a branch of its own.
    Commits are made inside the box, so nothing the agent put in a clone's git config ever runs outside it."""
    def __init__(self, root: Path, sources: list[Path], box: IBox, machine: Machine) -> None:
        self._root, self._sources, self._box, self._machine = root, sources, box, machine

    def prepare(self, request_id: str) -> Path:
        folder = self._root / request_id
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        for source in self._sources:
            clone = folder / source.name
            if clone.exists() or not (source / ".git").exists():
                continue
            done = run(["git", "clone", "--quiet", "--no-hardlinks", str(source), str(clone)], 600)
            if done.code:
                shutil.rmtree(clone, ignore_errors=True)
                raise RuntimeError(f"could not clone {source.name}: {done.said[:300]}")
            self._git(folder, clone, "checkout", "--quiet", "-B", BRANCH + request_id)
        return folder

    def keep(self, request_id: str) -> list[str]:
        folder, kept = self._root / request_id, []
        for source in self._sources:
            clone = folder / source.name
            if not clone.exists() or not self._git(folder, clone, "status", "--porcelain").strip():
                continue
            self._git(folder, clone, "add", "-A")
            self._git(folder, clone, "-c", "user.name=Request Supervisor", "-c", "user.email=supervisor@localhost",
                      "commit", "--quiet", "--no-verify", "-m", f"Request supervisor: work on {request_id}")
            head = self._git(folder, clone, "rev-parse", "--short", "HEAD").strip()
            kept.append(f"commit {head} on branch {BRANCH}{request_id} in {self._machine.name}:{clone}")
        return kept

    def _git(self, folder: Path, clone: Path, *args: str) -> str:
        done = run(self._box.argv(folder, ["/usr/bin/git", "-C", str(clone), *args]), 120)
        if done.code:
            raise RuntimeError(f"git {args[0]} failed in {clone.name}: {done.said[:300]}")
        return done.out


class BoxedContinuationAgent:
    """IContinuationAgent: the supervisor's CLI, started inside the box with this request's folder."""
    def __init__(self, clis: ICliFactory, briefs: IBriefWriter, machine: Machine, timeout: int) -> None:
        self._clis, self._briefs, self._machine, self._timeout = clis, briefs, machine, timeout

    def work(self, view: dict, quiet_hours: float, folder: Path) -> AgentReport:
        said = self._clis(folder).ask(self._briefs.continuation(view, quiet_hours, folder),
                                      self._briefs.continuation_rules(folder), self._timeout,
                                      no_talk=True, task=str(view.get("request_id") or "continue"))
        return to_report(self._machine.name, "continue", *said)
