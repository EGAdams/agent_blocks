from __future__ import annotations
import json
import shutil
import subprocess
import unittest
from dataclasses import asdict
from pathlib import Path
from adws.docker_migration.adws import ADWS, fixture_evidence
from adws.docker_migration.coordinator import PHASES, MigrationCoordinator
from adws.docker_migration.models import CapacityMeasurement
from adws.docker_migration.n8n_export import workflow

class MigrationTests(unittest.TestCase):
    def test_registry_is_separated_and_forbids_live_side_effects(self):
        self.assertEqual(len({a.name for a in ADWS}), len(ADWS))
        self.assertTrue(all("live data" in a.forbidden for a in ADWS))

    def test_gates_block_until_operator_approval_and_evidence(self):
        coordinator = MigrationCoordinator()
        run = coordinator.start()
        run.single_writer = True
        report = coordinator.admit(run, "capacity", [fixture_evidence("free", "68 GiB")])
        self.assertEqual(report.status, "blocked")
        coordinator.approve(run, "capacity")
        report = coordinator.admit(run, "capacity", [fixture_evidence("peak", "fixture")])
        self.assertEqual(report.status, "blocked")
        run.capacity = CapacityMeasurement(68, 30, 8, 80, 50, 10)
        report = coordinator.admit(run, "capacity", [fixture_evidence("peak", "fixture")])
        self.assertEqual(report.status, "ready")
        self.assertEqual(report.notes, [])

    def test_single_writer_fence_blocks_every_phase(self):
        coordinator = MigrationCoordinator()
        run = coordinator.start()
        self.assertEqual(coordinator.admit(run, "inventory", [fixture_evidence("x", "y")]).status, "blocked")

    def test_fixture_and_n8n_are_valid_and_no_live_workflow_is_active(self):
        root = Path(__file__).parents[1]
        inventory = json.loads((root / "fixtures/sample_inventory.json").read_text())
        exported = json.loads((root / "n8n_workflows/docker-migration.json").read_text())
        self.assertEqual(exported, workflow())
        self.assertFalse(exported["active"])
        self.assertFalse(inventory["ssh_key_authorized"])
        self.assertIsNone(inventory["peak_measurements"])

    @unittest.skipUnless(shutil.which("node"), "Node is needed to run the n8n Code node bodies")
    def test_workflow_matches_the_coordinator_for_blocked_and_ready_fixtures(self):
        exported = workflow()
        script = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const nodes = Object.fromEntries(input.workflow.nodes.map((node) => [node.name, node]));
const last = input.workflow.connections;
let next = 'Manual Trigger';
let run = input.run;
while (next in last) {
    next = last[next].main[0][0].node;
    run = new Function('$input', nodes[next].parameters.jsCode)({first: () => ({json: run})})[0].json;
}
console.log(JSON.stringify(run.reports));
"""
        coordinator = MigrationCoordinator()
        cases = [coordinator.start() for _ in range(4)]
        for run in cases[1:]:
            run.single_writer = True
        for run in cases[2:]:
            for gate in ("inventory", "capacity", "transfer", "backup", "outage", "rollback", "cutover"):
                coordinator.approve(run, gate)
        cases[2].capacity = CapacityMeasurement(68, 30, 8, 60, 57, 5)
        cases[3].capacity = CapacityMeasurement(68, 30, 8, 80, 50, 10)
        for run in cases:
            evidence = {phase: [fixture_evidence("sample", phase)] for phase in PHASES[:-1]}
            inputs = {"single_writer": run.single_writer, "operator_gates": run.operator_gates,
                      "capacity": asdict(run.capacity) if run.capacity else None,
                      "evidence_counts": {phase: len(items) for phase, items in evidence.items()}}
            result = subprocess.check_output(["node", "-e", script], text=True,
                input=json.dumps({"workflow": exported, "run": inputs}))
            reports = [coordinator.admit(run, phase, evidence.get(phase, [])) for phase in PHASES]
            self.assertEqual(json.loads(result), [{"phase": report.name, "gates": report.gates,
                "status": report.status, "notes": report.notes, "evidence_count": len(report.evidence)}
                for report in reports])

if __name__ == "__main__": unittest.main()
