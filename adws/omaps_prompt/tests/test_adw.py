"""The ADW end to end with a fake drafter: real SSSF phases, a scratch database, no model."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ADWS = Path( __file__ ).resolve().parents[ 2 ]
sys.path.insert( 0, str( ADWS ))

from omaps_prompt.tests.test_parts import drafted   # noqa: E402


class FixedDrafter:
    def __init__( self, answer ):
        self.answer, self.seen = answer, []

    def draft( self, text: str, requested_mode: str ):
        self.seen.append(( text, requested_mode ))
        if isinstance( self.answer, Exception ):
            raise self.answer
        return self.answer


@pytest.fixture
def scratch_config( tmp_path: Path, monkeypatch ) -> str:
    """The factory config with its data and database moved into tmp_path, so a test run leaves no trace."""
    text = ( ADWS / "adw_sssf_config" / "sssf.config.yaml" ).read_text()
    text = text.replace( "data_dir: adws/adw_data ", f"data_dir: { tmp_path / 'data' } " )
    text = text.replace( "db: adws/adw_data/sssf.db", f"db: { tmp_path / 'sssf.db' }" )
    config = tmp_path / "sssf.config.yaml"
    config.write_text( text )
    monkeypatch.chdir( ADWS.parent )
    return str( config )


def run_adw( scratch_config: str, tmp_path: Path, drafter, *args: str ) -> tuple[ int, dict ]:
    import adw_interface_omaps_prompt as adw
    out = tmp_path / "result.json"
    code = adw.build_application( drafter_for=lambda _request: drafter ).run(
        [ "why", "--config", scratch_config, "--result-out", str( out ), *args ])
    return code, json.loads( out.read_text())


def test_a_usable_draft_is_published_with_its_prompt( scratch_config: str, tmp_path: Path ) -> None:
    drafter = FixedDrafter( drafted())
    code, result = run_adw( scratch_config, tmp_path, drafter, "--text", "add a thing" )
    assert code == 0 and result[ "outcome" ] == "drafted"
    assert result[ "drafted_prompt" ].startswith( "# On-Machine Agent Task:" ) and result[ "mode" ] == "DESIGN ONLY"
    assert drafter.seen == [( "add a thing", "" )]


def test_a_secret_is_refused_before_the_model_is_called( scratch_config: str, tmp_path: Path ) -> None:
    drafter = FixedDrafter( drafted())
    code, result = run_adw( scratch_config, tmp_path, drafter, "--text", "password = hunter2hunter2" )
    assert code == 1 and result[ "outcome" ] == "failed" and drafter.seen == []
    assert "hunter2" not in json.dumps( result )


def test_a_draft_that_fails_the_check_is_not_published_as_a_prompt( scratch_config: str, tmp_path: Path ) -> None:
    bad = drafted( prompt="# On-Machine Agent Task: x\n\njust some text" )
    code, result = run_adw( scratch_config, tmp_path, FixedDrafter( bad ), "--text", "add a thing" )
    assert code == 1 and result[ "outcome" ] == "failed" and "drafted_prompt" not in result


def test_a_model_failure_ends_failed_with_the_reason( scratch_config: str, tmp_path: Path ) -> None:
    code, result = run_adw( scratch_config, tmp_path, FixedDrafter( RuntimeError( "claude -p exited 1: limit" )), "--text", "add" )
    assert code == 1 and result[ "problems" ] == [ "claude -p exited 1: limit" ]


def test_the_requested_mode_reaches_the_drafter_and_a_different_draft_is_refused( scratch_config: str, tmp_path: Path ) -> None:
    drafter = FixedDrafter( drafted( "DESIGN ONLY" ))
    code, result = run_adw( scratch_config, tmp_path, drafter, "--text", "build it", "--mode", "IMPLEMENT" )
    assert drafter.seen == [( "build it", "IMPLEMENT" )] and code == 1


def test_the_phases_are_the_four_the_table_names() -> None:
    from n8n_bridge.table import load_table
    assert load_table()[ "omaps_prompt" ].phases == [ "screen", "draft", "check", "publish" ]
