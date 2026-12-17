from __future__ import annotations

from .models import Evidence, Gate, MigrationPlan, MigrationRun, PhaseReport

PHASES = ("inventory", "capacity", "archives", "backup_rehearsal", "service_group", "validate", "rollback", "cutover")
REQUIRED_GATES: dict[str, tuple[Gate, ...]] = {
    "inventory": ("inventory",), "capacity": ("capacity",), "archives": ("transfer",),
    "backup_rehearsal": ("backup",), "service_group": ("outage",),
    "validate": (), "rollback": ("rollback",), "cutover": ("cutover",),
}

class MigrationCoordinator:
    """Pure coordinator: consumes evidence and emits an observable plan; it performs no I/O."""
    def __init__(self, plan: MigrationPlan | None = None) -> None:
        self.plan = plan or MigrationPlan()

    def start(self) -> MigrationRun:
        return MigrationRun(self.plan, [PhaseReport(name=p, gates=list(REQUIRED_GATES[p])) for p in PHASES])

    def admit(self, run: MigrationRun, phase: str, evidence: list[Evidence]) -> PhaseReport:
        report = next(item for item in run.phases if item.name == phase)
        report.evidence = list(evidence)
        if not run.single_writer:
            report.status, report.notes = "blocked", ["single-writer fence is not active"]
            return report
        missing = [gate for gate in report.gates if not run.operator_gates.get(gate, False)]
        if missing:
            report.status, report.notes = "blocked", [f"operator gate required: {gate}" for gate in missing]
        elif not evidence:
            report.status, report.notes = "blocked", ["independent fixture evidence is required"]
        elif phase == "capacity" and (run.capacity is None or not run.capacity.sufficient()):
            report.status, report.notes = "blocked", ["measured target and archive capacity with margin is required"]
        else:
            report.status, report.notes = "ready", []
        return report

    def approve(self, run: MigrationRun, gate: Gate) -> None:
        run.operator_gates[gate] = True
