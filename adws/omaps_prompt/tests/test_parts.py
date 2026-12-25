"""The prompt writer's parts, offline: no model, no network."""
from __future__ import annotations

import json

import pytest

from omaps_prompt.checker import HEADINGS, OmapsPromptChecker
from omaps_prompt.drafter import ClaudeCliDrafter, parse_reply
from omaps_prompt.models import DraftedPrompt
from omaps_prompt.screen import RegexSecretScreen


def good_prompt( mode: str = "DESIGN ONLY" ) -> str:
    body = { "DESIGN ONLY": "DESIGN ONLY: Investigate and propose. Do not modify code.",
             "IMPLEMENT": "IMPLEMENT: Inspect, test, implement, verify." }[ mode ]
    sections = [ "# On-Machine Agent Task: Add a thing" ]
    for heading in HEADINGS:
        sections.append( heading + ( f": { mode }\n{ body }" if "Operating Mode" in heading else "\n- something" ))
    return "\n\n".join( sections )


def drafted( mode: str = "DESIGN ONLY", prompt: str | None = None ) -> DraftedPrompt:
    return DraftedPrompt( mode=mode, task_name="Add a thing", prompt=prompt or good_prompt( mode ))


# -- the secret screen -------------------------------------------------------

@pytest.mark.parametrize( "text", [
    "fix the password reset page", "the token-protected Notes interface", "rotate the API key weekly",
    "Make Toyota open the bank page" ])
def test_the_screen_lets_work_that_merely_mentions_secrets_through( text: str ) -> None:
    assert RegexSecretScreen().find( text ) is None


@pytest.mark.parametrize( "text", [
    "use sk-ant-abcdefghijklmnop1234", "-----BEGIN RSA PRIVATE KEY-----", "password = hunter2hunter2",
    "AKIAABCDEFGHIJKLMNOP", "my ssn is 123-45-6789" ])
def test_the_screen_refuses_a_secrets_value_and_never_repeats_it( text: str ) -> None:
    reason = RegexSecretScreen().find( text )
    assert reason and "never its value" in reason
    assert not any( piece in reason for piece in ( "hunter2", "123-45", "sk-ant", "AKIA" ))


# -- the checker -------------------------------------------------------------

def test_a_complete_one_mode_prompt_passes() -> None:
    assert OmapsPromptChecker().problems( drafted(), "" ) == []
    assert OmapsPromptChecker().problems( drafted( "IMPLEMENT" ), "IMPLEMENT" ) == []


def test_a_missing_heading_is_named() -> None:
    prompt = good_prompt().replace( "## 6. Acceptance Criteria", "## Criteria" )
    assert "missing heading '## 6. Acceptance Criteria'" in OmapsPromptChecker().problems( drafted( prompt=prompt ), "" )


def test_a_prompt_that_keeps_both_modes_is_refused() -> None:
    prompt = good_prompt().replace( "Do not modify code.", "Do not modify code. IMPLEMENT: also build it." )
    assert any( "one mode" in p for p in OmapsPromptChecker().problems( drafted( prompt=prompt ), "" ))


def test_a_mode_the_person_did_not_ask_for_is_refused() -> None:
    assert any( "asked for IMPLEMENT" in p for p in OmapsPromptChecker().problems( drafted(), "IMPLEMENT" ))


def test_an_unfilled_template_blank_is_refused() -> None:
    prompt = good_prompt().replace( "Add a thing", "<TASK NAME>" )
    assert "a template blank was left unfilled" in OmapsPromptChecker().problems( drafted( prompt=prompt ), "" )


def test_an_unknown_marker_is_allowed() -> None:
    prompt = good_prompt().replace( "- something", "- Project: [UNKNOWN: which repository]" )
    assert OmapsPromptChecker().problems( drafted( prompt=prompt ), "" ) == []


# -- the drafter -------------------------------------------------------------

class FakeRunner:
    def __init__( self, code: int, out: str, err: str = "" ):
        self.code, self.out, self.err, self.calls = code, out, err, []

    def run( self, argv: list[ str ], stdin: str ):
        self.calls.append(( argv, stdin ))
        return self.code, self.out, self.err


def envelope( reply: str, is_error: bool = False ) -> str:
    return json.dumps({ "result": reply, "is_error": is_error })


def test_the_drafter_gives_the_model_no_tools_and_the_text_on_stdin() -> None:
    reply = json.dumps({ "mode": "DESIGN ONLY", "task_name": "x", "prompt": "p", "open_questions": [ "q" ]})
    runner = FakeRunner( 0, envelope( "```json\n" + reply + "\n```" ))
    result = ClaudeCliDrafter( runner, "SYSTEM", "sonnet" ).draft( "make it blink", "" )
    argv, stdin = runner.calls[ 0 ]
    assert argv[ argv.index( "--tools" ) + 1 ] == "" and "--system-prompt" in argv
    assert "make it blink" in stdin and "make it blink" not in " ".join( argv )
    assert result.open_questions == [ "q" ]


@pytest.mark.parametrize( "runner, fragment", [
    ( FakeRunner( 2, "", "boom" ), "exited 2" ),
    ( FakeRunner( 0, "not json" ), "did not return JSON" ),
    ( FakeRunner( 0, envelope( "limit", True )), "reported an error" ),
    ( FakeRunner( 0, envelope( "no braces here" )), "no JSON object" ),
    ( FakeRunner( 0, envelope( '{"mode": "BOTH", "task_name": "x", "prompt": "p"}' )), "not a usable prompt" )])
def test_a_bad_model_turn_is_a_runtime_error_with_a_reason( runner, fragment: str ) -> None:
    with pytest.raises( RuntimeError, match=fragment ):
        ClaudeCliDrafter( runner, "S", "sonnet" ).draft( "x", "" )


def test_parse_reply_takes_the_outermost_object() -> None:
    assert parse_reply( 'here: {"mode": "IMPLEMENT", "task_name": "t", "prompt": "p"} done' ).mode == "IMPLEMENT"
