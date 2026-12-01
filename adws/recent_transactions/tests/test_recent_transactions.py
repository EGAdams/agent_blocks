"""Offline: shaping, org routing and the store command line. No bank, no database."""
import json
import subprocess
from datetime import datetime
from pathlib import Path

from recent_transactions import page
from recent_transactions.directory import WorkbookOrgDirectory
from recent_transactions.models import OrgDecision, StoreOutcome
from recent_transactions.shaping import DebitStatementShaper, parse_amount, parse_date
from recent_transactions.sources import JsonFileReadSource
from recent_transactions.stores import ShellStatementStore

FIXTURE = Path( __file__ ).with_name( "fixture_read.json" )
WORKBOOK = Path.home() / "rol_finances" / "readable_documents" / "Known_Credit_Cards_and_Banks.xlsx"


def test_read_takes_account_bank_and_rows():
    read = JsonFileReadSource( FIXTURE ).read()
    assert read.ok and read.last4 == "5938" and read.bank == "Fifth Third Bank" and len( read.rows ) == 6


def test_failed_read_is_refused():
    bad = Path( __file__ ).with_name( "nope.json" )
    assert not JsonFileReadSource( bad ).read().ok


def test_shaping_keeps_only_posted_debits_and_names_the_rest():
    shaped = DebitStatementShaper().shape( JsonFileReadSource( FIXTURE ).read())
    assert [ t[ "description" ] for t in shaped.transactions ] == [ "Check 9338", "Debit Card Walgreens", "Online Pymt to Dte Energy" ]
    assert all( t[ "amount" ] < 0 for t in shaped.transactions )
    assert shaped.first_date == "2026-11-22" and shaped.last_date == "2026-11-28"
    assert sorted( s.reason.split( ":" )[ 0 ] for s in shaped.skipped ) == [ "credit", "pending, no posted date yet", "the page did not say debit or credit" ]


def test_date_and_amount_parsing():
    assert parse_date( "Nov 28, 2026" ).isoformat() == "2026-11-28" and parse_date( "soon" ) is None
    assert str( parse_amount( "$1,800.00" )) == "1800.00" and parse_amount( "" ) is None and parse_amount( "$0.00" ) is None


def test_org_routing_with_overrides(tmp_path):
    mine = tmp_path / "orgs.json"
    mine.write_text( json.dumps( { "3119": 3 } ))
    d = WorkbookOrgDirectory( WORKBOOK, mine )
    assert d.org_for( "5938" ).org_id == 1 and d.org_for( "5938" ).known
    assert d.org_for( "3119" ).org_id == 3            # EG's own account: the override beats the workbook
    assert d.org_for( "9999" ).org_id == 3 and not d.org_for( "9999" ).known
    assert d.org_for( "" ).org_id == 3


def test_store_command_dry_run_and_apply():
    shaped = DebitStatementShaper().shape( JsonFileReadSource( FIXTURE ).read())
    org = OrgDecision( org_id=1, known=True, reason="x" )
    store = ShellStatementStore( host="me@box" )
    dry = store._command( "/t", "s.json", "e.json", shaped, org, apply=False )
    live = store._command( "/t", "s.json", "e.json", shaped, org, apply=True )
    assert dry[ 0 ] == "ssh" and "--dry-run" in dry[ 2 ] and "--dry-run" not in live[ 2 ]
    assert "--org-id 1" in live[ 2 ] and "--document-kind source" in live[ 2 ]


def test_store_report_is_read_from_the_tools_json():
    done = subprocess.CompletedProcess( [], 0, stdout='noise\n{"ok": true, "dry_run": true, "transactions_parsed": 3, "stored": 2,'
                                                       ' "duplicates": 1, "expense_ids": [-1, -1], "problems": []}', stderr="" )
    out = ShellStatementStore._outcome( done, False )
    assert out.ok and out.stored == 2 and out.duplicates == 1 and out.expense_ids == []


def test_page_names_org_dry_run_and_skipped_rows():
    shaped = DebitStatementShaper().shape( JsonFileReadSource( FIXTURE ).read())
    html = page.render( shaped, OrgDecision( org_id=1, known=True, reason="in the workbook" ),
                        StoreOutcome( ran=True, dry_run=True, ok=True, parsed=3, stored=2, duplicates=1 ), datetime( 2026, 12, 1 ))
    assert "ORG 1" in html and "DRY RUN" in html and "Walgreens" in html and "Mystery" in html and "<script" not in html


def test_ledger_adds_each_id_once_and_keeps_the_newest(tmp_path):
    from recent_transactions import ledger
    first = ledger.merge( {}, [ 5, 6, -1 ], 1, "run1", 1.0 )
    again = ledger.merge( first, [ 6, 7 ], 1, "run2", 2.0 )
    assert [ e[ "id" ] for e in again[ "entries" ]] == [ 5, 6, 7 ]
    assert ledger.merge( { "entries": [ { "id": i } for i in range( 600 ) ] }, [ 9999 ], 1, "r", 3.0 )[ "entries" ][ -1 ][ "id" ] == 9999


def test_ledger_file_round_trip_and_dry_run_records_nothing(tmp_path):
    from recent_transactions.ledger import FileStoredLedger
    led = FileStoredLedger( str( tmp_path ))
    assert led.record( [], 1, "r" ) == 0 and not ( tmp_path / "recently_stored.json" ).exists()
    assert led.record( [ 4, 5 ], 1, "r" ) == 2 and led.record( [ 5, 6 ], 3, "r2" ) == 3


def test_store_warnings_are_read_and_become_ledger_notes_on_both_rows(tmp_path):
    from recent_transactions.ledger import FileStoredLedger, warnings_by_id
    done = subprocess.CompletedProcess( [], 0, stdout='{"ok": true, "dry_run": false, "stored": 1, "expense_ids": [3510],'
                                                       ' "warnings": [{"expense_id": 3510, "related_expense_ids": [3486],'
                                                       ' "message": "Same day and same amount"}]}', stderr="" )
    out = ShellStatementStore._outcome( done, True )
    assert out.warnings[ 0 ].expense_id == 3510 and out.warnings[ 0 ].related_expense_ids == [ 3486 ]
    warned = warnings_by_id( out.warnings )
    assert warned[ 3510 ] == "Same day and same amount" and "expense 3510" in warned[ 3486 ]
    led = FileStoredLedger( str( tmp_path ))
    assert led.record( [ 3509 ], 1, "r" ) == 1
    assert led.record( out.expense_ids, 1, "r2", warned ) == 3
    entries = { e[ "id" ]: e for e in json.loads(( tmp_path / "recently_stored.json" ).read_text())[ "entries" ]}
    assert "warning" not in entries[ 3509 ] and entries[ 3510 ][ "warning" ] and entries[ 3486 ][ "warning" ]


def test_a_dry_run_warning_shows_on_the_page_but_marks_nothing():
    from recent_transactions.ledger import warnings_by_id
    from recent_transactions.models import StoreWarning
    warning = StoreWarning( expense_id=-1, related_expense_ids=[ 3486 ], message="Two DTE bills of $106.94" )
    assert warnings_by_id( [ warning ]) == {}
    shaped = DebitStatementShaper().shape( JsonFileReadSource( FIXTURE ).read())
    html = page.render( shaped, OrgDecision( org_id=1, known=True, reason="in the workbook" ),
                        StoreOutcome( ran=True, dry_run=True, ok=True, warnings=[ warning ]), datetime( 2026, 12, 1 ))
    assert "Two DTE bills of $106.94" in html


def test_the_sign_in_picture_rides_with_the_read_to_the_store( tmp_path ):
    result = json.loads( FIXTURE.read_text())
    picture = tmp_path / "fifth_third_s_20261201-150300.jpg"
    picture.write_bytes( b"\xff\xd8 a picture" )
    result[ "data" ][ "private" ][ "sign_in_screenshot" ] = str( picture )
    read_file = tmp_path / "read.json"
    read_file.write_text( json.dumps( result ))
    assert JsonFileReadSource( read_file ).read().screenshot == str( picture )
    assert JsonFileReadSource( FIXTURE ).read().screenshot == ""
    shaped = DebitStatementShaper().shape( JsonFileReadSource( read_file ).read())
    org = OrgDecision( org_id=1, known=True, reason="x" )
    live = ShellStatementStore( host="me@box" )._command( "/t", "s.json", "e.json", shaped, org, True, [ "e.jpg" ])
    assert "--companion-file /t/e.jpg" in live[ 2 ]
    assert "--companion-file" not in ShellStatementStore( host="me@box" )._command( "/t", "s.json", "e.json", shaped, org, True )[ 2 ]


def test_local_staging_puts_every_file_in_one_folder( tmp_path ):
    a, b = tmp_path / "x" / "statement.json", tmp_path / "y" / "read.json"
    for f in ( a, b ):
        f.parent.mkdir()
        f.write_text( "{}" )
    where = Path( ShellStatementStore()._stage( [ a, b ]))
    assert sorted( p.name for p in where.iterdir()) == [ "read.json", "statement.json" ]
