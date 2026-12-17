"""Render the inactive n8n monitor from the coordinator's phase and gate policy."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from .coordinator import PHASES, REQUIRED_GATES

ASSESS_PHASE = """\
const run = $input.first().json;
const approved = run.operator_gates || {};
const evidence = run.evidence_counts || {};
const missing = gates.filter((gate) => approved[gate] !== true);
const count = Number.isSafeInteger(evidence[phase]) && evidence[phase] > 0 ? evidence[phase] : 0;
const report = { phase, gates, evidence_count: count, status: 'blocked', notes: [] };
const measured = run.capacity || {};
const fits = (free, peak, margin) => [free, peak, margin].every((v) => Number.isFinite(v) && v > 0)
  && free >= peak + margin;
if (run.single_writer !== true) report.notes.push('single-writer fence is not active');
else if (missing.length) report.notes.push(...missing.map((gate) => `operator gate required: ${gate}`));
else if (!count) report.notes.push('independent fixture evidence is required');
else if (phase === 'capacity' && !(
  fits(measured.target_free_gib, measured.target_peak_gib, measured.target_margin_gib) &&
  fits(measured.archive_free_gib, measured.archive_peak_gib, measured.archive_margin_gib)
)) report.notes.push('measured target and archive capacity with margin is required');
else report.status = 'ready';
return [{ json: { ...run, reports: [...(run.reports || []), report] } }];
"""


def workflow() -> dict:
    nodes = [{"id": str(uuid5(NAMESPACE_URL, "docker-migration/manual")), "name": "Manual Trigger",
              "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [0, 0], "parameters": {}}]
    connections = {}
    for index, phase in enumerate(PHASES, start=1):
        name = phase.replace("_", " ").capitalize()
        policy = f"const phase = {json.dumps(phase)};\nconst gates = {json.dumps(REQUIRED_GATES[phase])};\n"
        connections[nodes[-1]["name"]] = {"main": [[{"node": name, "type": "main", "index": 0}]]}
        nodes.append({"id": str(uuid5(NAMESPACE_URL, f"docker-migration/{phase}")), "name": name,
                      "type": "n8n-nodes-base.code", "typeVersion": 2, "position": [index * 240, 0],
                      "parameters": {"jsCode": policy + ASSESS_PHASE}})
    return {"name": "Docker migration offline gate monitor", "active": False,
            "settings": {"executionOrder": "v1"}, "nodes": nodes, "connections": connections}


if __name__ == "__main__":
    destination = Path(__file__).with_name("n8n_workflows") / "docker-migration.json"
    destination.write_text(json.dumps(workflow(), indent=2) + "\n", encoding="utf-8")
