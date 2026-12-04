"""Waking workers: a line written to one small file, which each worker watches through the kernel's file notices.

A wake only makes a worker look at the gateway sooner. It carries no task, so a lost or extra one does no harm:
the worker's own check still comes round, and the gateway still hands each task out once.
"""
from __future__ import annotations

import subprocess
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from .interfaces import TaskEvent

WAKE_FILE = Path.home() / ".cache" / "agent_bridge" / "wake" / "task"


class IWorkerBell( Protocol ):
    def ring( self ) -> None: ...


class FileBell:
    """The workers on this machine."""

    def __init__( self, path: Path = WAKE_FILE ) -> None:
        self._path = path

    def ring( self ) -> None:
        self._path.parent.mkdir( parents=True, exist_ok=True )
        self._path.write_text( "task\n", encoding="utf-8" )


class SshBell:
    """The workers on another machine, over the SSH route its supervisor already uses. One connection is kept open."""

    COMMAND = "mkdir -p ~/.cache/agent_bridge/wake && echo task > ~/.cache/agent_bridge/wake/task"

    def __init__( self, name: str, host: str, port: int, user: str, say: Callable[[ str ], None ],
                  run: Callable[ ..., subprocess.CompletedProcess ] = subprocess.run ) -> None:
        self._name, self._say, self._run = name, say, run
        self._argv = [ "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ControlMaster=auto",
                       "-o", "ControlPath=~/.ssh/bridge-live-%C", "-o", "ControlPersist=30m", "-o", "ServerAliveInterval=30",
                       "-p", str( port ), f"{ user }@{ host }", self.COMMAND ]
        self._busy = threading.Lock()

    def ring( self ) -> None:
        threading.Thread( target=self._once, name=f"bell-{ self._name }", daemon=True ).start()

    def _once( self ) -> None:
        with self._busy:
            try:
                done = self._run( self._argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  timeout=20 )
                if done.returncode != 0:
                    self._say( f"could not wake { self._name } (ssh answered { done.returncode }); it will check by itself" )
            except ( OSError, subprocess.SubprocessError ) as error:
                self._say( f"could not wake { self._name } ({ type( error ).__name__ }); it will check by itself" )


class WorkerWaker:
    """ITaskEventSink: a queued task rings the machines whose workers may run it."""

    def __init__( self, home: Sequence[ IWorkerBell ], machines: Sequence[ IWorkerBell ]) -> None:
        self._home, self._machines = home, machines

    def handle( self, event: TaskEvent ) -> None:
        if event.state == "queued":
            for bell in self._home if event.lane == "general" else self._machines:
                bell.ring()
