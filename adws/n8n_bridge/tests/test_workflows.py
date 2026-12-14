"""The checked-in n8n workflows are generated from the ADW table and must stay in step with it."""
from __future__ import annotations

import json
from pathlib import Path

from n8n_bridge.table import load_table
from n8n_bridge.workflows import generate

WORKFLOWS = Path( generate.__file__ ).resolve().parent


def test_checked_in_files_match_the_generator() -> None:
    assert json.loads(( WORKFLOWS / "mazda-finance-intake.json" ).read_text()) == generate.intake_workflow()
    assert json.loads(( WORKFLOWS / "mazda-finance-intake-batch.json" ).read_text()) == generate.batch_workflow()
    assert json.loads(( WORKFLOWS / "recursive-self-improvement-demo.json" ).read_text()) == generate.improvement_demo_workflow()


def test_improvement_demo_is_manual_and_shows_both_generations() -> None:
    workflow = generate.improvement_demo_workflow()
    triggers = [ n[ "type" ] for n in workflow[ "nodes" ] if n[ "type" ].lower().endswith( "trigger" )]
    assert triggers == [ "n8n-nodes-base.manualTrigger" ]
    waits = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
              if n[ "type" ] == "n8n-nodes-base.wait" ]
    assert waits == [ *load_table()[ "improvement_demo" ].phases, "result" ]
    assert any( phase.startswith( "follow_up_" ) for phase in waits )


def test_one_wait_per_phase_in_the_adws_order_then_the_result() -> None:
    workflow = generate.intake_workflow()
    waits = [ n for n in workflow[ "nodes" ] if n[ "type" ] == "n8n-nodes-base.wait" ]
    suffixes = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in waits ]
    assert suffixes == [ *load_table()[ "finance_intake" ].phases, "result" ]
    names = { n[ "name" ] for n in workflow[ "nodes" ]}
    for source, outputs in workflow[ "connections" ].items():
        assert source in names
        for branch in outputs[ "main" ]:
            assert all( link[ "node" ] in names for link in branch )


def test_the_workflow_holds_no_business_logic() -> None:
    kinds = { n[ "type" ] for n in generate.intake_workflow()[ "nodes" ]}
    assert not kinds & { "n8n-nodes-base.code", "n8n-nodes-base.function", "n8n-nodes-base.mySql",
                         "n8n-nodes-base.executeCommand", "n8n-nodes-base.readWriteFile" }
    calls = [ n for n in generate.intake_workflow()[ "nodes" ] if n[ "type" ] == "n8n-nodes-base.httpRequest" ]
    assert [ c[ "parameters" ][ "url" ] for c in calls ] == [ "http://127.0.0.1:5683/runs" ]


def test_every_webhook_node_has_a_fixed_id_so_its_path_is_the_one_written() -> None:
    hooks = [ n for n in generate.intake_workflow()[ "nodes" ]
              if n[ "type" ] in ( "n8n-nodes-base.webhook", "n8n-nodes-base.wait" )]
    assert all( n.get( "webhookId" ) for n in hooks )
    assert len({ n[ "webhookId" ] for n in hooks }) == len( hooks )
