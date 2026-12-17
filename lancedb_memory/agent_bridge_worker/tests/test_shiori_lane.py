import asyncio
import json
from pathlib import Path

from agent_comms.adapters.launchers import RecordingLauncher
from agent_comms.executors.shiori_ops import ShioriLogin
from agent_comms.factory import REGISTRY, build_post_office
from agent_comms.models import TaskRequest
from agent_bridge_worker.policy import ScopedPolicy, scoped_operations
from agent_bridge_worker.senders import DAD_EMAIL_SENDER
from agent_bridge_worker.tests.test_sheila_lane import task


def test_dad_only_inspect( tmp_path: Path ):
    kit = build_post_office( root=tmp_path, launcher=RecordingLauncher() )
    caps = scoped_operations( kit.registry, DAD_EMAIL_SENDER )
    assert caps[ "shiori" ] == { "inspect": False }
    assert "shiori" not in scoped_operations( kit.registry, "chatgpt-bridge" )
    policy = ScopedPolicy( caps, frozenset(), private_senders={ "shiori": DAD_EMAIL_SENDER })
    read = task( "shiori", "inspect", "shiori", "read_only" )
    assert policy.refusal( read )
    read = read.model_copy( update={ "sender": DAD_EMAIL_SENDER })
    assert not policy.refusal( read )
    assert policy.refusal( read.model_copy( update={ "workspace": "dad-email" }))
    assert policy.refusal( read.model_copy( update={ "operation": "implement", "approval_mode": "workspace_write" }))


def test_missing_login_stays_local( tmp_path: Path ):
    data = json.loads( REGISTRY.read_text() )
    settings = next( a["settings"] for a in data["agents"] if a["name"] == "shiori" )
    settings.update( pi_home=str(tmp_path / "agent"), pi_source_home=str(tmp_path / "login"), binary="/bin/false" )
    registry = tmp_path / "agents.json"
    registry.write_text( json.dumps( data ))
    kit = build_post_office( root=tmp_path / "office", registry_path=registry, launcher=RecordingLauncher(),
                             forward_failures_to_mechanic=False )
    request = TaskRequest( sender=DAD_EMAIL_SENDER, recipient="shiori", task_type="inspect", text="remembered: mercy" )
    receipt = kit.dispatcher.send( request )
    asyncio.run( kit.worker_for( "shiori" ).drain() )
    assert "Pi lookup unavailable" in kit.board.task( receipt.task_id ).error
    assert not (tmp_path / "login").exists()


def test_refuse_refresh_material( tmp_path: Path ):
    path = tmp_path / "fixture"
    path.write_text( json.dumps({ "test": { "access": "synthetic", "expires": 9999999999999, "refresh": "fake" }}))
    path.chmod( 0o600 )
    assert ShioriLogin( path, "test" ).seconds_left() == 0
