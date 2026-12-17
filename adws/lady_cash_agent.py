import json
import time

from agent_bridge_worker.models import AgentOutcome, OutcomeKind
from agent_bridge_worker.ports import GatewayError
from lady_cash import Command, NAME, exchange


class LadyCash:
    def __init__(self, event, control=exchange):
        self.event = event
        self.control = control

    def run(self, task, workdir, keep_alive):
        try:
            request = Command.model_validate_json(task.prompt)
            if (task.agent, task.workspace, task.sender, task.operation, task.approval_mode) != (
                    NAME, NAME, "chatgpt-bridge", "implement", "workspace_write"):
                raise ValueError()
        except ValueError:
            return AgentOutcome(kind=OutcomeKind.REFUSED, summary="Lady Cash command or scope refused")
        start = time.monotonic()
        history = []

        def observe(state):
            point = dict(command=request.command, state=state, last_progress_at=time.time(),
                         elapsed_ms=int(1000*(time.monotonic()-start)))
            history.append(point)
            try:
                self.event(task, "progress", json.dumps(point))
            except GatewayError:
                pass

        observe("running")
        try:
            result = self.control(request)
            kind, state = OutcomeKind.SUCCEEDED, "completed"
        except (OSError, ValueError):
            result = dict(error="Check Lady Cash session and single tab")
            kind, state = OutcomeKind.FAILED, "failed"
        observe(state)
        return AgentOutcome(kind=kind, performer=NAME, summary=f"Lady Cash {request.command} {state}",
                            details=dict(**result, lifecycle=history, command=request.command,
                                         verified="rect" in result or "scale" in result))
