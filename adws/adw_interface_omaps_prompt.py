#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich"]
# ///
"""ADW Interface OMAPS Prompt -- rough text in, one copy-ready on-machine-agent prompt out.

A person's loose request becomes ONE prompt in the OMAPS v1.0 template
(`~/.claude/skills/omaps/`), for an on-machine agent to carry out. The ADW writes
the prompt; it never does what the prompt describes.

    screen -> draft -> check -> publish

`screen` (code) refuses text that holds a secret's value before any model sees it.
`draft` (agent) is the only model call: a tool-less `claude -p` turn that picks one
mode and fills the template. `check` (code) decides whether the draft is usable --
every heading, one mode, no template blanks -- so the model never grades itself.
`publish` always runs and writes the result file.

    cd /home/adamsl/agent_blocks && ~/agent_blocks/lancedb_memory/.venv/bin/python \\
        adws/adw_interface_omaps_prompt.py "why" --text "make X do Y" \\
        [--mode "DESIGN ONLY"|"IMPLEMENT"] [--model sonnet] [--result-out FILE] [--adw-id ID]

Exit 0 when a usable prompt was written; 1 otherwise. Reached from n8n through the bridge's
`omaps_prompt` row, the one ADW whose result carries its text back: the prompt is the product.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

_HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( _HERE ))

from sssf_roles import ( ConsoleLifecycleLog, IApplication, IArgumentParser, IConfigLoader,
                         ILifecycleLog, IPhase, IPhaseExecutor, IPhaseHandle, ISessionFactory,
                         LifecycleLogged, ManualContextPhaseExecutor, PrintLifecycleLog,
                         SessionRunFactory, SssfConfigLoader )

from adw_modules.data_types import PhaseParams
from adw_modules.debug_events import SssfDebugEvents
from adw_modules.monitored_phase import MonitoredSssfPhase
from omaps_prompt.checker import OmapsPromptChecker
from omaps_prompt.drafter import ClaudeCliDrafter, SubprocessRunner
from omaps_prompt.interfaces import IPromptChecker, IPromptDrafter, ISecretScreen
from omaps_prompt.models import MAX_TEXT, DraftedPrompt
from omaps_prompt.screen import RegexSecretScreen

REQUIRED_AGENTS: list[ str ] = []   # the model call is `claude -p` directly, not an SSSF agent
SYSTEM_PROMPT = _HERE / "adw_data" / "prompt_engineering" / "omaps_writer" / "system.md"


# -- Values (not behavior) ---------------------------------------------------

@dataclass( frozen=True )
class WriterRequest:
    text:       str
    mode:       str
    model:      str
    result_out: str
    config:     str
    adw_id:     str | None


class WriterState:
    """What the phases hand each other. Owned by one run; phases read and add, never reorder."""

    def __init__( self, request: WriterRequest ):
        self.request = request
        self.drafted: DraftedPrompt | None = None
        self.problems: list[ str ] = []

    @property
    def settled( self ) -> bool:
        return bool( self.problems )

    def result( self ) -> dict:
        if self.problems or self.drafted is None:
            return { "outcome": "failed", "problems": self.problems or [ "no prompt was written" ]}
        return { "outcome": "drafted", "problems": [], "mode": self.drafted.mode,
                 "task_name": self.drafted.task_name, "drafted_prompt": self.drafted.prompt,
                 "open_questions": self.drafted.open_questions }


class PromptPhaseFailed( RuntimeError ):
    """A phase could not finish. The state already holds why; this only turns the phase red."""


# -- Phases -------------------------------------------------------------------

class ScreenPhase( LifecycleLogged, IPhase ):
    def __init__( self, state: WriterState, screen: ISecretScreen, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._state, self._screen = state, screen

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="screen", kind="code", owner="omaps_prompt",
                            description="Refuse empty, oversized or secret-bearing text before any model sees it." )

    def act( self, handle: IPhaseHandle ) -> str:
        text = self._state.request.text.strip()
        reason = ( "there is no text to turn into a prompt" if not text
                   else f"the text is { len( text )} characters; the limit is { MAX_TEXT }" if len( text ) > MAX_TEXT
                   else self._screen.find( text ))
        handle.log( characters=len( text ), clean=reason is None )
        if reason:
            self._state.problems.append( reason )
            raise PromptPhaseFailed( reason )
        return "clean"


class DraftPhase( LifecycleLogged, IPhase ):
    def __init__( self, state: WriterState, drafter: IPromptDrafter, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._state, self._drafter = state, drafter

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="draft", kind="code", owner="omaps_writer",
                            description="One tool-less model turn: choose one mode and fill the OMAPS template." )

    def act( self, handle: IPhaseHandle ) -> str:
        if self._state.settled:
            return "skipped"
        try:
            self._state.drafted = self._drafter.draft( self._state.request.text.strip(), self._state.request.mode )
        except RuntimeError as error:
            self._state.problems.append( str( error ))
            raise PromptPhaseFailed( str( error )) from None
        handle.log( mode=self._state.drafted.mode, open_questions=len( self._state.drafted.open_questions ))
        return "drafted"


class CheckPhase( LifecycleLogged, IPhase ):
    def __init__( self, state: WriterState, checker: IPromptChecker, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._state, self._checker = state, checker

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="check", kind="code", owner="omaps_prompt",
                            description="Code verifies every heading, one mode and no unfilled blanks." )

    def act( self, handle: IPhaseHandle ) -> str:
        if self._state.settled or self._state.drafted is None:
            return "skipped"
        found = self._checker.problems( self._state.drafted, self._state.request.mode )
        handle.log( problems=len( found ))
        if found:
            self._state.problems += found
            raise PromptPhaseFailed( "; ".join( found ))
        return "usable"


class PublishPhase( LifecycleLogged, IPhase ):
    """Always runs, so a refused or failed run still leaves a result file saying why."""

    def __init__( self, state: WriterState, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._state = state

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="publish", kind="code", owner="omaps_prompt",
                            description="Write the result file: the prompt, or the reasons there is none." )

    def act( self, handle: IPhaseHandle ) -> str:
        result = self._state.result()
        out = self._state.request.result_out
        body = json.dumps( result, ensure_ascii=False )
        Path( out ).write_text( body + "\n", encoding="utf-8" ) if out else print( body )
        handle.log( outcome=result[ "outcome" ])
        return result[ "outcome" ]


# -- Argument parsing --------------------------------------------------------

class ArgparseWriterArgumentParser( LifecycleLogged, IArgumentParser ):
    """The only class allowed to know this CLI is built on argparse."""

    def __init__( self, description: str, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._description = description

    def parse( self, argv: list[ str ]) -> WriterRequest:
        parser = argparse.ArgumentParser( description=self._description,
                                          formatter_class=argparse.RawDescriptionHelpFormatter )
        parser.add_argument( "prompt", nargs="?", default="write an OMAPS prompt" )
        parser.add_argument( "--text", required=True, help="the rough request" )
        parser.add_argument( "--mode", default="", choices=( "", "DESIGN ONLY", "IMPLEMENT" ) )
        parser.add_argument( "--model", default="sonnet" )
        parser.add_argument( "--result-out", default="" )
        parser.add_argument( "--config", default="adws/adw_sssf_config/sssf.config.yaml" )
        parser.add_argument( "--adw-id", default=None )
        parsed = parser.parse_args( argv )
        return WriterRequest( text=parsed.text, mode=parsed.mode, model=parsed.model,
                              result_out=parsed.result_out, config=parsed.config, adw_id=parsed.adw_id )


# -- Composition root's one orchestrator -------------------------------------

class WriterApplication( LifecycleLogged, IApplication ):
    def __init__( self,
                  argument_parser: IArgumentParser,
                  config_loader:   IConfigLoader,
                  session_factory: ISessionFactory,
                  phase_executor:  IPhaseExecutor,
                  screen:          ISecretScreen,
                  checker:         IPromptChecker,
                  drafter_for,
                  logger:          ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._argument_parser = argument_parser
        self._config_loader   = config_loader
        self._session_factory = session_factory
        self._phase_executor  = phase_executor
        self._screen          = screen
        self._checker         = checker
        self._drafter_for     = drafter_for

    def run( self, argv: list[ str ]) -> int:
        request = self._argument_parser.parse( argv )
        cfg = self._config_loader.load( request.config )
        self._config_loader.validate( cfg, REQUIRED_AGENTS )
        run = self._session_factory.create( cfg, request.adw_id )
        session_log: ILifecycleLog = ConsoleLifecycleLog( run )

        state = WriterState( request )
        phases = [ ScreenPhase( state, self._screen, session_log ),
                   DraftPhase( state, self._drafter_for( request ), session_log ),
                   CheckPhase( state, self._checker, session_log ),
                   PublishPhase( state, session_log ) ]
        events = SssfDebugEvents( run )
        monitored = [ MonitoredSssfPhase( phase, run.adw_id, phase.params.name, events ) for phase in phases ]
        try:
            for phase in monitored:
                try:
                    self._phase_executor.execute( run, phase )
                except PromptPhaseFailed:
                    continue                      # later phases step aside; publish still reports
        finally:
            for phase in monitored:
                phase.close()

        return run.finish( accepted=not state.settled and state.drafted is not None,
                           reason=( state.drafted.task_name if state.drafted and not state.settled
                                    else "; ".join( state.problems )[ :300 ] or "no prompt was written" ))


def _claude_drafter( request: WriterRequest ) -> IPromptDrafter:
    return ClaudeCliDrafter( SubprocessRunner( _HERE.parent ), SYSTEM_PROMPT.read_text( encoding="utf-8" ), request.model )


def build_application( drafter_for=_claude_drafter ) -> IApplication:
    """Wire the concrete adapters into the application. The one spot that may."""
    bootstrap_log: ILifecycleLog = PrintLifecycleLog()
    return WriterApplication(
        argument_parser = ArgparseWriterArgumentParser( __doc__, bootstrap_log ),
        config_loader   = SssfConfigLoader(             bootstrap_log          ),
        session_factory = SessionRunFactory(            bootstrap_log          ),
        phase_executor  = ManualContextPhaseExecutor(   bootstrap_log          ),
        screen          = RegexSecretScreen(),
        checker         = OmapsPromptChecker(),
        drafter_for     = drafter_for,
        logger          = bootstrap_log,
    )


if __name__ == "__main__":
    sys.exit( build_application().run( sys.argv[ 1: ]))
