"""One operation as one SSSF run, one phase per step (Template Method over IOperation).

Arguments arrive as JSON on stdin or --args, never as paths or shell text. The last line printed is the answer.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

ADWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADWS))

from sssf_roles import (IPhaseHandle, LifecycleLogged, ManualContextPhaseExecutor,   # noqa: E402
                        PrintLifecycleLog, SessionRunFactory, SssfConfigLoader)
from adw_modules.data_types import PhaseParams                                       # noqa: E402

from .models import Answer                                                           # noqa: E402
from .operations import Context, Step                                                # noqa: E402


class StepPhase(LifecycleLogged):
    def __init__(self, step: Step, context: Context, log) -> None:
        LifecycleLogged.__init__(self, log)
        self._step, self._context = step, context

    @property
    def params(self) -> PhaseParams:
        return PhaseParams(name=self._step.name, kind="code", owner="dad_home", description=self._step.description)

    def act(self, handle: IPhaseHandle) -> str:
        line = self._step.act(self._context)
        handle.log(message=line)
        return line


def run_steps(steps: Sequence[Step], args: dict) -> Answer:
    log = PrintLifecycleLog()
    loader = SssfConfigLoader(log)
    config = loader.load(str(ADWS / "adw_sssf_config/sssf.config.yaml"))
    loader.validate(config, [])
    run = SessionRunFactory(log).create(config, None)
    executor = ManualContextPhaseExecutor(log)
    context: Context = {"args": args}
    try:
        for step in steps:
            executor.execute(run, StepPhase(step, context, log))
    except Exception as error:                  # the phase is already recorded as failed, in red
        line = f"{type(error).__name__}: {error}"[:800]
        run.finish(accepted=False, reason=line)
        return Answer(ok=False, line=line, adw_id=run.adw_id)
    run.finish()
    return Answer(ok=True, line=context.get("line", "done"), data=context.get("data", {}), adw_id=run.adw_id)


def read_args(argv: list[str] | None, description: str) -> dict:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--args", default=None, help="the operation's arguments as JSON ('-' reads stdin)")
    parsed = parser.parse_args(argv)
    raw = sys.stdin.read() if parsed.args == "-" else parsed.args
    return json.loads(raw) if raw else {}


def main(operation: str, description: str, argv: list[str] | None = None) -> int:
    from .kit import build
    answer = run_steps(build().operations[operation].steps(), read_args(argv, description))
    print(answer.model_dump_json(), flush=True)
    return 0 if answer.ok else 1
