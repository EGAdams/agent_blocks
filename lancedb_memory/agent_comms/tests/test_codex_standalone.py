"""The Codex agent on Dad's computer: one agent, no sandbox and no jail, its own sign-in folder."""
import sys
import tempfile
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from agent_comms.factory import build_post_office      # noqa: E402


def kit():
    return build_post_office( root=Path( tempfile.mkdtemp()), forward_failures_to_mechanic=False )


def test_there_is_one_codex_agent_for_that_computer():
    registry = kit().registry
    assert [ n for n in registry.names() if n.startswith( "dad-codex" )] == [ "dad-codex" ]
    assert [ c.task_type for c in registry.card( "dad-codex" ).capabilities ] == [ "implement" ]


def test_it_runs_unconfined_with_the_bridge_sign_in():
    built    = kit()
    card     = built.registry.card( "dad-codex" )
    executor = built.executors._builders[ card.runtime ]( card )
    argv     = executor.argv( Path( "/w" ), Path( "/o" ))
    assert argv[ argv.index( "--sandbox" ) + 1 ] == "danger-full-access" and executor._jail is None
    assert executor._env == { "CODEX_HOME": "/home/adamsl/.codex-bridge" }


def test_the_other_codex_agents_stay_confined():
    built = kit()
    for name in ( "codex", "codex-writer" ):
        card     = built.registry.card( name )
        executor = built.executors._builders[ card.runtime ]( card )
        assert executor._jail is not None and executor._sandbox != "danger-full-access"
