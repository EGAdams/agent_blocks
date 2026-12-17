"""Put this machine's workflow into its n8n: nothing executing, a backup, import, publish, restart, then look.

n8n's own command does the import and the publishing. The file carries the workflow's id, so publishing again
replaces it and never adds a second one.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .interfaces import IN8n, N8nUnavailable
from .models import Instance

KEEP_BACKUPS = 5


class Publisher:
    def __init__(self, instance: Instance, workflow: str, file: Path, n8n: IN8n) -> None:
        self._n8n, self._instance, self._workflow, self._file = n8n, instance, workflow, file
        self._data = Path(instance.data)
        self._db = self._data / "database.sqlite"

    def publish(self) -> tuple[bool, str]:
        busy = self.executing()
        if busy:
            return False, f"not published: {busy} execution(s) are running or waiting in this n8n, and it must restart"
        kept = self.backup()
        for args in (["import:workflow", f"--input={self._file}", f"--projectId={self._instance.project}"],
                     ["publish:workflow", f"--id={self._workflow}"]):
            ran = self._n8n_cli(args)
            if ran.returncode:
                said = (ran.stderr or ran.stdout).strip().splitlines()
                return False, f"n8n {args[0]} failed: {said[-1][:300] if said else ran.returncode}; backup {kept}"
        subprocess.run(["systemctl", "--user", "restart", self._instance.unit], check=True, timeout=120)
        if not self._up(180):
            return False, f"{self._instance.unit} did not answer within 3 minutes of its restart; backup {kept}"
        if not self.active():
            return False, f"workflow {self._workflow} was imported and is not active; backup {kept}"
        return True, f"workflow {self._workflow} is published and {self._instance.unit} is up; backup {kept}"

    def executing(self) -> int:
        return self._one("SELECT COUNT(*) FROM execution_entity WHERE status IN ('new', 'running', 'waiting') "
                         "AND deletedAt IS NULL", ())

    def active(self) -> bool:
        return bool(self._one("SELECT COUNT(*) FROM workflow_entity WHERE id = ? AND active = 1", (self._workflow,)))

    def backup(self) -> Path:
        folder = self._data / "backups"
        folder.mkdir(mode=0o700, exist_ok=True)
        size = self._db.stat().st_size
        if shutil.disk_usage(folder).free < size * 3:
            raise RuntimeError(f"not enough disk for a backup of {size // 2**20} MB")
        path = folder / f"before-supervisor-mirror-{datetime.now():%Y%m%d-%H%M%S}.sqlite"
        with closing(sqlite3.connect(f"file:{self._db}?mode=ro", uri=True, timeout=30)) as live, \
                closing(sqlite3.connect(path)) as copy:
            live.backup(copy)
        path.chmod(0o600)
        for old in sorted(folder.glob("before-supervisor-mirror-*.sqlite"))[:-KEEP_BACKUPS]:     # only its own
            old.unlink()
        return path

    def _one(self, sql: str, args: tuple) -> int:
        with closing(sqlite3.connect(f"file:{self._db}?mode=ro", uri=True, timeout=30)) as db:
            return int(db.execute(sql, args).fetchone()[0])

    def _n8n_cli(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PATH": f"{Path(self._instance.node).parent}:/usr/local/bin:/usr/bin:/bin",
               "N8N_USER_FOLDER": str(self._data.parent), "N8N_DIAGNOSTICS_ENABLED": "false"}
        return subprocess.run([self._instance.node, self._instance.cli, *args], env=env, text=True,
                              capture_output=True, timeout=300)

    def _up(self, seconds: float) -> bool:
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            time.sleep(3)
            try:
                self._n8n.alive()
                return True
            except N8nUnavailable:
                continue
        return False
