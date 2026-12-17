"""The mirror's only composition root: the one module that names the classes behind the interfaces.

`MACHINE_SUPERVISOR_ROOT` and `OBJECT_TRACE_DB` move what it reads and where it keeps its place, as they do for the
supervisor itself.
"""
from __future__ import annotations

import os
from pathlib import Path

from machine_supervisor.adapters.catalog import JsonMachineCatalog       # also puts lancedb_memory/ on the path
from object_trace.factory import trace_db_path

from .adapters.incidents import FileIncidentReader
from .adapters.n8n import HttpN8n
from .adapters.runtime import FileStateStore, ProcProcesses, SystemClock
from .adapters.trace import TraceRunSource
from .mirror import Mirror
from .publisher import Publisher
from .workflow import HERE, load_instances, workflow_id


class MirrorKit:
    def __init__(self, me: str | None = None) -> None:
        self.root = Path(os.environ.get("MACHINE_SUPERVISOR_ROOT")
                         or Path.home() / ".local/share/machine_supervisor")
        table = Path(os.environ.get("MACHINE_SUPERVISOR_MACHINES") or HERE.parent / "machine_supervisor/machines.json")
        self.machine = JsonMachineCatalog(table, me).me()
        instances = load_instances()
        if self.machine.name not in instances:
            raise KeyError(f"{self.machine.name} has no n8n in supervisor_mirror/instances.json")
        self.instance = instances[self.machine.name]
        self.clock, self.store = SystemClock(), FileStateStore(self.root)
        self.n8n = HttpN8n(self.instance.base)
        self.mirror = Mirror(self.machine.name, str(self.root), TraceRunSource(trace_db_path()),
                             FileIncidentReader(self.root / "incidents"), ProcProcesses(), self.n8n, self.store,
                             self.clock)
        self.publisher = Publisher(self.instance, workflow_id(self.machine.name),
                                   HERE / "workflows" / f"{self.machine.name.lower()}.json", self.n8n)
