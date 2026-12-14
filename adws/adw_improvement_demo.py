#!/usr/bin/env python3
"""Run two linked RSI generations with a deterministic worker and a scratch prompt."""
from __future__ import annotations

import argparse
import json
from contextlib import ExitStack
from pathlib import Path

from agent_improvement.demo_fixture import FIND, FIXED, PROMPT, FakeSydney, MemoryEnvironment
from agent_improvement.gates import EnvironmentPromotionPolicy
from agent_improvement.improvers import FileImprover
from agent_improvement.models import CycleRecord, CycleState
from agent_improvement.observe import RedactingEvents
from agent_improvement.profiles import sydney_profile
from agent_improvement.service import Workspace, open_cycle
from agent_improvement.sydney import ReferenceEvidence
from debug_pilot.events import SssfDebugEvents
from debug_pilot.faults import NoFaults
from debug_pilot.interfaces import IPilotStep, IPhaseProbe
from debug_pilot.monitored_phase import MonitoredPhase
from n8n_bridge.models import ImprovementDemoSummary
from sssf_roles import ManualContextPhaseExecutor, PrintLifecycleLog, SessionRunFactory, SssfConfigLoader

FOLLOW_UP = frozenset({ "resolve", "evidence", "baseline", "report" })


class FollowUpPhase:
    """Distinguish generation two in SSSF and the bridge's ordered phase feed."""

    def __init__( self, step: IPilotStep ):
        self._step = step
        self.key = f"follow_up_{ step.key }"
        self.name = f"follow_up_{ step.name }"
        self.description = step.description
        self.purpose = step.purpose

    def perform( self, probe: IPhaseProbe ) -> None:
        self._step.perform( probe )

    def dispose( self ) -> None:
        self._step.dispose()


def run_generation( workspace, run, executor, *, improver=None, parent="" ) -> CycleRecord:
    record, _ = open_cycle( workspace, environment="demo", adw_id=run.adw_id, parent_cycle=parent,
                            requested_by="n8n manual test" )
    cycle = workspace.cycle( record, improver )
    events = RedactingEvents( SssfDebugEvents( run ), { "cycle_id": record.cycle_id, "environment": "demo" })
    with ExitStack() as cleanup:
        for step in cycle.phases():
            if parent and step.key not in FOLLOW_UP:
                continue
            phase = MonitoredPhase( FollowUpPhase( step ) if parent else step, run.adw_id, events, NoFaults())
            cleanup.callback( phase.close )
            executor.execute( run, phase )
    return cycle.record


def run_demo( workspace: Workspace, run, executor, improver: FileImprover ) -> ImprovementDemoSummary:
    first = run_generation( workspace, run, executor, improver=improver )
    if first.state != CycleState.ACTIVATED:
        raise RuntimeError( f"demo candidate ended { first.state.value }: { first.reason }" )
    second = run_generation( workspace, run, executor, parent=first.cycle_id )
    if second.state != CycleState.NO_DEFICIENCY or second.baseline_revision != first.activated_revision:
        raise RuntimeError( f"follow-up did not pass on the activated revision: { second.reason }" )

    return ImprovementDemoSummary(
        first_cycle_id=first.cycle_id, first_outcome=first.state.value,
        follow_up_cycle_id=second.cycle_id, follow_up_outcome=second.state.value,
        baseline_revision=first.baseline_revision, activated_revision=first.activated_revision,
        follow_up_baseline_revision=second.baseline_revision,
        baseline_training_failures=sum( len( score.failed ) for score in first.baseline ),
        follow_up_training_failures=sum( len( score.failed ) for score in second.baseline ),
        regressions=len( first.regressions ), gates={ gate.name: gate.decision for gate in first.gates })


def main() -> int:
    parser = argparse.ArgumentParser( description=__doc__ )
    parser.add_argument( "prompt" )
    parser.add_argument( "--adw-id", required=True )
    parser.add_argument( "--result-out", type=Path, required=True )
    args = parser.parse_args()

    logger = PrintLifecycleLog()
    loader = SssfConfigLoader( logger )
    config = loader.load( "adws/adw_sssf_config/sssf.config.yaml" )
    loader.validate( config, [] )
    run = SessionRunFactory( logger ).create( config, args.adw_id )
    executor = ManualContextPhaseExecutor( logger )

    work_dir = args.result_out.parent
    environment = MemoryEnvironment( "demo", PROMPT, False )
    base = sydney_profile()
    profile = base.model_copy( update={
        "model": "synthetic", "evidence": ReferenceEvidence([]),
        "environments": { "demo": lambda: environment },
        "promotion": EnvironmentPromotionPolicy( standing={ "demo": "demo-policy" }, people={} ),
        "runner": lambda store, _work: FakeSydney( store ),
        "budgets": base.budgets.model_copy( update={ "max_generations": 2, "pace_seconds": 0.0 }),
    })
    patch = work_dir / "demo-proposal.json"
    patch.write_text( json.dumps({ "find": FIND, "replace": FIXED, "summary": "Teach strict JSON requests",
                                  "expected_benefit": "The fixture accepts the status request" }), encoding="utf-8" )
    try:
        summary = run_demo( Workspace( profile, work_dir / "improvement" ), run, executor,
                            FileImprover( patch, author="demo fixture" ))
    except Exception as error:
        run.finish( accepted=False, reason=str( error ))
        raise
    args.result_out.write_text( json.dumps({ "outcome": summary.follow_up_outcome,
                                            "improvement": summary.model_dump() }), encoding="utf-8" )
    return run.finish( accepted=True, reason="the follow-up passed on the activated demo revision" )


if __name__ == "__main__":
    raise SystemExit( main() )
