from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Gate = Literal["inventory", "capacity", "backup", "transfer", "outage", "cutover", "rollback"]
Status = Literal["planned", "blocked", "ready", "passed", "failed"]

@dataclass(frozen=True)
class Evidence:
    name: str
    value: str
    source: str = "fixture"

@dataclass(frozen=True)
class MigrationPlan:
    source: str = "BATI Windows/WSL"
    temporary_target: str = "Dad's Ubuntu 26.04"
    return_target: str = "rebuilt BATI"
    source_bind_gib: float = 13.0
    docker_storage_gb: float = 18.0
    installed_planning_gib: float = 30.0
    target_free_gib: float = 68.0
    service_groups: tuple[str, ...] = ("infrastructure", "agent-bridge", "finance", "observability")

@dataclass
class PhaseReport:
    name: str
    status: Status = "planned"
    gates: list[Gate] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

@dataclass
class MigrationRun:
    plan: MigrationPlan
    phases: list[PhaseReport] = field(default_factory=list)
    operator_gates: dict[Gate, bool] = field(default_factory=dict)
    single_writer: bool = False
