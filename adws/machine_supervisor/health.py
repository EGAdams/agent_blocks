"""One colour per supervisor for the dashboard, from her status read. Pure: no files, no network, no model.

The dashboard's conventions (agent_bridge/docs/SUPERVISOR_RELIABILITY_REPAIR_2026-12-10.md):

    green         healthy, or the work is verified complete
    yellow        working, waiting or recovering (a failing check she is on, a restart the watchdog proved,
                  queued todos, held mail, a machine that is switched off and is allowed to be)
    yellow_blink  waiting on another agent: a handoff she sent has not been carried or answered yet
    red           a failure or a blocker a person must look at: an always-on machine that does not answer, a check
                  she gave up on (left alone), or something the Level-3 watchdog could not fix or would not touch
"""
from __future__ import annotations

GREEN, YELLOW, BLINK, RED = "green", "yellow", "yellow_blink", "red"


def colour(data: dict, always_on: bool = True) -> dict:
    """{"colour": ..., "reasons": [...]}: the worst colour that applies, and every reason for it."""
    if data.get("state") == "unreachable":
        if always_on:
            return {"colour": RED, "reasons": ["the machine does not answer"]}
        return {"colour": YELLOW, "reasons": ["switched off, which is normal for this machine"]}
    red, yellow, blink = [], [], []
    left_alone = set(data.get("left_alone") or {})
    for name in data.get("failing") or []:
        (red if name in left_alone else yellow).append(
            f"{name}: the supervisor gave up; it needs a person" if name in left_alone else f"{name} failing")
    watchdog = data.get("watchdog") or {}
    for finding in watchdog.get("findings") or []:
        if finding.get("state") in ("failed", "left_alone"):
            red.append(f"watchdog: {finding.get('target')} {finding.get('state')}: {finding.get('detail', '')[:160]}")
        elif finding.get("state") in ("recovering", "recovered"):
            yellow.append(f"watchdog: {finding.get('target')} {finding.get('state')}")
    if data.get("supervisor_awake"):
        yellow.append("the supervisor is working")
    if data.get("todos_in_process"):
        description = "running" if data.get("supervisor_awake") else "awaiting recovery"
        yellow.append(f"{data['todos_in_process']} todo(s) {description}")
    if data.get("queued_todos"):
        yellow.append(f"{data['queued_todos']} todos queued")
    if data.get("held_mail"):
        yellow.append(f"{data['held_mail']} mails held")
    if data.get("outbox"):
        blink.append(f"{data['outbox']} handoffs waiting on another machine's supervisor")
    for name, reasons in ((RED, red), (BLINK, blink), (YELLOW, yellow)):
        if reasons:
            return {"colour": name, "reasons": red + blink + yellow}
    return {"colour": GREEN, "reasons": ["every check passing"]}
