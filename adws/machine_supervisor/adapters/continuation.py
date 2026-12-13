"""The concretes behind the continuation: the Gateway's supervise route, throwaway clones, and the box the agent runs in."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from ..interfaces import IBox, IBriefWriter, ICliFactory, IWorkspaceArchive
from ..models import AgentReport, Machine, SavedPatch
from .agent import to_report
from .runtime import child_env, run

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
    """IWorkspace: an independent clone of each source repository with recent history on a branch of its own.
    Commits are made inside the box, so nothing the agent put in a clone's git config ever runs outside it."""
    def __init__(self, root: Path, sources: list[Path], box: IBox, machine: Machine,
                 storage: IWorkspaceArchive | None = None) -> None:
        self._root, self._sources, self._box, self._machine = root, sources, box, machine
        self._storage = storage

    def prepare(self, request_id: str) -> Path:
        folder = self._root / request_id
        if not folder.exists() and self._storage:
            self._storage.restore(request_id)
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        for source in self._sources:
            clone = folder / source.name
            if clone.exists() or not (source / ".git").exists():
                continue
            with TemporaryDirectory(prefix=f".{source.name}-", dir=folder) as staging:
                pending = Path(staging) / source.name
                done = run(["git", "-c", "pack.threads=1", "-c", "pack.windowMemory=32m", "clone",
                            "--quiet", "--no-local", "--depth=20", "--single-branch", "--no-tags",
                            str(source), str(pending)], 600)
                if done.code:
                    raise RuntimeError(f"could not clone {source.name}: {done.said[:300]}")
                self._git(folder, pending, "checkout", "--quiet", "-B", BRANCH + request_id)
                pending.rename(clone)
        return folder

    def keep(self, request_id: str) -> list[SavedPatch]:
        folder, kept = self._root / request_id, []
        for source in self._sources:
            clone = folder / source.name
            if not clone.exists():
                continue
            branch = BRANCH + request_id
            if self._git(folder, clone, "branch", "--show-current").strip() != branch:
                raise RuntimeError(f"expected {branch} in {clone.name}")
            if self._git(folder, clone, "status", "--porcelain").strip():
                self._git(folder, clone, "add", "-A")
                self._git(folder, clone, "-c", "user.name=Request Supervisor", "-c", "user.email=supervisor@localhost",
                          "commit", "--quiet", "--no-verify", "-m", f"Request supervisor: work on {request_id}")
            head, author, subject = self._git(folder, clone, "log", "-1", "--format=%H%x00%ae%x00%s").strip().split("\0")
            if author != "supervisor@localhost" or subject != f"Request supervisor: work on {request_id}":
                continue
            saved = SavedPatch(repository=source.name, revision=head, branch=branch,
                               workspace=f"{self._machine.name}:{clone}")
            kept.append(self._check_against_main(folder, clone, source, saved))
        return kept

    def _check_against_main(self, folder: Path, clone: Path, source: Path, saved: SavedPatch) -> SavedPatch:
        git = ["/usr/bin/git", "-C", str(source)]
        main = run([*git, "rev-parse", "--verify", "refs/heads/main"], 10)
        if not main.ok:
            return saved
        saved.main = main.out.strip()
        if run([*git, "merge-base", "--is-ancestor", saved.revision, saved.main], 10).ok:
            saved.check = "already present"
            return saved
        # Read the candidate inside the same box that created it. Apply checks use a private
        # index seeded from the current main tree and never check out or execute candidate code.
        patch = self._git(folder, clone, "show", "--format=", "--binary", "--no-ext-diff", "--no-textconv",
                          saved.revision)
        with TemporaryDirectory(prefix="supervisor-review-") as scratch:
            env = child_env({"GIT_INDEX_FILE": str(Path(scratch) / "index")})
            if not run([*git, "read-tree", saved.main], 30, env=env).ok:
                return saved
            check = [*git, "apply", "--cached", "--check"]
            if run([*check, "-"], 30, stdin=patch, env=env).ok:
                saved.check = "applies"
            elif run([*check, "--reverse", "-"], 30, stdin=patch, env=env).ok:
                saved.check = "already present"
            else:
                saved.check = "needs rebase"
        return saved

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
