"""Fixed diagnostics for the already authenticated Dad machine worker."""
import os
from concurrent.futures import ThreadPoolExecutor
import re
import select
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

import dad_pty_demo as tty
from agent_bridge_worker.models import AgentOutcome, ClaimedTask, OutcomeKind
from agent_bridge_worker.ports import GatewayError, IAgentAdapter, Signal
from agent_bridge_worker.redaction import SecretScanner

from dad_terminal import COMMANDS, exchange

LIMIT = 8192
TIMEOUT = 3.0
PROMPT = b"adamsl@dadscomputer:~$ "


class Diagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    computer: Literal["diagnostic"]
    machine: Literal["DAD"]
    command: Literal["df -h", "free -h", "uptime", "lsblk", "systemctl --failed", "ip -br addr"]


class CommandProgress(BaseModel):
    state: Literal["running", "stopped", "waiting for input", "completed", "failed"]
    pid: int | None
    elapsed_ms: int
    last_progress_at: float
    last_output_at: float | None
    exit_status: int | None


def capture(request: Diagnostic, received: float, observe=lambda state, pid, output=False: None) -> tuple[int, bytes, float | None, str]:
    data = bytearray()
    first = None
    reason = ""
    with subprocess.Popen(COMMANDS[request.command], cwd="/", stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
                          env={"LC_ALL": "C", "SYSTEMD_PAGER": "cat", "SYSTEMD_COLORS": "0"}) as proc:
        try:
            observe("running", proc.pid)
            stopped = False
            while True:
                change = os.waitid(os.P_PID, proc.pid, os.WSTOPPED | os.WCONTINUED | os.WNOHANG)
                if change:
                    stopped = change.si_code == os.CLD_STOPPED
                    observe("stopped" if stopped else "running", proc.pid)
                remaining = received + TIMEOUT - time.monotonic()
                if remaining <= 0:
                    reason = "timeout"
                    break
                if not select.select([proc.stdout], [], [], min(.1, remaining))[0]:
                    continue
                chunk = os.read(proc.stdout.fileno(), LIMIT + 1 - len(data))
                if not chunk:
                    proc.wait(timeout=max(0, received + TIMEOUT - time.monotonic()))
                    break
                if first is None:
                    first = round((time.monotonic() - received) * 1000, 3)
                observe("stopped" if stopped else "running", proc.pid, True)
                data.extend(chunk)
                if re.search(rb"(?i)(password|passphrase|passwd|enter pin|verification code)[^\n]{0,100}[:?]", data):
                    observe("waiting for input", proc.pid)
                    reason = "authentication required"
                    break
                if re.search(rb"(?i)(?:press (?:enter|return)|enter input:|\[y/n\])\s*$", data):
                    observe("waiting for input", proc.pid)
                    reason = "input required"
                    break
                if len(data) > LIMIT:
                    reason = "output limit"
                    break
        except subprocess.TimeoutExpired:
            reason = "timeout"
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
    return proc.returncode, bytes(data), first, reason


def redraw(command: str, output: str) -> int:
    frame = tty.CLEAR + (PROMPT + b"\r\n") * 2 + PROMPT + command.encode() + b"\r\n"
    return tty.mirror(tty.console_login(), frame + output.replace("\n", "\r\n").encode() + PROMPT)


class DadDiagnostics:
    def __init__(self, status: IAgentAdapter, token: str, display: Callable[[str, str], int] = exchange, event=None):
        self.event = event
        self.status, self.token, self.display = status, token, display

    def run(self, task: ClaimedTask, workdir: Path, keep_alive: Callable[[], Signal]) -> AgentOutcome:
        received = time.monotonic()
        try:
            request = Diagnostic.model_validate_json(task.prompt)
        except ValidationError:
            return self.status.run(task, workdir, keep_alive)
        if (task.agent, task.workspace, task.operation, task.approval_mode) != (
                "dad-computer", "dad-computer", "inspect", "read_only") or os.geteuid() == 0:
            return AgentOutcome(kind=OutcomeKind.REFUSED, summary="Diagnostic scope refused")
        history = []
        last_output = None

        def deliver(message):
            try:
                self.event(task, "progress", message)
            except GatewayError:
                pass  # Retain the transitions in the completion record.

        def observe(state, pid, output=False, code=None):
            nonlocal last_output
            now = time.time()
            if output:
                last_output = now
                if history and history[-1]["last_output_at"] and now - history[-1]["last_progress_at"] < .5:
                    return
            point = CommandProgress(state=state, pid=pid, elapsed_ms=int((time.monotonic()-received)*1000),
                                    last_progress_at=now, last_output_at=last_output, exit_status=code)
            history.append(point.model_dump())
            if self.event:
                sender.submit(deliver, point.model_dump_json())

        # Network writes must never block the child's pipe or timeout enforcement.
        with ThreadPoolExecutor(max_workers=1) as sender:
            try:
                code, raw, first, reason = capture(request, received, observe)
            except OSError:
                code, raw, first, reason = None, b"", None, "diagnostic unavailable"
            return self._finish(task, request, received, code, raw, first, reason, history, observe)

    def _finish(self, task, request, received, code, raw, first, reason, history, observe):
        output = raw.decode(errors="replace")
        scanner = SecretScanner([self.token, task.lease_token])
        if reason:
            output = f"[output withheld: {reason}]"
        elif scanner.found(output) or re.search(
                r"(?i)password|passphrase|passwd|secret|token|api[_-]?key|://[^\s/]*@|[^\x20-\x7e\n\t]", output):
            output, reason = "[output withheld]", "sensitive or unsafe output"
        output = output.rstrip("\n") + "\n"
        try:
            accepted = self.display(request.command, output)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            accepted = None
        ok = code == 0 and not reason
        observe("completed" if ok else "failed", history[-1]["pid"] if history else None, code=code)
        details = dict(**history[-1], lifecycle=history, command=request.command, output=output, error=reason,
                       tty_bytes=accepted, first_output_ms=first, verified=ok,
                       total_ms=round((time.monotonic() - received) * 1000, 3))
        return AgentOutcome(kind=OutcomeKind.SUCCEEDED if ok else OutcomeKind.FAILED,
                            performer="dad-terminal", summary=f"{request.command} exit {code}, "
                            + ("display write accepted" if accepted else "display unavailable"),
                            body=output, details=details)
