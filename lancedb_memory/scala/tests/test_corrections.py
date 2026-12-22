"""Offline tests for the correction cycle. Synthetic pages only: nothing here is a real document.

    .venv/bin/python scala/tests/test_corrections.py
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path( __file__ ).resolve()
sys.path.insert( 0, str( HERE.parents[ 2 ]))
sys.path.insert( 0, str( HERE.parents[ 3 ] / "adws" ))

from scala.cabinet import FilingCabinet
from scala.corrections import ( Correction, CorrectionBook, Replay, clean_title, copies_page_text, improvable, put_right )

SCALA = HERE.parents[ 1 ]
PAGE = "Widget Zoning Board. Notice of Hearing on a variance request. The hearing officer will decide the variance request."


def fresh_book( tmp: Path ) -> CorrectionBook:
    book = CorrectionBook( tmp / "book" )
    book.add( Correction( id="c1", at="x", sha256="a" * 64, right_folder="documents_511/zoning", right_title="zoning_hearing_notice" ), PAGE )
    return book


def test_clean_title():
    assert clean_title( "Probate: Affidavit of Heirship!" ) == "probate_affidavit_of_heirship"
    assert clean_title( "!!" ) == ""


def test_put_right_moves_the_copy_and_keeps_a_different_file():
    with tempfile.TemporaryDirectory() as raw:
        cabinet = FilingCabinet( Path( raw ))
        wrong = Path( raw ) / "documents_511" / "other" / "2026-01-01_other_abc.jpg"
        wrong.parent.mkdir( parents=True )
        wrong.write_bytes( b"page" )
        right = put_right( cabinet, wrong, "documents_511/zoning", "zoning_hearing_notice" )
        assert right.name == "2026-" + right.name[ 5: ] and right.name.endswith( "zoning_zoning_hearing_notice.jpg" ), right.name
        assert right.read_bytes() == b"page" and not wrong.exists()


def test_the_improvable_section_is_found_and_bounded():
    section = improvable( ( SCALA / "rules.py" ).read_text())
    assert section.startswith( "# >>> improvable" ) and section.endswith( "# <<< end improvable" ) and "TITLES" in section


def test_replay_fails_then_passes_when_a_rule_is_added():
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path( raw )
        book = fresh_book( tmp )
        rules = tmp / "rules.py"
        rules.write_text( ( SCALA / "rules.py" ).read_text())
        assert Replay( book ).failures( rules ), "the stock rules know nothing about zoning"
        text = rules.read_text().replace( "RULES: tuple[ CategoryRule, ... ] = (\n",
            'RULES: tuple[ CategoryRule, ... ] = (\n    CategoryRule( folder="documents_511/zoning", strong=( "variance request", "zoning board" ), weak=( "hearing", ) ),\n', 1 )
        text = text.replace( "TITLES: tuple[ tuple[ str, tuple[ str, ... ], str ], ... ] = (\n",
            'TITLES: tuple[ tuple[ str, tuple[ str, ... ], str ], ... ] = (\n    ( "documents_511/zoning", ( "variance request", ), "zoning_hearing_notice" ),\n', 1 )
        rules.write_text( text )
        assert Replay( book ).failures( rules ) == []


def test_a_patch_that_quotes_the_page_is_caught():
    assert copies_page_text( 'strong=( "the hearing officer will decide the variance request", )', PAGE )
    assert not copies_page_text( 'strong=( "variance request", "zoning board" )', PAGE )


def test_the_workshop_rejects_a_patch_outside_the_section_and_accepts_a_good_one():
    spec = importlib.util.spec_from_file_location( "adw_corr", HERE.parents[ 3 ] / "adws" / "adw_interface_scala_correction.py" )
    adw = importlib.util.module_from_spec( spec )
    sys.modules[ "adw_corr" ] = adw
    spec.loader.exec_module( adw )
    from agent_improvement.models import PromptPatch
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path( raw )
        live = tmp / "live" / "scala"
        shutil.copytree( SCALA, live, ignore=shutil.ignore_patterns( "__pycache__" ))
        for entry in SCALA.parent.iterdir():                       # the rest of lancedb_memory, as the suite needs it
            if entry.name not in ( "scala", "__pycache__", ".venv" ):
                ( live.parent / entry.name ).symlink_to( entry )
        ( tmp / "adws" ).symlink_to( HERE.parents[ 3 ] / "adws" )     # the suite also runs one ADW
        adw.LIVE_SCALA, adw.DATA = live, tmp / "data"
        book = fresh_book( tmp )

        def run_with( *patches: PromptPatch ):
            class Fake:
                def propose( self, *a ): return list( patches )
            w = adw.Workshop( FilingCabinet( tmp / "cab" ), book, Fake())
            state = adw.CorrectionRun( request=None, cycle_id="cyc" )
            state.correction = book.all()[ 0 ]
            state.dir.mkdir( parents=True, exist_ok=True )
            w.propose( state )
            if state.outcome == "": w.check( state )
            return state

        def P( find, replace ): return PromptPatch( find=find, replace=replace, summary="zoning", expected_benefit="" )
        R, T = 'RULES: tuple[ CategoryRule, ... ] = (\n', 'TITLES: tuple[ tuple[ str, tuple[ str, ... ], str ], ... ] = (\n'
        rule = '    CategoryRule( folder="documents_511/zoning", strong=( "variance request", "zoning board" ), weak=( "hearing", ) ),\n'
        title = '    ( "documents_511/zoning", ( "variance request", ), "zoning_hearing_notice" ),\n'

        bad = run_with( P( "def _normalise", "def _normalise2" ))
        assert bad.outcome == "rejected" and "outside" in bad.summary, ( bad.outcome, bad.summary )
        half = run_with( P( T, T + title ))
        assert half.outcome == "rejected" and "files wrongly" in half.summary, ( half.outcome, half.summary )
        quoting = run_with( P( R, R + '    CategoryRule( folder="documents_511/zoning", strong=( "the hearing officer will decide the variance request", ), weak=() ),\n' ), P( T, T + title ))
        assert quoting.outcome == "rejected" and "quotes" in quoting.summary, ( quoting.outcome, quoting.summary )
        good = run_with( P( R, R + rule ), P( T, T + title ))
        assert good.outcome == "awaiting_approval", ( good.outcome, good.summary )
        assert [ g[ "name" ] for g in good.gates ] == [ "patch_policy", "privacy", "replay", "suite" ] and "zoning" in good.diff

        # EG says yes: the approved rules go live, the suite and every correction pass, and the old file is kept
        from types import SimpleNamespace
        applying = adw.CorrectionRun( request=SimpleNamespace( cycle="cyc" ))
        w = adw.Workshop( FilingCabinet( tmp / "cab" ), book, None )
        assert w.apply( applying ) == "written" and "zoning" in ( live / "rules.py" ).read_text()
        assert w.verify( applying ) == "live" and applying.outcome == "applied", ( applying.outcome, applying.summary )
        assert "zoning" not in ( adw.DATA / "cycles" / "cyc" / "rules_before_apply.py" ).read_text()
        # a second apply of the same proposal is refused: the live rules are no longer the ones it was made from
        again = adw.CorrectionRun( request=SimpleNamespace( cycle="cyc" ))
        assert w.apply( again ) == "stale" and again.outcome == "rejected"
        # and a bad candidate is put back
        ( adw.DATA / "cycles" / "cyc" / "rules_before_apply.py" ).write_text( ( adw.DATA / "cycles" / "cyc" / "base_rules.py" ).read_text())
        ( adw.DATA / "cycles" / "cyc" / "base_rules.py" ).write_text( ( live / "rules.py" ).read_text())
        ( adw.DATA / "cycles" / "cyc" / "candidate_rules.py" ).write_text( ( live / "rules.py" ).read_text().replace( "documents_511/zoning", "documents_511/other", 1 ))
        bad = adw.CorrectionRun( request=SimpleNamespace( cycle="cyc" ))
        assert w.apply( bad ) == "written" and w.verify( bad ) == "rolled back" and bad.outcome == "rolled_back"
        assert "zoning" in ( live / "rules.py" ).read_text()


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted( globals().items()):
        if name.startswith( "test_" ):
            try:
                fn(); print( "ok  ", name )
            except Exception as exc:
                failed += 1; print( "FAIL", name, repr( exc ))
    sys.exit( 1 if failed else 0 )
