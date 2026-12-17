from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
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


@dataclass(frozen=True)
class CapacityMeasurement:
    target_free_gib: float
    target_peak_gib: float
    target_margin_gib: float
    archive_free_gib: float
    archive_peak_gib: float
    archive_margin_gib: float

    def sufficient(self) -> bool:
        return all(self._fits(free, peak, margin) for free, peak, margin in (
            (self.target_free_gib, self.target_peak_gib, self.target_margin_gib),
            (self.archive_free_gib, self.archive_peak_gib, self.archive_margin_gib)))

    @staticmethod
    def _fits(free: float, peak: float, margin: float) -> bool:
        return all(isfinite(value) and value > 0 for value in (free, peak, margin)) and free >= peak + margin


@dataclass
class MigrationRun:
    plan: MigrationPlan
    phases: list[PhaseReport] = field(default_factory=list)
    operator_gates: dict[Gate, bool] = field(default_factory=dict)
    single_writer: bool = False
    capacity: CapacityMeasurement | None = None
