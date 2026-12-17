"""Dad's computer over the Bridge: a read-only status, nothing else."""
import json
from pathlib import Path

from agent_bridge_worker.adapters.computer_status_process import MailboxStatusCommands
from agent_bridge_worker.cashy_agent import Machine
from agent_bridge_worker.computer_status_agent import ComputerStatusAgent
from agent_bridge_worker.models import ClaimedTask, OutcomeKind

MACHINES = Path( __file__ ).resolve().parents[ 1 ] / "machines.json"
DAD      = Machine.load( MACHINES, "dadscomputer" )


class Clock:
    def monotonic( self ) -> float:
        return 0.0

    def sleep( self, seconds: float ) -> None:
        pass


class Done:
    def __init__( self, answer: dict ) -> None:
        self.answer = answer

    def poll( self ) -> dict:
        return self.answer

    def stop( self ) -> None:
        pass


class Commands:
    def __init__( self ) -> None:
        self.asked = []

    def start( self, machine: str ) -> Done:
        self.asked.append( machine )
        return Done({ "ok": True, "line": "DAD: 6/6 checks passing", "data": { "failing": []}, "adw_id": "abcd1234" })


def task( prompt: str, operation: str = "inspect" ) -> ClaimedTask:
    return ClaimedTask( task_id="t_" + "0" * 24, lease_token="l_" + "0" * 40, lease_expires_at=1, lease_seconds=60,
                        attempt=1, agent="dad-computer", workspace="dad-computer", operation=operation,
                        approval_mode="read_only", prompt=prompt )


def run( prompt: str, operation: str = "inspect" ):
    commands = Commands()
    out = ComputerStatusAgent( commands, Clock(), DAD ).run( task( prompt, operation ), Path( "." ), lambda: "continue" )
    return out, commands.asked


def test_dad_is_in_machines_json_and_no_other_lane_serves_the_agent():
    assert ( DAD.alias, DAD.agent, DAD.post_office_agents ) == ( "DAD", "dad-computer", ( "dad-codex", "dad-email", "cashy-dad", "shiori" ))
    assert "dad-computer" in Machine.lane_agents( MACHINES )


def test_status_runs_the_adw_for_this_machine_only():
    out, asked = run( json.dumps({ "computer": "status", "machine": "dadscomputer" }))
    assert out.kind is OutcomeKind.SUCCEEDED and asked == [ "DAD" ] and out.summary == "DAD: 6/6 checks passing"
    assert out.details[ "machine" ][ "hostname" ] == "dadscomputer" and out.details[ "adw_id" ] == "abcd1234"


def test_anything_else_is_refused_and_nothing_runs():
    for prompt, operation in (( "how are you", "inspect" ), ( '{"computer": "reboot", "machine": "DAD"}', "inspect" ),
                              ( '{"computer": "status"}', "inspect" ),
                              ( '{"computer": "status", "machine": "SQMC"}', "inspect" ),
                              ( '{"computer": "status", "machine": "DAD", "argv": "x"}', "inspect" ),
                              ( '{"computer": "status", "machine": "DAD"}', "implement" )):
        out, asked = run( prompt, operation )
        assert out.kind is OutcomeKind.REFUSED and asked == [], prompt


def test_the_adw_is_run_with_the_given_interpreter_and_only_the_machine_name():
    argv = MailboxStatusCommands( Path( "/r/adws/adw_machine_mailbox.py" ), Path( "/r" ), python="/py" ).argv( "DAD", "/o" )
    assert argv == [ "/py", "/r/adws/adw_machine_mailbox.py", "status", "--machine=DAD", "--json-out=/o" ]
