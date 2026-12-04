"""The coding agents' copy follows the live checkout, and keeps whatever an agent changed."""
import json
import subprocess

import pytest

from agent_bridge_worker.adapters.workspace_refresh import GitWorkspaceRefresher


@pytest.fixture
def place( tmp_path ):
    live, dev = tmp_path / "live", tmp_path / "dev"
    live.mkdir(), dev.mkdir()

    def commit( **files ):
        for name, text in files.items():
            path = live / name.replace( "__", "/" )
            path.parent.mkdir( parents=True, exist_ok=True )
            path.unlink() if text is None else path.write_text( text )
        for args in ([ "init", "-q" ], [ "add", "-A" ],
                     [ "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x" ]):
            subprocess.run([ "git", "-C", str( live ), *args ], check=True )
        return GitWorkspaceRefresher( live, tmp_path / "baseline.json" ).refresh( dev )

    return commit, dev, tmp_path / "baseline.json"


def test_untouched_files_follow_the_live_checkout( place ):
    commit, dev, _ = place
    commit( a="1", gone="1" )
    commit( a="2", gone=None, new__b="3" )
    assert ( dev / "a" ).read_text() == "2" and ( dev / "new/b" ).read_text() == "3" and not ( dev / "gone" ).exists()


def test_an_agents_work_is_kept_and_a_clash_is_reported( place ):
    commit, dev, baseline = place
    commit( a="1", b="1" )
    old = json.loads( baseline.read_text())
    ( dev / "a" ).write_text( "agent" ), ( dev / "b" ).write_text( "agent" ), ( dev / "mine" ).write_text( "agent" )
    report = commit( a="2" )
    assert [( dev / n ).read_text() for n in ( "a", "b", "mine" )] == [ "agent" ] * 3
    assert report.conflicts == [ "a" ]
    assert json.loads( baseline.read_text())[ "a" ] == old[ "a" ]        # deploy.py still sees production moved on


def test_records_and_private_names_are_left_out( place ):
    commit, dev, _ = place
    commit( **{ "adws__adw_data__x": "1", "worker_token": "1", "ok": "1" })
    assert sorted( p.name for p in dev.iterdir()) == [ "ok" ]


def test_a_symlink_an_agent_left_never_steers_a_write( place, tmp_path ):
    commit, dev, _ = place
    commit( pkg__a="1" )
    outside = tmp_path / "outside"
    outside.mkdir()
    ( outside / "a" ).write_text( "1" )
    ( dev / "pkg/a" ).unlink(), ( dev / "pkg" ).rmdir(), ( dev / "pkg" ).symlink_to( outside )
    report = commit( pkg__a="2" )
    assert ( outside / "a" ).read_text() == "1" and report.conflicts == [ "pkg/a" ]
