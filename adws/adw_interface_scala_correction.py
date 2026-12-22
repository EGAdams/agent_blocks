#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich", "claude-agent-sdk"]
# ///
"""ADW Interface Scala Correction -- EG says a filed page is in the wrong place or has the wrong name; fix it, and teach the rules.

    stage record:  record -> propose -> check -> report
    stage apply:   apply -> verify

`record` puts the page where EG says it belongs (the original scan is never touched) and keeps the correction
with its OCR text. `propose` asks Sonnet for ONE find/replace patch to the section of `scala/rules.py` between
the `improvable` markers -- the Claude CLI with no tools, the same shape as the agent-improvement engine's
`ClaudeCliImprover`. `check` is the judge, and Sonnet cannot reach it: the patch must apply inside the section
(`SectionChangePolicy`), must not quote the page, must pass every kept correction replayed, and the whole Scala
suite must stay green in a sandbox copy. A change that passes waits for EG (`awaiting_approval`); nothing is
written to the live rules until `--stage apply --cycle <id>`, which re-checks, writes, runs the suite on the live
tree and puts the old file back if it fails.

    lancedb_memory/.venv/bin/python adws/adw_interface_scala_correction.py --filed /path/to/page.jpg \\
        --folder documents_511/probate --title "probate affidavit of heirship" [--note "..."] [--result-out r.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import difflib
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

_HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( _HERE ))
sys.path.insert( 0, str( _HERE.parent / "lancedb_memory" ))

from sssf_roles import ( ConsoleLifecycleLog, IApplication, ILifecycleLog, IPhase, LifecycleLogged,
                         ManualContextPhaseExecutor, PrintLifecycleLog, SessionRunFactory, SssfConfigLoader )
from adw_modules.data_types import PhaseParams
from adw_modules.debug_events import SssfDebugEvents
from adw_modules.monitored_phase import MonitoredSssfPhase

from agent_improvement.improvers import _first_object
from agent_improvement.models import PromptPatch
from agent_improvement.patching import SectionChangePolicy
from scala.cabinet import FilingCabinet
from scala.corrections import ( MARK_END, MARK_START, Correction, CorrectionBook, Replay, clean_title,
                                copies_page_text, improvable, new_id, put_right )
from scala.ocr import TesseractOcr

LIVE_SCALA = _HERE.parent / "lancedb_memory" / "scala"
DATA = Path( os.environ.get( "SCALA_CORRECTIONS_DIR", str( _HERE / "adw_data" / "scala_corrections" )))
CAPTURES = _HERE / "adw_data" / "n8n_bridge" / "captures"
PYTHON = _HERE.parent / "lancedb_memory" / ".venv" / "bin" / "python"

INSTRUCTIONS = """You improve Scala's document-sorting rules: one table of keywords per kind of page.

A person has just corrected where one scanned page was filed. Make the smallest edit to the SECTION below
that makes this kind of page file where the person says, under the name the person gave.

Rules:
- Answer with exactly one JSON object and nothing else:
  {"summary": "...", "edits": [ {"find": "...", "replace": "..."} ]}
- Each "find" is an exact substring of the section, copied byte for byte, that occurs once. "replace" replaces it.
  Use one edit for a new keyword rule and another for a TITLES line when the page needs a new name. Two edits at most.
- Add keywords or one TITLES line; keep it short. A keyword is a word or short phrase that names the kind of
  page (for example "affidavit of identity"), lower case. Never copy a sentence from the page, and never use a
  person's name, an address, an account or case number, or any figure from it: the page is private.
- Keep the existing format, one line per entry, and the order (most specific first).
- Do not touch anything outside the section and do not add imports or code."""


# -- Values --------------------------------------------------------------------

@dataclass( frozen=True )
class CorrectionRequest:
    stage:      str
    filed:      Path
    folder:     str
    title:      str
    note:       str
    cycle:      str
    config:     str
    adw_id:     str | None
    result_out: str


@dataclass
class CorrectionRun:
    request:  CorrectionRequest
    cycle_id: str = ""
    correction: Correction | None = None
    new_path: Path | None = None
    patches:  list[ PromptPatch ] = field( default_factory=list )
    candidate: str = ""
    gates:    list[ dict ] = field( default_factory=list )
    outcome:  str = ""
    summary:  str = ""
    diff:     str = ""
    tests:    str = ""

    @property
    def dir( self ) -> Path:
        return DATA / "cycles" / self.cycle_id


# -- The pieces ----------------------------------------------------------------

def sha256_text( text: str ) -> str:
    return hashlib.sha256( text.encode()).hexdigest()


def run_suite( scala_dir: Path ) -> tuple[ bool, str ]:
    """Scala's own suite, run as a script from the tree that holds `scala_dir`; ( passed, last line )."""
    done = subprocess.run( [ str( PYTHON ), str( scala_dir / "tests" / "test_scala.py" ) ], cwd=scala_dir.parent,
                           capture_output=True, text=True, timeout=300 )
    lines = ( done.stdout.strip().splitlines() or done.stderr.strip().splitlines() or [ "" ])
    last = lines[ -1 ][ :200 ]
    return done.returncode == 0, last


def sandbox( box: Path, rules_py: str ) -> Path:
    """A throwaway lancedb_memory: `scala` copied with the candidate rules, everything else linked to the live tree."""
    live = LIVE_SCALA.parent
    tree = box / "lancedb_memory"
    tree.mkdir()
    for entry in live.iterdir():
        if entry.name not in ( "scala", "__pycache__", ".venv" ):
            ( tree / entry.name ).symlink_to( entry )
    ( box / "adws" ).symlink_to( _HERE )
    shutil.copytree( LIVE_SCALA, tree / "scala", ignore=shutil.ignore_patterns( "__pycache__" ))
    ( tree / "scala" / "rules.py" ).write_text( rules_py )
    return tree / "scala"


class SonnetRulesImprover:
    """No tools, no session, one answer: the Claude CLI on Sonnet."""

    def __init__( self, model: str = "sonnet", timeout: float = 300.0,
                  runner: Callable[ ..., subprocess.CompletedProcess ] = subprocess.run ):
        self._model, self._timeout, self._runner = model, timeout, runner

    def propose( self, section: str, correction: Correction, wrong_title: str, page_text: str ) -> list[ PromptPatch ]:
        prompt = "\n\n".join( [
            INSTRUCTIONS,
            "SECTION (the only text you may change):\n<<<\n" + section + "\n>>>",
            f"CORRECTION: the page was filed as { correction.wrong_folder or 'unknown' }"
            f"{ ' named ' + wrong_title if wrong_title else '' }. The person says it belongs in "
            f"{ correction.right_folder }" + ( f" and should be named { correction.right_title }" if correction.right_title else "" )
            + ( f". Their note: { correction.note }" if correction.note else "." ),
            "THE PAGE'S TEXT (private; use it only to choose keywords, never copy it):\n<<<\n" + page_text[ :4000 ] + "\n>>>" ] )
        argv = [ "claude", "-p", "--model", self._model, "--tools", "", "--no-session-persistence", "--output-format", "text" ]
        done = self._runner( argv, input=prompt, capture_output=True, text=True, timeout=self._timeout )
        if done.returncode != 0:
            raise RuntimeError( f"Sonnet exited { done.returncode }: { ( done.stderr or done.stdout ).strip()[ :300 ]}" )
        data = _first_object( done.stdout )
        edits = data.get( "edits" ) or [ data ]
        return [ PromptPatch( find=str( e.get( "find", "" )), replace=str( e.get( "replace", "" )), summary=str( data.get( "summary", "" )),
                              expected_benefit="", author=f"claude-cli:{ self._model }" ) for e in edits[ :2 ] if isinstance( e, dict )]


# -- Phases --------------------------------------------------------------------

class _Step( LifecycleLogged, IPhase ):
    """One phase: a name, a description that says what it does, and a function of the run."""

    def __init__( self, name: str, description: str, state: CorrectionRun, fn: Callable[ [ CorrectionRun ], str ],
                  logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._name, self._description, self._state, self._fn = name, description, state, fn

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name=self._name, kind="code", owner="scala", description=self._description )

    def act( self, handle ) -> str:
        if self._state.outcome in ( "failed", "no_rule_change" ) or ( self._state.outcome == "rejected" and self._name != "report" ):
            return "skipped"
        try:
            return self._fn( self._state )
        except Exception as exc:                          # a phase never raises into the executor
            self._state.outcome, self._state.summary = "failed", f"{ self._name }: { str( exc )[ :300 ]}"
            return "failed"


class Workshop:
    """What the phases do. Each method takes the run and returns the phase's one-line answer."""

    def __init__( self, cabinet: FilingCabinet, book: CorrectionBook, improver: SonnetRulesImprover ):
        self._cabinet, self._book, self._improver = cabinet, book, improver

    # record: the person's answer, put in place and kept
    def record( self, run: CorrectionRun ) -> str:
        r = run.request
        filed = r.filed.resolve()
        inside = self._cabinet.root.resolve() in filed.parents
        if not ( inside or CAPTURES.resolve() in filed.parents ):
            raise ValueError( "the page is neither in the cabinet nor in the captures folder" )
        title = clean_title( r.title )
        if r.title and not title:
            raise ValueError( f"{ r.title !r} cannot be made into a file name; use letters and numbers" )
        digest = hashlib.sha256( filed.read_bytes()).hexdigest()
        run.cycle_id = new_id( digest )
        text = TesseractOcr().read( filed )
        wrong_folder = filed.parent.relative_to( self._cabinet.root.resolve()).as_posix() if inside else ""
        run.correction = Correction( id=run.cycle_id, at=run.cycle_id[ :14 ], sha256=digest, wrong_folder=wrong_folder,
                                     wrong_name=filed.name, right_folder=r.folder.strip( "/" ), right_title=title, note=r.note[ :300 ])
        if inside:
            run.new_path = put_right( self._cabinet, filed, run.correction.right_folder, title )
        else:                                              # a capture: copy, keep the original
            run.new_path, _ = self._cabinet.file( filed, run.correction.right_folder, digest, title )
        self._book.add( run.correction, text )
        run.dir.mkdir( parents=True, exist_ok=True )
        return f"filed as { run.new_path.name }"

    # propose: Sonnet writes one patch
    def propose( self, run: CorrectionRun ) -> str:
        c = run.correction
        rules_py = ( LIVE_SCALA / "rules.py" ).read_text()
        (run.dir / "base_rules.py").write_text( rules_py )
        if not Replay( self._book ).failures( LIVE_SCALA / "rules.py" ):
            run.outcome = "no_rule_change"
            run.summary = "the rules already file this kind of page where you say; it was sent to Haiku or a rule was bypassed"
            return "no change needed"
        wrong_title = c.wrong_name.rsplit( ".", 1 )[ 0 ].split( "_", 2 )[ -1 ] if c.wrong_name.count( "_" ) >= 2 else ""
        run.patches = self._improver.propose( improvable( rules_py ), c, wrong_title, self._book.text( c ))
        ( run.dir / "patch.json" ).write_text( json.dumps( [ p.model_dump() for p in run.patches ], indent=1 ))
        return ( run.patches[ 0 ].summary[ :120 ] if run.patches else "" ) or "a patch"

    # check: the judge; Sonnet cannot reach it
    def check( self, run: CorrectionRun ) -> str:
        base = ( run.dir / "base_rules.py" ).read_text()
        policy = SectionChangePolicy( start=MARK_START, end=MARK_END, max_growth=900 )
        candidate, problems = base, [] if run.patches else [ "Sonnet proposed no edit" ]
        for patch in run.patches:
            candidate, found = policy.apply( candidate, patch )
            problems += found
        run.gates.append( { "name": "patch_policy", "status": "block" if problems else "allow", "detail": "; ".join( problems ) or "inside the section, small" } )
        if problems:
            return self._reject( run, "the patch is outside what it may change: " + "; ".join( problems ))
        added = "\n".join( line[ 1: ] for line in difflib.unified_diff( base.splitlines(), candidate.splitlines(), lineterm="", n=0 ) if line.startswith( "+" ) and not line.startswith( "+++" ))
        run.diff = "\n".join( difflib.unified_diff( base.splitlines(), candidate.splitlines(), "rules.py", "rules.py (proposed)", lineterm="", n=1 ))
        import re
        quoting = copies_page_text( added, self._book.text( run.correction )) or bool( re.search( r"\d{5,}", added ))
        run.gates.append( { "name": "privacy", "status": "block" if quoting else "allow", "detail": "quotes the page or adds a long number" if quoting else "keywords only" } )
        if quoting:
            return self._reject( run, "the patch quotes the page or adds a long number" )
        run.candidate = candidate
        ( run.dir / "candidate_rules.py" ).write_text( candidate )
        missed = Replay( self._book ).failures( run.dir / "candidate_rules.py" )
        run.gates.append( { "name": "replay", "status": "block" if missed else "allow", "detail": "; ".join( missed ) or f"all { len( self._book.all())} corrections come out right" } )
        if missed:
            return self._reject( run, "a corrected page still files wrongly: " + "; ".join( missed ))
        with tempfile.TemporaryDirectory() as box:
            copy = sandbox( Path( box ), candidate )
            ok, last = run_suite( copy )
        run.tests = last
        run.gates.append( { "name": "suite", "status": "allow" if ok else "block", "detail": last } )
        if not ok:
            return self._reject( run, "Scala's tests fail with the change: " + last )
        run.outcome, run.summary = "awaiting_approval", run.patches[ 0 ].summary
        return "all gates allow; waiting for EG"

    @staticmethod
    def _reject( run: CorrectionRun, why: str ) -> str:
        run.outcome, run.summary = "rejected", why
        return "rejected"

    def report( self, run: CorrectionRun ) -> str:
        record = { "outcome": run.outcome, "summary": run.summary, "cycle": run.cycle_id, "gates": run.gates, "diff": run.diff, "tests": run.tests }
        if run.dir.exists():
            ( run.dir / "report.json" ).write_text( json.dumps( record, indent=1 ))
        return run.outcome

    # apply: only after EG said yes
    def apply( self, run: CorrectionRun ) -> str:
        cyc = DATA / "cycles" / run.request.cycle
        run.cycle_id = run.request.cycle
        base, candidate = cyc / "base_rules.py", cyc / "candidate_rules.py"
        live = LIVE_SCALA / "rules.py"
        if not candidate.is_file() or not base.is_file():
            raise ValueError( f"no proposed change called { run.request.cycle !r}" )
        if live.read_text() != base.read_text():
            run.outcome, run.summary = "rejected", "the live rules changed after this proposal was made; run the correction again"
            return "stale"
        shutil.copy2( live, cyc / "rules_before_apply.py" )
        live.write_text( candidate.read_text())
        return "written"

    def verify( self, run: CorrectionRun ) -> str:
        if run.outcome == "rejected":
            return "skipped"
        ok, last = run_suite( LIVE_SCALA )
        again = not Replay( self._book ).failures( LIVE_SCALA / "rules.py" )
        run.tests = last
        if ok and again:
            run.outcome, run.summary = "applied", "the new rules are live; the suite and every correction pass"
            return "live"
        shutil.copy2( DATA / "cycles" / run.cycle_id / "rules_before_apply.py", LIVE_SCALA / "rules.py" )
        run.outcome, run.summary = "rolled_back", f"the live check failed ({ last }); the old rules are back"
        return "rolled back"


# -- Application -----------------------------------------------------------------

def _parse( argv: list[ str ]) -> CorrectionRequest:
    p = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    p.add_argument( "prompt", nargs="?", default="correct a filing" )
    p.add_argument( "--stage", choices=[ "record", "apply" ], default="record" )
    p.add_argument( "--filed", default="" )
    p.add_argument( "--folder", default="" )
    p.add_argument( "--title", default="" )
    p.add_argument( "--note", default="" )
    p.add_argument( "--cycle", default="" )
    p.add_argument( "--config", default="adws/adw_sssf_config/sssf.config.yaml" )
    p.add_argument( "--adw-id", default=None )
    p.add_argument( "--result-out", default="" )
    a = p.parse_args( argv )
    if a.stage == "record" and not ( a.filed and a.folder ):
        p.error( "--stage record needs --filed and --folder" )
    if a.stage == "apply" and not a.cycle:
        p.error( "--stage apply needs --cycle" )
    return CorrectionRequest( stage=a.stage, filed=Path( a.filed or "." ), folder=a.folder, title=a.title, note=a.note,
                              cycle=a.cycle, config=a.config, adw_id=a.adw_id, result_out=a.result_out )


class CorrectionApplication( LifecycleLogged, IApplication ):
    def __init__( self, workshop: Workshop, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._workshop = workshop

    def run( self, argv: list[ str ]) -> int:
        request = _parse( argv )
        cfg = SssfConfigLoader( PrintLifecycleLog()).load( request.config )
        run = SessionRunFactory( PrintLifecycleLog()).create( cfg, request.adw_id )
        log: ILifecycleLog = ConsoleLifecycleLog( run )
        state, w = CorrectionRun( request=request ), self._workshop
        steps = ( [ ( "record", "Put the page where the person says and keep the correction with its text", w.record ),
                    ( "propose", "Ask Sonnet for one patch to the rules' improvable section", w.propose ),
                    ( "check", "The judge: patch policy, privacy, replay of every correction, the whole suite in a sandbox", w.check ),
                    ( "report", "Write the proposal and its gate results for the person to approve", w.report ) ]
                  if request.stage == "record" else
                  [ ( "apply", "Write the approved rules into the live tree, keeping the old file", w.apply ),
                    ( "verify", "Run the suite and every correction on the live tree; put the old rules back if either fails", w.verify ) ] )
        events = SssfDebugEvents( run )
        with ExitStack() as cleanup:
            phases = [ MonitoredSssfPhase( _Step( n, d, state, f, log ), run.adw_id, n, events ) for n, d, f in steps ]
            for ph in phases:
                cleanup.callback( ph.close )
            executor = ManualContextPhaseExecutor( PrintLifecycleLog())
            for ph in phases:
                executor.execute( run, ph )
        accepted = state.outcome not in ( "failed", "" )
        if request.result_out:
            Path( request.result_out ).write_text( json.dumps( {
                "outcome": state.outcome or "failed", "problems": [] if accepted else [ "correction" ],
                "proposal": { "cycle": state.cycle_id or request.cycle, "summary": state.summary, "diff": state.diff,
                              "tests": state.tests, "gates": state.gates, "filed_as": state.new_path.name if state.new_path else "",
                              "filed_in": str( state.new_path.parent ) if state.new_path else "" } } ))
        print( f"{ state.outcome }: { state.summary }" )
        return run.finish( accepted=accepted, reason=f"{ state.outcome }: { state.summary }"[ :200 ] )


def build_application() -> IApplication:
    book = CorrectionBook( DATA )
    return CorrectionApplication( Workshop( FilingCabinet(), book, SonnetRulesImprover()), PrintLifecycleLog())


if __name__ == "__main__":
    sys.exit( build_application().run( sys.argv[ 1: ]))
