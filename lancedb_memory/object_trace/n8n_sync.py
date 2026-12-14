"""Stream allowlisted n8n runs to the Object Debugger using the existing trace store.

Run the export on the n8n machine. The sync process consumes its JSON lines
locally or over a host-key-checked SSH connection.
"""
from __future__ import annotations

import argparse
import logging
import shlex
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from pydantic import TypeAdapter

from .adapters.inotify_signal import InotifySignal
from .adapters.n8n_history import ALLOWED, MAX_AGE, Execution, read_executions
from .adapters.n8n_trace import record_execution
from .adapters.sqlite_store import SqliteTraceStore
from .factory import trace_db_path

BATCH = TypeAdapter(list[Execution])


def export(directory: Path, workflows: list[str], follow: bool) -> None:
    signal = InotifySignal(directory / "database.sqlite", directory / "n8nEventLog.log") if follow else None
    previous = None
    while True:
        seen = signal.mark() if signal else 0
        batch = BATCH.dump_json(read_executions(directory, workflows, time.time() - MAX_AGE))
        if batch != previous:
            print(batch.decode(), flush=True)
            previous = batch
        if signal is None:
            return
        if signal.wait(seen, 15) == seen:
            print(flush=True)


def sync(source: str, remote: str | None, workflows: list[str]) -> None:
    local = [sys.executable, "-m", __spec__.name, "export", "--follow", *workflows]
    command = local
    if remote:
        # Both machines share the repository path and venv. No input from a workflow reaches SSH.
        command = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                   "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3",
                   remote, f"cd ~/agent_blocks/lancedb_memory && {shlex.join(['.venv/bin/python', *local[1:]])}"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as producer, closing(SqliteTraceStore(trace_db_path())) as store:
        try:
            for line in producer.stdout:
                if not line.strip():
                    continue
                for execution in BATCH.validate_json(line):
                    if execution.workflow_id in workflows:
                        record_execution(store, source, execution)
        finally:
            if producer.poll() is None:
                producer.terminate()
        raise SystemExit("n8n trace source stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("export")
    read.add_argument("--directory", type=Path, default=Path.home() / ".n8n")
    read.add_argument("--follow", action="store_true")
    write = commands.add_parser("sync")
    write.add_argument("--source", required=True, choices=("BATI", "SQMC"))
    write.add_argument("--remote")
    for command in (read, write):
        command.add_argument("workflows", nargs="+", choices=tuple(ALLOWED))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.command == "export":
        export(args.directory.resolve(), args.workflows, args.follow)
    else:
        sync(args.source, args.remote, args.workflows)


if __name__ == "__main__":
    main()
