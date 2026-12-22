"""Write the n8n workflow for one row of the bridge's ADW table: one Wait node per ADW phase.

    python3 adws/n8n_bridge/workflows/generate.py            rewrites mazda-finance-intake.json

The workflow decides nothing. It gives the bridge a correlation id and a document, then
waits at each phase's node until the bridge says the ADW finished that phase, so n8n's
execution view moves phase by phase with the run. The run's outcome is the ADW's: n8n
only turns "not accepted" into a failed execution, which is what makes a failure
visible in n8n as well as in the debugger and the supervisor.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( HERE.parent.parent ))

from n8n_bridge.table import load_table   # noqa: E402

BRIDGE = "http://127.0.0.1:5683"
NAMESPACE = uuid.UUID( "5b0e8d1a-6c1f-4f39-9a51-0d1c2a7e4b11" )

PHASE_NOTES = {
    "normalize": "Hash the file; the finance journal refuses work it has already done.",
    "classify":  "Receipt, invoice, statement, tax document, or not financial.",
    "extract":   "Read the document's fields.",
    "resolve":   "Vendor key, category, duplicate search against the books.",
    "judge":     "The one model call, only for what code could not decide.",
    "validate":  "Code checks the judgment before anything is written.",
    "commit":    "Write once, through the journal; an uncertain write halts.",
    "project":   "Bring the dashboard's copies up to date.",
    "verify":    "Read back what was written.",
    "publish":   "Report the outcome.",
}


def _id( name: str ) -> str:
    return str( uuid.uuid5( NAMESPACE, name ))


def _node( name: str, kind: str, version: float, x: int, y: int, parameters: dict, notes: str = "" ) -> dict:
    node = { "parameters": parameters, "name": name, "id": _id( name ), "type": kind,
             "typeVersion": version, "position": [ x, y ]}
    if kind in ( "n8n-nodes-base.webhook", "n8n-nodes-base.wait" ):
        node[ "webhookId" ] = _id( f"webhook-{ name }" )    # without one, n8n prefixes the path with workflow and node
    if notes:
        node.update({ "notes": notes, "notesInFlow": True })
    return node


def _assign( name: str, value: str, kind: str = "string" ) -> dict:
    return { "id": _id( f"assign-{ name }" ), "name": name, "value": value, "type": kind }


def _wait( name: str, suffix: str, x: int, y: int, minutes: int, notes: str ) -> dict:
    return _node( name, "n8n-nodes-base.wait", 1.1, x, y, {
        "resume": "webhook", "httpMethod": "POST", "responseMode": "onReceived",
        "limitWaitTime": True, "limitType": "afterTimeInterval",
        "resumeAmount": minutes, "resumeUnit": "minutes",
        "options": { "webhookSuffix": suffix }}, notes )


def _if( name: str, x: int, y: int, left: str, kind: str, operation: str, right: str = "" ) -> dict:
    single = operation in ( "true", "false", "exists", "notExists" )
    operator = { "type": kind, "operation": operation, **({ "singleValue": True } if single else {})}
    return _node( name, "n8n-nodes-base.if", 2.2, x, y, { "conditions": {
        "options": { "caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2 },
        "conditions": [{ "id": _id( f"{ name }-c" ), "leftValue": left, "rightValue": right, "operator": operator }],
        "combinator": "and" }, "options": {}})


def intake_workflow() -> dict:
    spec = load_table()[ "finance_intake" ]
    minutes = max( 1, spec.timeout_seconds // 60 )
    take = "($json.body ?? $json)"
    nodes = [
        _node( "Inbox Webhook", "n8n-nodes-base.webhook", 2, 0, 0,
               { "httpMethod": "POST", "path": "mazda-finance-intake", "responseMode": "onReceived", "options": {}},
               "POST { scan, org_id, doc_kind, correlation_id } -- scan names a file in the bridge's inbox." ),
        _node( "From Parent Workflow", "n8n-nodes-base.executeWorkflowTrigger", 1.1, 0, 200,
               { "inputSource": "passthrough" }, "A parent workflow passes its own correlation id down." ),
        _node( "Manual Test", "n8n-nodes-base.manualTrigger", 1, 0, 400, {}),
        _node( "Test Document", "n8n-nodes-base.set", 3.4, 220, 400, { "mode": "raw", "jsonOutput": json.dumps(
               { "scan": "n8n-test-letter.pdf", "org_id": 3, "doc_kind": "" }, indent=1 ), "options": {}},
               "A harmless test file in the inbox: not a bill, so nothing is written." ),
        _node( "Correlation", "n8n-nodes-base.set", 3.4, 440, 200, { "mode": "manual", "assignments": { "assignments": [
               _assign( "correlation_id", f"={{{{ { take }.correlation_id || 'n8n-' + $execution.id }}}}" ),
               _assign( "parent_correlation_id", f"={{{{ { take }.parent_correlation_id || '' }}}}" ),
               _assign( "scan", f"={{{{ { take }.scan }}}}" ),
               _assign( "source", f"={{{{ { take }.source || 'n8n Inbox' }}}}" ),
               _assign( "doc_kind", f"={{{{ { take }.doc_kind || '' }}}}" ),
               _assign( "org_id", f"={{{{ Number( { take }.org_id || 1 ) }}}}", "number" )]}, "options": {}},
               "One id for this run in n8n, the bridge, the debugger and the supervisor. Same id again = same run." ),
        _node( "Start ADW Run", "n8n-nodes-base.httpRequest", 4.2, 660, 200, {
               "method": "POST", "url": f"{ BRIDGE }/runs", "sendBody": True, "specifyBody": "json",
               "jsonBody": "={{ JSON.stringify({ adw: '" + spec.name + "', correlation_id: $json.correlation_id,"
                           " parent_correlation_id: $json.parent_correlation_id || null,"
                           " params: { scan: $json.scan, source: $json.source, doc_kind: $json.doc_kind,"
                           " org_id: $json.org_id }, resume_url: $execution.resumeUrl,"
                           " n8n_execution_id: $execution.id, n8n_workflow_id: $workflow.id }) }}",
               "options": { "response": { "response": { "neverError": True }}, "timeout": 30000 }},
               "Starts " + spec.script + " once. A repeated id returns the run already started." ),
        _if( "Bridge Accepted?", 880, 200, "={{ $json.adw_id }}", "string", "exists" ),
        _node( "Bridge Refused", "n8n-nodes-base.stopAndError", 1, 1100, 400,
               { "errorType": "errorMessage", "errorMessage": "={{ 'Bridge refused: ' + ( $json.error || 'no answer' ) }}" }),
    ]
    connections: dict = {
        "Inbox Webhook": { "main": [[{ "node": "Correlation", "type": "main", "index": 0 }]]},
        "From Parent Workflow": { "main": [[{ "node": "Correlation", "type": "main", "index": 0 }]]},
        "Manual Test": { "main": [[{ "node": "Test Document", "type": "main", "index": 0 }]]},
        "Test Document": { "main": [[{ "node": "Correlation", "type": "main", "index": 0 }]]},
        "Correlation": { "main": [[{ "node": "Start ADW Run", "type": "main", "index": 0 }]]},
        "Start ADW Run": { "main": [[{ "node": "Bridge Accepted?", "type": "main", "index": 0 }]]},
    }
    previous, output = "Bridge Accepted?", 0
    x = 1100
    for seq, phase in enumerate( spec.phases, start=1 ):
        name = f"{ seq:02d} { phase }"
        nodes.append( _wait( name, phase, x, 200 if seq % 2 else 40, minutes, PHASE_NOTES.get( phase, "" )))
        outputs = [[{ "node": name, "type": "main", "index": 0 }]]
        if previous == "Bridge Accepted?":
            outputs.append([{ "node": "Bridge Refused", "type": "main", "index": 0 }])
        connections[ previous ] = { "main": outputs }
        previous, x = name, x + 220
    nodes += [
        _wait( "Run Result", "result", x, 200, minutes, "Outcome and counts only -- never an amount or a vendor." ),
        _if( "ADW Accepted?", x + 220, 200, "={{ $json.body?.accepted }}", "boolean", "true" ),
        _node( "Done", "n8n-nodes-base.set", 3.4, x + 440, 120, { "mode": "manual", "assignments": { "assignments": [
               _assign( "correlation_id", "={{ $json.body.correlation_id }}" ),
               _assign( "adw_id", "={{ $json.body.adw_id }}" ),
               _assign( "outcome", "={{ $json.body.outcome }}" ),
               _assign( "replayed", "={{ $json.body.replayed }}", "boolean" ),
               _assign( "review_pending", "={{ $json.body.review_pending }}", "boolean" )]}, "options": {}}),
        _node( "ADW Failed", "n8n-nodes-base.stopAndError", 1, x + 440, 320, { "errorType": "errorMessage",
               "errorMessage": "={{ 'Mazda run ' + ( $json.body?.correlation_id ?? $('Correlation').first().json.correlation_id )"
                               " + ' (ADW ' + ( $json.body?.adw_id ?? '?' ) + '): ' + ( $json.body?.error ?? 'no result before the time limit' ) }}" }),
    ]
    connections[ previous ] = { "main": [[{ "node": "Run Result", "type": "main", "index": 0 }]]}
    connections[ "Run Result" ] = { "main": [[{ "node": "ADW Accepted?", "type": "main", "index": 0 }]]}
    connections[ "ADW Accepted?" ] = { "main": [[{ "node": "Done", "type": "main", "index": 0 }],
                                                 [{ "node": "ADW Failed", "type": "main", "index": 0 }]]}
    return {
        "id": "mazdaFinIntake01", "name": "Mazda · Finance Intake (ADW)", "nodes": nodes,
        "connections": connections, "active": False, "pinData": {},
        "settings": { "executionOrder": "v1", "saveManualExecutions": True,
                      "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all",
                      "callerPolicy": "workflowsFromSameOwner" },
        "meta": { "generatedBy": "adws/n8n_bridge/workflows/generate.py" },
        "tags": [],
    }


def batch_workflow() -> dict:
    """The parent: one correlation id for a batch, each document a child run that names it as parent."""
    nodes = [
        _node( "Start Batch", "n8n-nodes-base.manualTrigger", 1, 0, 0, {}),
        _node( "Batch", "n8n-nodes-base.set", 3.4, 220, 0, { "mode": "raw", "jsonOutput": json.dumps(
               { "documents": [ "n8n-test-letter.pdf" ], "org_id": 3 }, indent=1 ), "options": {}},
               "Files in the bridge's inbox." ),
        _node( "One per Document", "n8n-nodes-base.splitOut", 1, 440, 0, { "fieldToSplitOut": "documents",
               "include": "selectedOtherFields", "fieldsToInclude": "org_id", "options": {}}),
        _node( "Child Correlation", "n8n-nodes-base.set", 3.4, 660, 0, { "mode": "manual", "assignments": { "assignments": [
               _assign( "parent_correlation_id", "={{ 'batch-' + $execution.id }}" ),
               _assign( "correlation_id", "={{ 'batch-' + $execution.id + '-' + $itemIndex }}" ),
               _assign( "scan", "={{ $json.documents }}" ),
               _assign( "org_id", "={{ $json.org_id }}", "number" )]}, "options": {}},
               "The batch's id is every child's parent id." ),
        _node( "Mazda Finance Intake", "n8n-nodes-base.executeWorkflow", 1.2, 880, 0, {
               "source": "database", "workflowId": { "__rl": True, "value": "mazdaFinIntake01", "mode": "id" },
               "mode": "each", "options": { "waitForSubWorkflow": True }},
               "Each document is one child execution of the intake workflow." ),
    ]
    order = [ "Start Batch", "Batch", "One per Document", "Child Correlation", "Mazda Finance Intake" ]
    connections = { a: { "main": [[{ "node": b, "type": "main", "index": 0 }]]} for a, b in zip( order, order[ 1: ])}
    return { "id": "mazdaFinBatch001", "name": "Mazda · Finance Intake Batch (parent)", "nodes": nodes,
             "connections": connections, "active": False, "pinData": {},
             "settings": { "executionOrder": "v1", "saveManualExecutions": True,
                           "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all" },
             "meta": { "generatedBy": "adws/n8n_bridge/workflows/generate.py" }, "tags": []}


def improvement_demo_workflow() -> dict:
    spec = load_table()[ "improvement_demo" ]
    nodes = [
        _node( "Manual Trigger", "n8n-nodes-base.manualTrigger", 1, 0, 0, {},
               "Run both generations with a synthetic Sydney worker and a scratch prompt." ),
        _node( "Start Improvement Demo", "n8n-nodes-base.httpRequest", 4.2, 220, 0, {
               "method": "POST", "url": f"{ BRIDGE }/runs", "sendBody": True, "specifyBody": "json",
               "jsonBody": "={{ JSON.stringify({ adw: 'improvement_demo', correlation_id: 'rsi-demo-' + $execution.id,"
                           " resume_url: $execution.resumeUrl, n8n_execution_id: $execution.id,"
                           " n8n_workflow_id: $workflow.id }) }}",
               "options": { "timeout": 10000 }},
               "Starts the existing improvement engine with a fixed fixture and a fresh run directory." ),
    ]
    phase_labels = {
        "resolve_target": "Snapshot Current Prompt",
        "gather_evidence": "Gather Evidence",
        "evaluate_baseline": "Judge Baseline",
        "propose_improvement": "Propose Prompt Change",
        "prepare_candidate": "Prepare Candidate",
        "run_experiment": "Compare Both Revisions",
        "apply_gates": "Check Promotion Gates",
        "activate_and_verify": "Activate and Verify",
        "reject_or_roll_back": "Settle or Roll Back",
        "record_and_report": "Report First Generation",
        "follow_up_resolve_target": "Use Activated Revision",
        "follow_up_gather_evidence": "Read Parent Evidence",
        "follow_up_evaluate_baseline": "Judge Follow-Up Baseline",
        "follow_up_record_and_report": "Report Follow-Up",
    }
    for index, phase in enumerate( spec.phases ):
        follow_up = phase.startswith( "follow_up_" )
        x = ( 13 - index if follow_up else index ) * 235 + 455
        nodes.append( _wait( phase_labels[ phase ], phase, x, 240 if follow_up else 0, 1, "" ))
    nodes.extend([
        _wait( "Read Demo Result", "result", 235, 240, 1, "" ),
        _if( "Demo Passed?", 0, 240, "={{ $json.body?.accepted === true }}", "boolean", "true" ),
        _node( "Improvement Report", "n8n-nodes-base.set", 3.4, 0, 460, {
               "mode": "raw", "jsonOutput": "={{ JSON.stringify({ adw_id: $json.body.adw_id, ...$json.body.improvement }) }}",
               "options": {}}, "The follow-up starts from the revision activated by the first generation." ),
        _node( "Demo Failed", "n8n-nodes-base.stopAndError", 1, 235, 460, {
               "errorType": "errorMessage", "errorMessage": "={{ $json.body?.error ?? 'No demo result arrived before the time limit' }}" }),
    ])
    order = [ node[ "name" ] for node in nodes[ :-1 ]]
    connections = { a: { "main": [[{ "node": b, "type": "main", "index": 0 }]]}
                    for a, b in zip( order, order[ 1: ])}
    connections[ "Demo Passed?" ][ "main" ].append([{ "node": "Demo Failed", "type": "main", "index": 0 }])
    return { "id": "rsiManualDemo001", "name": "Recursive Self-Improvement / Manual Demo", "nodes": nodes,
             "connections": connections, "active": False, "pinData": {},
             "settings": { "executionOrder": "v1", "saveManualExecutions": True,
                           "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all",
                           "executionTimeout": 120, "callerPolicy": "none" },
             "meta": { "generatedBy": "adws/n8n_bridge/workflows/generate.py" }, "tags": []}


SCALA_NOTES = {
    "capture":     "Starts a real scan on the scanner, waits for it, keeps the original. Needs the scan token: SQMC only.",
    "check_seen":  "Refuse a missing or empty scan; stop here if this exact image was handled before.",
    "check_mazda": "Receipts and statements are Mazda's. Skipped when a folder is named.",
    "read_text":   "tesseract reads the page (skipped when Mazda or a folder already decided).",
    "classify":    "Pattern rules; Haiku only when they are under 0.90 sure.",
    "file":        "Copies (never moves) the scan into its folder, or the inbox. A dry run copies nothing.",
    "ask":         "Puts an inbox scan to EG on the company to-do list. A dry run never gets here.",
    "report":      "The one line a person reads. It stays in the run folder, not in n8n.",
}


def scala_file_scan_workflow( row: str = "scala_file_scan", live: str = "" ) -> dict:
    """Run one scan through Scala's file-scan ADW by hand, a Wait node per phase, to watch and debug it.

    `live` names a scanner ("freezer"): the ADW then starts a real scan itself instead of reading a file."""
    spec = load_table()[ row ]
    minutes = max( 1, spec.timeout_seconds // 60 )
    nodes = [
        _node( "Manual Test", "n8n-nodes-base.manualTrigger", 1, 0, 200, {}, "Press Execute workflow. Edit the next node to choose the scan." ),
        _node( "Scan to File", "n8n-nodes-base.set", 3.4, 220, 200, { "mode": "raw", "jsonOutput": json.dumps(
               { "scanner": live, "mode": "file", "folder": "" } if live else
               { "scan": "scan.jpg", "mode": "dry_run", "folder": "" }, indent=1 ), "options": {}},
               ( "scanner: which scanner to start. mode: file copies the scan into its folder for real; dry_run only decides. "
                 "folder: optional, e.g. bills_511/water, skips classification." ) if live else "scan: a file in the bridge's inbox (adws/adw_data/n8n_bridge/inbox) -- copy a freezer scan there first. "
               "mode: dry_run decides and reports but copies and records nothing; file does it for real. "
               "folder: optional, e.g. bills_511/water, skips classification." ),
        _node( "Correlation", "n8n-nodes-base.set", 3.4, 440, 200, { "mode": "manual", "assignments": { "assignments": [
               _assign( "correlation_id", "={{ 'scala-scan-' + $execution.id }}" ),
               _assign( "scan" if not live else "scanner", "={{ $json.scan }}" if not live else "={{ $json.scanner || '" + live + "' }}" ),
               _assign( "mode", "={{ $json.mode || '" + ( "file" if live else "dry_run" ) + "' }}" ),
               _assign( "folder", "={{ $json.folder || '' }}" )]}, "options": {}},
               "One id for this run in n8n, the bridge, the debugger and the supervisor." ),
        _node( "Start ADW Run", "n8n-nodes-base.httpRequest", 4.2, 660, 200, {
               "method": "POST", "url": f"{ BRIDGE }/runs", "sendBody": True, "specifyBody": "json",
               "jsonBody": "={{ JSON.stringify({ adw: '" + spec.name + "', correlation_id: $json.correlation_id,"
                           + ( " params: { scanner: $json.scanner, mode: $json.mode, folder: $json.folder }," if live else
                           " params: { scan: $json.scan, mode: $json.mode, folder: $json.folder }," )
                           + " resume_url: $execution.resumeUrl, n8n_execution_id: $execution.id,"
                             " n8n_workflow_id: $workflow.id }) }}",
               "options": { "response": { "response": { "neverError": True }}, "timeout": 30000 }},
               "Starts " + spec.script + " once. Find the run in the ADW Object Debugger by the adw_id." ),
        _if( "Bridge Accepted?", 880, 200, "={{ $json.adw_id }}", "string", "exists" ),
        _node( "Bridge Refused", "n8n-nodes-base.stopAndError", 1, 1100, 400,
               { "errorType": "errorMessage", "errorMessage": "={{ 'Bridge refused: ' + ( $json.error || 'no answer' ) }}" }),
    ]
    connections: dict = {
        "Manual Test": { "main": [[{ "node": "Scan to File", "type": "main", "index": 0 }]]},
        "Scan to File": { "main": [[{ "node": "Correlation", "type": "main", "index": 0 }]]},
        "Correlation": { "main": [[{ "node": "Start ADW Run", "type": "main", "index": 0 }]]},
        "Start ADW Run": { "main": [[{ "node": "Bridge Accepted?", "type": "main", "index": 0 }]]},
    }
    previous, x = "Bridge Accepted?", 1100
    for seq, phase in enumerate( spec.phases, start=1 ):
        name = f"{ seq:02d} { phase }"
        nodes.append( _wait( name, phase, x, 200 if seq % 2 else 40, minutes, SCALA_NOTES.get( phase, "" )))
        outputs = [[{ "node": name, "type": "main", "index": 0 }]]
        if previous == "Bridge Accepted?":
            outputs.append([{ "node": "Bridge Refused", "type": "main", "index": 0 }])
        connections[ previous ] = { "main": outputs }
        previous, x = name, x + 220
    nodes += [
        _wait( "Run Result", "result", x, 200, minutes, "Outcome only (filed, inbox, mazda, duplicate, dry_run, failed) -- never a folder or text." ),
        _if( "ADW Accepted?", x + 220, 200, "={{ $json.body?.accepted }}", "boolean", "true" ),
        _node( "Done", "n8n-nodes-base.set", 3.4, x + 440, 120, { "mode": "manual", "assignments": { "assignments": [
               _assign( "correlation_id", "={{ $json.body.correlation_id }}" ),
               _assign( "adw_id", "={{ $json.body.adw_id }}" ),
               _assign( "outcome", "={{ $json.body.outcome }}" )]}, "options": {}}),
        _node( "ADW Failed", "n8n-nodes-base.stopAndError", 1, x + 440, 320, { "errorType": "errorMessage",
               "errorMessage": "={{ 'Scala scan run ' + ( $json.body?.correlation_id ?? '?' )"
                               " + ' (ADW ' + ( $json.body?.adw_id ?? '?' ) + '): ' + ( $json.body?.error ?? 'no result before the time limit' ) }}" }),
    ]
    connections[ previous ] = { "main": [[{ "node": "Run Result", "type": "main", "index": 0 }]]}
    connections[ "Run Result" ] = { "main": [[{ "node": "ADW Accepted?", "type": "main", "index": 0 }]]}
    connections[ "ADW Accepted?" ] = { "main": [[{ "node": "Done", "type": "main", "index": 0 }],
                                                 [{ "node": "ADW Failed", "type": "main", "index": 0 }]]}
    return {
        "id": "scalaFreezerScan001" if live else "scalaFileScan001",
        "name": f"Scala · Scan the { live.title() } and File It (ADW)" if live else "Scala · File One Scan (ADW)", "nodes": nodes,
        "connections": connections, "active": False, "pinData": {},
        "settings": { "executionOrder": "v1", "saveManualExecutions": True,
                      "saveDataSuccessExecution": "all", "saveDataErrorExecution": "all",
                      "callerPolicy": "workflowsFromSameOwner" },
        "meta": { "generatedBy": "adws/n8n_bridge/workflows/generate.py" },
        "tags": [],
    }


def main() -> int:
    for name, workflow in (( "mazda-finance-intake.json", intake_workflow()),
                           ( "mazda-finance-intake-batch.json", batch_workflow()),
                           ( "recursive-self-improvement-demo.json", improvement_demo_workflow()),
                           ( "scala-file-scan.json", scala_file_scan_workflow()),
                           ( "scala-freezer-scan.json", scala_file_scan_workflow( "scala_freezer_scan", "freezer" ))):
        ( HERE / name ).write_text( json.dumps( workflow, indent=2 ) + "\n" )
        print( HERE / name )
    return 0


if __name__ == "__main__":
    sys.exit( main())
