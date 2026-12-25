"""ClaudeCliDrafter: the one model call, a read-nothing `claude -p` turn on the local subscription."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from pydantic import ValidationError

from .interfaces import ICommandRunner
from .models import DraftedPrompt

DROPPED_ENV = ( "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL" )   # keep this on the Claude Code subscription


class SubprocessRunner:
    """Implements ICommandRunner."""

    def __init__( self, cwd: Path ):
        self._cwd = cwd

    def run( self, argv: list[ str ], stdin: str ) -> tuple[ int, str, str ]:
        env = { k: v for k, v in os.environ.items() if k not in DROPPED_ENV }
        done = subprocess.run( argv, input=stdin, cwd=self._cwd, env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=600 )
        return done.returncode, done.stdout, done.stderr


class ClaudeCliDrafter:
    """Implements IPromptDrafter. No tools: the writer must not claim to have looked at anything."""

    def __init__( self, runner: ICommandRunner, system_prompt: str, model: str ):
        self._runner = runner
        self._system = system_prompt
        self._model = model

    def draft( self, text: str, requested_mode: str ) -> DraftedPrompt:
        argv = [ "claude", "-p", "--output-format", "json", "--model", self._model,
                 "--no-session-persistence", "--system-prompt", self._system, "--tools", "" ]
        code, out, err = self._runner.run( argv, self._user_message( text, requested_mode ))
        if code != 0:
            raise RuntimeError( f"claude -p exited { code }: { err.strip()[ :300 ]}" )
        try:
            envelope = json.loads( out )
        except ValueError:
            raise RuntimeError( "claude -p did not return JSON" ) from None
        if envelope.get( "is_error" ):
            raise RuntimeError( f"claude -p reported an error: { str( envelope.get( 'result', '' ))[ :300 ]}" )
        return parse_reply( str( envelope.get( "result", "" )))

    @staticmethod
    def _user_message( text: str, requested_mode: str ) -> str:
        return ( f"requested_mode: { requested_mode or '(none; choose)' }\n\n"
                 f"<rough_request>\n{ text }\n</rough_request>\n" )


def parse_reply( reply: str ) -> DraftedPrompt:
    """The outermost {...} of the model's reply, tolerating a ```json fence around it."""
    start, end = reply.find( "{" ), reply.rfind( "}" )
    if start < 0 or end <= start:
        raise RuntimeError( "the writer's reply held no JSON object" )
    try:
        return DraftedPrompt.model_validate( json.loads( reply[ start:end + 1 ]))
    except ( ValueError, ValidationError ) as error:
        raise RuntimeError( f"the writer's reply was not a usable prompt: { str( error )[ :200 ]}" ) from None
