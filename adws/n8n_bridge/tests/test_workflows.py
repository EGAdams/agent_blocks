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
    assert json.loads(( WORKFLOWS / "scala-file-scan.json" ).read_text()) == generate.scala_file_scan_workflow()
    assert json.loads(( WORKFLOWS / "scala-freezer-scan.json" ).read_text()) == generate.scala_file_scan_workflow( "scala_freezer_scan", "freezer" )


def test_scala_file_scan_is_manual_defaults_to_dry_run_and_has_a_wait_per_phase() -> None:
    workflow = generate.scala_file_scan_workflow()
    assert [ n[ "type" ] for n in workflow[ "nodes" ] if n[ "type" ].lower().endswith( "trigger" )] == [ "n8n-nodes-base.manualTrigger" ]
    waits = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ] if n[ "type" ] == "n8n-nodes-base.wait" ]
    assert waits == [ *load_table()[ "scala_file_scan" ].phases, "result" ]
    start = next( n for n in workflow[ "nodes" ] if n[ "name" ] == "Scan to File" )
    assert json.loads( start[ "parameters" ][ "jsonOutput" ])[ "mode" ] == "dry_run"
    assert load_table()[ "scala_file_scan" ].params[ "mode" ].default == "dry_run"


def test_scala_freezer_scan_starts_a_real_scan_and_files_it() -> None:
    workflow = generate.scala_file_scan_workflow( "scala_freezer_scan", "freezer" )
    waits = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
              if n[ "type" ] == "n8n-nodes-base.wait" and n[ "parameters" ].get( "resume" ) == "webhook"
              and not n[ "name" ].startswith(( "Fix ", "Apply " ))]
    assert waits == [ *load_table()[ "scala_freezer_scan" ].phases, "result" ] and waits[ 0 ] == "capture"
    start = next( n for n in workflow[ "nodes" ] if n[ "name" ] == "Scan to File" )
    assert json.loads( start[ "parameters" ][ "jsonOutput" ]) == { "scanner": "freezer", "mode": "file", "folder": "" }
    assert "scan:" not in next( n for n in workflow[ "nodes" ] if n[ "name" ] == "Start ADW Run" )[ "parameters" ][ "jsonBody" ]
    assert json.loads(( WORKFLOWS / "omaps-prompt-writer.json" ).read_text()) == generate.omaps_prompt_workflow()


def test_freezer_scan_asks_where_it_went_and_routes_a_no_to_a_sonnet_proposal_that_waits_for_approval() -> None:
    workflow = generate.scala_file_scan_workflow( "scala_freezer_scan", "freezer" )
    by_name = { n[ "name" ]: n for n in workflow[ "nodes" ]}
    forms = [ n[ "name" ] for n in workflow[ "nodes" ] if n[ "parameters" ].get( "resume" ) == "form" ]
    assert forms == [ "Is This Right?", "Apply This Change?" ]
    link = workflow[ "connections" ]
    assert link[ "ADW Accepted?" ][ "main" ][ 0 ][ 0 ][ "node" ] == "Where It Went"
    assert [ o[ 0 ][ "node" ] for o in link[ "Right?" ][ "main" ]] == [ "Confirmed", "Your Correction" ]
    assert link[ "Your Correction" ][ "main" ][ 0 ][ 0 ][ "node" ] == "Fix Start"
    assert [ o[ 0 ][ "node" ] for o in link[ "Approved?" ][ "main" ]] == [ "Apply Start", "Not Applied" ]
    body = by_name[ "Fix Start" ][ "parameters" ][ "jsonBody" ]
    assert "scala_correction" in body and "scala_correction_apply" in by_name[ "Apply Start" ][ "parameters" ][ "jsonBody" ]
    assert "Machine" not in json.dumps( by_name[ "Where It Went" ])  # it shows the machine the ADW named, nothing hard-coded
    phases = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
               if n[ "name" ].startswith( "Fix " ) and n[ "parameters" ].get( "resume" ) == "webhook" ]
    assert phases == [ *load_table()[ "scala_correction" ].phases, "result" ]
    apply_phases = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
                     if n[ "name" ].startswith( "Apply " ) and n[ "parameters" ].get( "resume" ) == "webhook" ]
    assert apply_phases == [ *load_table()[ "scala_correction_apply" ].phases, "result" ]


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


def test_the_result_reader_keeps_where_a_page_went_and_the_ledger_never_sees_it(tmp_path) -> None:
    from n8n_bridge.result_summary import ResultFileSummary
    path = tmp_path / "result.json"
    path.write_text( json.dumps({ "outcome": "filed", "problems": [], "filed": { "machine": "M", "place": "filed", "folder": "documents_511/x",
                                  "destination": "/c/documents_511/x/2026-01-01_x_title.jpg", "file_name": "2026-01-01_x_title.jpg" }}))
    summary = ResultFileSummary().read( path )
    assert summary is not None and summary.filed.machine == "M" and summary.filed.file_name.endswith( "title.jpg" )
    from n8n_bridge import ledger
    assert "filed" not in json.dumps( ledger.__dict__.get( "FIELDS", "" )) and "filed" not in open( ledger.__file__ ).read()


def test_the_prompt_writer_workflow_waits_per_phase_and_holds_no_logic() -> None:
    workflow = generate.omaps_prompt_workflow()
    waits = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
              if n[ "type" ] == "n8n-nodes-base.wait" ]
    assert waits == [ *load_table()[ "omaps_prompt" ].phases, "result" ]
    kinds = { n[ "type" ] for n in workflow[ "nodes" ]}
    assert not kinds & { "n8n-nodes-base.code", "n8n-nodes-base.function", "n8n-nodes-base.mySql",
                         "n8n-nodes-base.executeCommand", "n8n-nodes-base.readWriteFile" }
    assert "n8n-nodes-base.formTrigger" in kinds
    calls = [ n for n in workflow[ "nodes" ] if n[ "type" ] == "n8n-nodes-base.httpRequest" ]
    assert [ c[ "parameters" ][ "url" ] for c in calls ] == [ "http://127.0.0.1:5683/runs" ]
    names = { n[ "name" ] for n in workflow[ "nodes" ]}
    for source, outputs in workflow[ "connections" ].items():
        assert source in names and all( link[ "node" ] in names for branch in outputs[ "main" ] for link in branch )


def test_the_dashboard_startup_workflow_is_generated_and_waits_per_milestone() -> None:
    workflow = generate.dashboard_startup_workflow()
    assert json.loads(( WORKFLOWS / "dashboard-startup.json" ).read_text()) == workflow
    waits = [ n[ "parameters" ][ "options" ][ "webhookSuffix" ] for n in workflow[ "nodes" ]
              if n[ "type" ] == "n8n-nodes-base.wait" ]
    assert waits == [ *load_table()[ "dashboard_startup" ].phases, "result" ]
