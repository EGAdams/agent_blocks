"""The Codex agents on Dad's computer: a standalone Codex under the home directory, shown to the jail alone."""
import sys
import tempfile
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from agent_comms.factory import build_post_office      # noqa: E402


def test_the_jail_shows_the_release_folder_and_never_the_codex_home_around_it():
    base    = Path( tempfile.mkdtemp())
    release = base / ".codex" / "packages" / "standalone" / "releases" / "1.0" / "bin"
    release.mkdir( parents=True )
    ( release / "codex" ).write_text( "x" )
    ( base / "codex" ).symlink_to( release / "codex" )
    kit  = build_post_office( root=base / "po", forward_failures_to_mechanic=False )
    card = kit.registry.card( "dad-codex" )
    card = card.model_copy( update={ "settings": { **card.settings, "binary": str( base / "codex" )}})
    executor = kit.executors._builders[ card.runtime ]( card )
    assert executor._binary == str( release / "codex" )
    assert executor._jail._files == [( release.parent, release.parent )]


def test_the_cards_only_write_in_the_sandbox():
    kit    = build_post_office( root=Path( tempfile.mkdtemp()), forward_failures_to_mechanic=False )
    reader = kit.registry.card( "dad-codex" )
    writer = kit.registry.card( "dad-codex-writer" )
    assert not any( c.writes for c in reader.capabilities )
    assert [ c.task_type for c in writer.capabilities ] == [ "implement" ]
    assert writer.settings[ "workdir" ] == writer.settings[ "write_workdir" ] == "/home/adamsl/bridge_workspaces/dad_sandbox"
    assert reader.settings[ "jail" ] == writer.settings[ "jail" ] == "bwrap"
