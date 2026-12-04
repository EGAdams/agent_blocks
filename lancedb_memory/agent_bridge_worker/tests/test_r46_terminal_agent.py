"""R46TerminalAgent policy, offline. Nothing is run.

    cd lancedb_memory
    .venv/bin/python -m pytest -q agent_bridge_worker/tests/test_r46_terminal_agent.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from agent_bridge_worker.models import ClaimedTask, OutcomeKind
from agent_bridge_worker.r46_terminal_agent import DESCRIPTION, R46TerminalAgent
from agent_bridge_worker.tests.test_bridge_worker import LEASE, TASK_ID


class FakeAdw:
    def __init__( self, answer=None ):
        self.calls = []
        self.answer = answer or { "ok": True, "state": "exited", "stdout": "x", "stderr": "", "exit_status": 0 }

    def run( self, action, job, command, task_id, request ):
        self.calls.append(( action, job, command, request ))
        return self.answer


class FakePublisher:
    def __init__( self ):
        self.published = []

    def publish( self, task, details ):
        self.published.append( details )
        return { "files": [{ **details[ "files" ][ 0 ], "file_id": "f_1" }], "inspectable": True }


def task( prompt: dict, operation="implement", sender="chatgpt-bridge" ) -> ClaimedTask:
    return ClaimedTask( task_id=TASK_ID, lease_token=LEASE, lease_expires_at=0, lease_seconds=120, attempt=1,
                        agent="r46-terminal", workspace="r46-terminal", operation=operation,
                        approval_mode="workspace_write", sender=sender, prompt=json.dumps( prompt ))


def run( prompt: dict, adw=None, publisher=None, **kw ):
    adw = adw or FakeAdw()
    return R46TerminalAgent( adw, publisher ).run( task( prompt, **kw ), Path( "." ), lambda: "continue" ), adw


def test_long_argument_command_passes():
    line = "find /mnt/c/Users/rbarn/file_cabinet -type d -name solicitation -maxdepth 6"
    outcome, adw = run({ "machine": "R46", "terminal": "send", "command": line })
    assert outcome.kind == OutcomeKind.SUCCEEDED and adw.calls[ 0 ][ 2 ] == line and adw.calls[ 0 ][ 1 ] == TASK_ID


def test_command_over_512_is_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "send", "command": "ls " + "a" * 600 })
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_other_senders_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "send", "command": "pwd" }, sender="toyota-bridge" )
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_other_machine_refused():
    outcome, adw = run({ "machine": "BATI", "terminal": "send", "command": "pwd" })
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_read_pages_under_inspect():
    job = "t_" + "a" * 24
    outcome, adw = run({ "machine": "R46", "terminal": "read", "job": job, "page": 3, "page_size": 500,
                         "stream": "stdout" }, operation="inspect" )
    assert outcome.kind == OutcomeKind.SUCCEEDED
    assert adw.calls[ 0 ][ :2 ] == ( "read", job ) and adw.calls[ 0 ][ 3 ] == { "page": 3, "page_size": 500, "stream": "stdout" }


def test_changing_actions_need_implement():
    for prompt in ({ "terminal": "send", "command": "pwd" }, { "terminal": "view", "view": "page_up" },
                   { "terminal": "desktop", "desktop": "close", "target": "Notepad" }, { "terminal": "interrupt" }):
        outcome, adw = run({ "machine": "R46", **prompt }, operation="inspect" )
        assert outcome.kind == OutcomeKind.REFUSED and not adw.calls, prompt


def test_read_only_view_and_desktop_under_inspect():
    for prompt in ({ "terminal": "view", "view": "capture" }, { "terminal": "desktop", "desktop": "windows" }):
        outcome, adw = run({ "machine": "R46", **prompt }, operation="inspect" )
        assert outcome.kind == OutcomeKind.SUCCEEDED, prompt


def test_unexpected_field_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "view", "view": "top", "command": "rm -rf /" })
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_missing_field_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "desktop" })
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_bad_job_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "status", "job": "../etc" }, operation="inspect" )
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_nested_option_refused():
    outcome, adw = run({ "machine": "R46", "terminal": "view", "view": "search", "text": [ "x" ]})
    assert outcome.kind == OutcomeKind.REFUSED and not adw.calls


def test_screenshot_is_published():
    shot = { "ok": True, "desktop": "screenshot", "files": [{ "name": "r46-screen.jpg", "path": "/x.jpg" }]}
    publisher = FakePublisher()
    outcome, adw = run({ "machine": "R46", "terminal": "desktop", "desktop": "screenshot" }, adw=FakeAdw( shot ),
                       publisher=publisher, operation="inspect" )
    assert outcome.kind == OutcomeKind.SUCCEEDED and publisher.published
    assert outcome.details[ "files" ][ 0 ][ "file_id" ] == "f_1"


def test_screenshot_without_publisher_says_so():
    shot = { "ok": True, "files": [{ "name": "r46-screen.jpg" }]}
    outcome, adw = run({ "machine": "R46", "terminal": "desktop", "desktop": "screenshot" }, adw=FakeAdw( shot ))
    assert outcome.details[ "inspectable" ] is False


def test_adw_failure_is_failed():
    outcome, adw = run({ "machine": "R46", "terminal": "send", "command": "cat /etc/shadow" },
                       adw=FakeAdw({ "ok": False, "error": "outside the authorized roots" }))
    assert outcome.kind == OutcomeKind.FAILED and "authorized" in outcome.summary


def test_description_names_every_capability():
    for word in ( "pwd", "cd", "ls", "tree", "find", "du", "df", "-L", "grep", "rg", "cat", "head", "tail", "less",
                  "stat", "file", "wc", "mkdir", "cp", "mv", "sha256sum", "unzip", "page_up", "exit_scrollback",
                  "search", "screenshot", "maximize", "explorer", "open_url", "page_size", "interrupt" ):
        assert word in DESCRIPTION, word
