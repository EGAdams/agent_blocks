"""Write the n8n workflow "Machine Supervisor · <machine>", one per machine.

    python3 adws/supervisor_mirror/workflow.py       rewrites workflows/<machine>.json from instances.json

Generated: never edit the JSON by hand. One execution is one supervisor ADW run that had already ended when it
was shown, so the workflow decides nothing and calls nothing. The path an execution took is the story: which lane,
which rungs of the ladder, and a red "ADW Failed" or "ADW Never Finished" at the end when the run went wrong.
There is no Code node in it.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__ in (None, ""):
    sys.path.insert(0, str(HERE.parent))

from supervisor_mirror.adapters.n8n import PATH                          # noqa: E402
from supervisor_mirror.lanes import LANES, OTHER                         # noqa: E402
from supervisor_mirror.models import Instance                            # noqa: E402

NAMESPACE = uuid.UUID("8f0d1a52-3b7e-4c55-9d5e-2f6f0b6f7a10")
RUN = "$('Supervisor ADW Ended').item.json.body"
WIDE, TALL = 260, 170
STEPS = ("rung 1", "rung 2", "rung 3", "fixed", "mail")
EXAMPLE = {
    "schema_version": 1, "machine": "TEST", "lane": "watch", "title": "pinned example: FAILED", "outcome": "failed",
    "adw": "watch", "adw_id": "00000000", "started": "2026-12-16T12:00:00Z", "ended": "2026-12-16T12:00:03Z",
    "seconds": 3, "state": "permanent_failure", "retryable": False, "line": "a pinned example, not a real run",
    "repeats": 0, "incident": None, "look": ["run.log"],
}


def workflow_id(machine: str) -> str:
    return f"machSupMirror{machine}"


def load_instances(path: Path = HERE / "instances.json") -> dict[str, Instance]:
    return {item["machine"]: Instance.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))}


def _id(name: str) -> str:
    return str(uuid.uuid5(NAMESPACE, name))


def _node(name: str, kind: str, version: float, x: int, y: int, parameters: dict, notes: str = "") -> dict:
    node = {"parameters": parameters, "name": name, "id": _id(name), "type": f"n8n-nodes-base.{kind}",
            "typeVersion": version, "position": [x * WIDE, y * TALL]}
    if kind == "webhook":
        node["webhookId"] = _id(f"webhook-{name}")               # without one, n8n prefixes the path
    if notes:
        node.update({"notes": notes, "notesInFlow": True})
    return node


def _show(name: str, x: int, y: int, fields: str, notes: str = "") -> dict:
    """A node that only shows: its output is what there is to read when it is opened."""
    return _node(name, "set", 3.4, x, y, {"mode": "raw", "jsonOutput": f"={{{{ JSON.stringify({fields}) }}}}",
                                          "options": {}}, notes)


def _switch(name: str, x: int, y: int, value: str, keys: list[str], fallback: str, notes: str = "") -> dict:
    """Fixed keys, one output each, and one for everything else."""
    rules = [{"conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
        "conditions": [{"id": _id(f"{name}-{key}"), "leftValue": f"={{{{ {value} }}}}", "rightValue": key,
                        "operator": {"type": "string", "operation": "equals"}}],
        "combinator": "and"}, "renameOutput": True, "outputKey": key} for key in keys]
    return _node(name, "switch", 3.2, x, y, {"rules": {"values": rules},
                 "options": {"fallbackOutput": "extra", "renameFallbackOutput": fallback}}, notes)


def _stop(name: str, x: int, y: int, message: str, notes: str) -> dict:
    return _node(name, "stopAndError", 1, x, y, {"errorType": "errorMessage", "errorMessage": message}, notes)


def _rung(number: int) -> str:
    return f"Rung {number}"


def build(instance: Instance) -> dict:
    machine, lanes = instance.machine, [*LANES, OTHER]
    run = ("{ machine: r.machine, adw: r.adw, adw_id: r.adw_id, task_id: r.task_id, started: r.started, ended: r.ended, "
           "seconds: r.seconds, outcome: r.outcome, state: r.state, retryable: r.retryable, line: r.line, "
           "error_type: r.error_type, where: r.where, repeats: r.repeats, repeat_adw_ids: r.repeat_adw_ids, "
           "recovered_after: r.recovered_after, look: r.look }")
    of = f"(r => ({run}))({RUN})"
    nodes = [
        _node("Supervisor ADW Ended", "webhook", 2, 0, 4, {
            "httpMethod": "POST", "path": PATH, "responseMode": "onReceived",
            "options": {"ipWhitelist": ",".join(instance.allow)}},
            f"{machine}'s mirror posts one supervisor ADW run that has ended. It answers this machine only."),
        _switch("Which ADW", 1, 4, f"{RUN}.lane", [lane.key for lane in LANES], "other"),
    ]
    links: dict[str, list[list[str]]] = {"Supervisor ADW Ended": [["Which ADW"]],
                                         "Which ADW": [[lane.node] for lane in lanes]}
    for row, lane in enumerate(lanes):
        fields = of
        if lane.key == "supervise":
            fields = (f"(r => ({{ incident: r.incident?.id, status: r.incident?.status, drill: r.incident?.drill, "
                      f"failing: r.incident?.failing, run: {run} }}))({RUN})")
        elif lane.key == "routine":
            fields = f"(r => ({{ from: r.started, to: r.ended, summary: r.line, runs: r.routine }}))({RUN})"
        nodes.append(_show(lane.node, 2, row, fields, lane.note))
        links[lane.node] = [["How It Ended"]]

    # The repair ladder: each rung is followed by what the incident file says came next.
    nodes.append(_switch("Who Was Woken", 3, 1, f"{RUN}.incident?.next ?? 'end'", list(STEPS), "end"))
    links["Incident Opened"] = [["Who Was Woken"]]
    after = {"fixed": "Repaired", "mail": "High Priority Mail", **{f"rung {n}": _rung(n) for n in (1, 2, 3)}}
    links["Who Was Woken"] = [[after[step]] for step in STEPS] + [["How It Ended"]]
    for number, who in ((1, "This machine's supervisor."), (2, "The next machine's supervisor, over SSH."),
                        (3, "The third machine's supervisor.")):
        mine = f"({RUN}.incident?.rungs ?? []).filter(a => a.rung === {number}).at(-1)"
        nodes.append(_show(_rung(number), 2 + 2 * number, 1, f"{mine} ?? {{}}", who + " Code rechecks after it."))
        nodes.append(_switch(f"After Rung {number}", 3 + 2 * number, 1, f"({mine})?.next ?? 'end'", list(STEPS), "end"))
        links[_rung(number)] = [[f"After Rung {number}"]]
        # A step back to an earlier rung cannot happen, and n8n must never be given a loop.
        links[f"After Rung {number}"] = [
            [after[step]] if step not in {f"rung {n}" for n in range(1, number + 1)} else ["How It Ended"]
            for step in STEPS] + [["How It Ended"]]
    nodes += [
        _show("Repaired", 10, 0, f"{{ incident: {RUN}.incident?.id, status: {RUN}.incident?.status, "
              f"fixed_by: ({RUN}.incident?.rungs ?? []).filter(a => a.fixed).map(a => a.machine) }}",
              "Every failing check passed again."),
        _show("High Priority Mail", 10, 1, f"{{ incident: {RUN}.incident?.id, "
              f"needs: ({RUN}.incident?.rungs ?? []).map(a => a.machine + ': ' + a.needs), "
              f"still_failing: ({RUN}.incident?.rungs ?? []).at(-1)?.still_failing }}",
              "No supervisor repaired it. EG is sent a prompt for a more capable agent."),
        _switch("How It Ended", 11, 4, f"{RUN}.outcome", ["succeeded", "failed"], "unfinished"),
        _show("ADW Finished", 12, 3, of, "The run did what it was for."),
        _stop("ADW Failed", 12, 4,
              f"={{{{ {RUN}.machine + ' ' + {RUN}.adw + ' [' + {RUN}.adw_id + '] ' + {RUN}.state + ': ' + {RUN}.line "
              f"+ ({RUN}.repeats ? ' (and ' + {RUN}.repeats + ' more like it)' : '') }}}}",
              "The ADW said it failed, or an exception ended it. The node before holds the whole record."),
        _stop("ADW Never Finished", 12, 5,
              f"={{{{ {RUN}.machine + ' ' + {RUN}.adw + ' [' + {RUN}.adw_id + '] ' + {RUN}.line }}}}",
              "Its process is gone and it recorded no ending."),
    ]
    links["Repaired"] = links["High Priority Mail"] = [["How It Ended"]]
    links["How It Ended"] = [["ADW Finished"], ["ADW Failed"], ["ADW Never Finished"]]
    nodes.append({"parameters": {"width": 620, "height": 250, "content": (
        f"## Machine Supervisor · {machine}\nEach execution is **one supervisor ADW run**. Red means that run failed "
        "or never finished. Open the lane's node for its adw_id, its answer and where to read more.\n\n"
        "The same failure again within the hour is counted, not shown. Runs that only looked are in **Routine Runs**, "
        "every 30 minutes; if those stop, the mirror has stopped.\n\nRunning this workflow again repeats the picture, "
        "never the repair.")}, "name": "Read Me", "id": _id("Read Me"), "type": "n8n-nodes-base.stickyNote",
        "typeVersion": 1, "position": [0, -320]})
    return {
        "id": workflow_id(machine), "name": f"Machine Supervisor · {machine}", "nodes": nodes,
        "connections": {name: {"main": [[{"node": to, "type": "main", "index": 0} for to in output]
                                        for output in outputs]} for name, outputs in links.items()},
        "active": False, "pinData": {"Supervisor ADW Ended": [{"json": {"headers": {}, "body": EXAMPLE}}]},
        "settings": {"executionOrder": "v1", "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all",
                     "saveManualExecutions": True, "callerPolicy": "none", "executionTimeout": 60},
        "meta": {"generatedBy": "adws/supervisor_mirror/workflow.py"}, "tags": [],
    }


def write(folder: Path = HERE / "workflows") -> list[Path]:
    folder.mkdir(exist_ok=True)
    written = []
    for machine, instance in load_instances().items():
        path = folder / f"{machine.lower()}.json"
        path.write_text(json.dumps(build(instance), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(path)
    return written


if __name__ == "__main__":
    for made in write():
        print(made)
