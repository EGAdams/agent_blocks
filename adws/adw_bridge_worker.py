#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich", "aiohttp"]
# ///
"""ADW Bridge Worker -- take one ChatGPT task from the agent-bridge gateway and run it here.

Outbound only: polls the gateway over HTTPS, claims one task with a lease,
checks it against this machine's own policy, hands it to the on-machine agent
through `agent_comms`' post office, and publishes the answer back. Read
operations (inspect, explain, search_memory) run as before with
`codex exec --sandbox read-only`. The one write operation, `implement`, runs
only in `workspace_write` mode, only for an agent whose card declares it as a
write, and only in a workspace that `agent_bridge_worker/workspaces.json`
marks `writes: true` and that passes its checks (a git repository directly
under the write root, no symlinks, nothing the bridge itself runs from); the
Codex card runs it with `--sandbox workspace-write` jailed to that one
directory. `scan` runs only in `device_control` mode, for the `scanner` agent,
and only when `~/.config/scan_bridge/worker_token` exists: the ScannerAgent
starts one Window or Freezer scan through the dashboard's loopback scan
façade (keyed by the task id, so a retry never scans twice), follows that scan
by its id, uploads its pages and text to the gateway and waits for Mazda's
verdict -- no model and no shell in the path. `print` and `print_cancel` also
run only in `device_control` mode, and `print_status` / `print_discover` in
`read_only`, all for the `printer` agent and only when
`~/.config/startrek_printer/enabled` exists: the PrinterAgent runs
`adw_printer.py` once per task (keyed by the task id, so a retry never prints
twice) and never stops a print it started. No inbound
port, no shell built from the request. Run it once (default), `--drain` until
the queue is empty, or `--watch` to keep checking (what the
`agent-bridge-worker` user service runs). In watch mode an idle check is one
GET and nothing else; how often it checks is `agent_bridge_worker/
poll_settings.json`, read through `agent_bridge_worker.polling`.
Dad's machine lane can use `--task-wake-url` to drain on authenticated
WebSocket notifications and reconnects.

    Phases:  ClaimTask -> ResolveAgent -> ResolveWorkspace -> PrepareExecution
             -> PrepareWorkspace -> ExecuteAgent -> VerifyChanges -> CollectResult
             -> CollectEvents -> PublishResult -> FinalizeTask

PrepareWorkspace, VerifyChanges and CollectResult do nothing for a read task.

The business logic is `agent_bridge_worker.service.BridgeTaskRun`; each phase
here calls one of its methods, so this orchestration can be swapped for
`BridgeTaskRun.run_one()` without touching the logic.

    BRIDGE_URL=https://bridge.example/api/agent-bridge/v1 \\
    BRIDGE_WORKER_TOKEN_FILE=~/.config/agent_bridge/worker_token \\
    lancedb_memory/.venv/bin/python adws/adw_bridge_worker.py [--drain]
"""
from __future__ import annotations

import argparse
import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

_HERE = Path( __file__ ).resolve().parent
for _path in ( _HERE, _HERE.parent / "lancedb_memory" ):
    if str( _path ) not in sys.path:
        sys.path.insert( 0, str( _path ))

from sssf_roles import ( ConsoleLifecycleLog, ILifecycleLog, IPhase, IPhaseHandle, LifecycleLogged,  # noqa: E402
                         ManualContextPhaseExecutor, PrintLifecycleLog, SessionRunFactory, SssfConfigLoader )

from adw_modules.data_types import PhaseParams  # noqa: E402

from agent_bridge_worker.lanes import WorkerLane  # noqa: E402
from agent_bridge_worker.models import OutcomeKind, RunReport  # noqa: E402
from agent_bridge_worker.service import BridgeTaskRun  # noqa: E402

REQUIRED_AGENTS: list[ str ] = []          # no model in the worker; Codex runs behind the post office
SENDER     = "chatgpt-bridge"
WORKSPACES_FILE = _HERE.parent / "lancedb_memory" / "agent_bridge_worker" / "workspaces.json"
WRITE_DATA = _HERE / "adw_data" / "bridge_write"      # journal, patches, locks (gitignored with adw_data)
SCAN_FACADE_URL = os.environ.get( "SCAN_BRIDGE_URL", "http://127.0.0.1:8765/api/scan-bridge/v1" )
SCAN_TOKEN_FILE = Path.home() / ".config" / "scan_bridge" / "worker_token"
SCAN_WORKDIR    = _HERE / "adw_data" / "scan_bridge"    # the `scanners` workspace: empty, nothing runs in it
PRINT_ENABLED   = Path.home() / ".config" / "startrek_printer" / "enabled"   # printing is off until this exists
PRINT_WORKDIR   = _HERE / "adw_data" / "printer" / "workspace"   # the `printers` workspace: empty, nothing runs in it
PRINT_ADW       = _HERE / "adw_printer.py"
BROWSER_ENABLED = Path.home() / ".config" / "startrek_browser" / "enabled"   # browser control is off until this exists
BROWSER_WORKDIR = _HERE / "adw_data" / "browser_control" / "workspace"      # the `browser` workspace: empty, nothing runs in it
BROWSER_ADW     = _HERE / "adw_browser_control.py"
RELAY_ENABLED   = Path.home() / ".config" / "startrek_relay" / "enabled"     # the ChatGPT relay is off until this exists
RELAY_WORKDIR   = _HERE / "adw_data" / "chatgpt_relay" / "workspace"        # the `chatgpt-relay` workspace: empty, nothing runs in it
RELAY_ADW       = _HERE / "adw_chatgpt_relay.py"
DEPLOY_ENABLED  = Path.home() / ".config" / "startrek_deploy" / "enabled"     # the Deployment ADW is off until this exists
DEPLOY_WORKDIR  = _HERE / "adw_data" / "deployment" / "workspace"           # the `deploy` workspace: empty, nothing runs in it
DEPLOY_ADW      = _HERE / "adw_deploy.py"
STORAGE_ENABLED = Path.home() / ".config" / "scala_storage" / "enabled"       # Scala's multi-machine filing is off until this exists
STORAGE_WORKDIR = _HERE / "adw_data" / "scala_storage" / "workspace"         # the `scala-storage` workspace: empty, nothing runs in it
STORAGE_ADW     = _HERE / "adw_scala_storage.py"
SUPERVISOR_ENABLED = Path.home() / ".config" / "machine_supervisor" / "bridge_enabled"   # the supervisors' mailboxes are off until this exists
SUPERVISOR_WORKDIR = _HERE / "adw_data" / "machine_supervisor" / "workspace"            # the `machine-supervisor` workspace: empty, nothing runs in it
SUPERVISOR_MAILBOX_ADW = _HERE / "adw_machine_mailbox.py"
SUPERVISOR_TODO_ADW    = _HERE / "adw_machine_todo.py"
TRIAGE_ENABLED    = Path.home() / ".config" / "failure_triage" / "bridge_enabled"   # failure triage's status is off until this exists
TRIAGE_WORKDIR    = _HERE / "adw_data" / "failure_triage" / "workspace"            # the `failure-triage` workspace: empty, nothing runs in it
TRIAGE_STATUS_ADW = _HERE / "adw_failure_triage_status.py"
TRIAGE_FIX_ADW    = _HERE / "adw_failure_triage_fix.py"
TRIAGE_LESSONS_ADW = _HERE / "adw_failure_lessons.py"
ANDROID_ENABLED = Path.home() / ".config" / "android_photos" / "enabled"    # the phone's photos are off until this exists
ANDROID_WORKDIR = _HERE / "adw_data" / "android_photos" / "workspace"       # the `android-photos` workspace: empty, nothing runs in it
ANDROID_ADW     = _HERE / "adw_android_photos.py"
IMPROVE_ENABLED = Path.home() / ".config" / "agent_improvement" / "bridge_enabled"   # agent improvement is off until this exists
IMPROVE_WORKDIR = _HERE / "adw_data" / "agent_improvement" / "workspace"    # the `agent-improvement` workspace: empty, nothing runs in it
IMPROVE_CYCLE_ADW = _HERE / "adw_improvement_cycle.py"
IMPROVE_OPS_ADW   = _HERE / "adw_improvement_ops.py"
IMPROVE_PYTHON    = _HERE.parent / "lancedb_memory" / ".venv" / "bin" / "python"   # imports the target's runner
#: The RSI framework copy the pilot was verified with; overridden by AGENT_IMPROVEMENT_RSI_ROOT in the unit's env.
IMPROVE_RSI_ROOT  = Path( os.environ.get( "AGENT_IMPROVEMENT_RSI_ROOT",
                                          str( Path.home() / "staging" / "rsi_pilot" / "self_improving_agent" )))
NOTES_REVIEW_ADW = _HERE / "adw_notes_review.py"                               # the notes review_* operations
NOTES_ENABLED   = Path.home() / ".config" / "startrek_notes" / "enabled"     # the Notes diagnostic is off until this exists
NOTES_DIR       = Path( os.environ.get( "NOTES_DIR", str( Path.home() / "notes" )))   # the dashboard's NOTES_DIR
NOTES_URL       = os.environ.get( "NOTES_ENDPOINT_URL", "http://127.0.0.1:8765" )     # the dashboard, loopback
NOTES_WORKDIR   = _HERE / "adw_data" / "notes_bridge" / "workspace"   # the `notes` workspace: empty, nothing runs in it
NOTES_TOKEN_FILE = Path.home() / ".config" / "startrek_notes" / "notes_token"   # agent-bridge-notes: notes:read + notes:write
NOTES_ACTIVITY  = Path( os.environ.get( "NOTES_ACTIVITY_LOG", str( Path.home() / ".cache" / "agent_bridge" / "notes_activity.jsonl" )))
UV              = Path.home() / ".local" / "bin" / "uv"
MAX_DRAIN  = 20
POLL_SETTINGS = _HERE.parent / "lancedb_memory" / "agent_bridge_worker" / "poll_settings.json"
EXIT_NOT_AUTHORISED = 78   # EX_CONFIG; the systemd unit's RestartPreventExitStatus


class SystemClock:
    def monotonic( self ) -> float:
        return time.monotonic()

    def sleep( self, seconds: float ) -> None:
        time.sleep( seconds )


class SignalWaiter:
    """IWaiter: sleeps until the time is up, `wake()` is called, or SIGTERM / SIGINT asks it to stop."""

    def __init__( self ) -> None:
        self._stop  = threading.Event()
        self._moved = threading.Event()
        for sig in ( signal.SIGTERM, signal.SIGINT ):
            signal.signal( sig, self._end )

    def _end( self, *_: object ) -> None:
        self._stop.set()
        self._moved.set()

    def wake( self ) -> None:
        self._moved.set()

    @property
    def stopping( self ) -> bool:
        return self._stop.is_set()

    def wait( self, seconds: float | None ) -> bool:
        self._moved.wait( seconds )
        self._moved.clear()
        return self._stop.is_set()


def listen_for_wakes( path: Path, wake: Callable[[], None ], say: Callable[[ str ], None ]) -> None:
    """Bridge Live writes `path` when a task is queued. Without it the worker still checks on its own schedule."""
    from object_trace.adapters.inotify_signal import InotifySignal

    def listen( signal_: Any ) -> None:
        seen = signal_.mark()
        while True:
            now = signal_.wait( seen, 3600.0 )
            if now != seen:
                seen = now
                wake()

    try:
        path.parent.mkdir( parents=True, exist_ok=True )
        threading.Thread( target=listen, args=( InotifySignal( path ), ), name="wake-file", daemon=True ).start()
    except OSError as error:
        say( f"not listening for wakes ({ error }); checking on schedule only" )


_PHASE_LOG: list[ Callable[ ..., Any ]] = []      # the running phase's log; one run, one thread


def mirror( line: str ) -> None:
    """An agent's step, into whichever phase is waiting for it, so the Object Debugger shows it live."""
    if _PHASE_LOG:
        _PHASE_LOG[ 0 ]( message=line )


class ServicePhase( LifecycleLogged, IPhase ):
    """One SSSF phase that calls one BridgeTaskRun method."""

    def __init__( self, name: str, description: str, act: Callable[[], Any ], logger: ILifecycleLog ) -> None:
        LifecycleLogged.__init__( self, logger )
        self._name, self._description, self._act = name, description, act

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name=self._name, kind="code", owner="chatgpt-bridge", description=self._description )

    def act( self, handle: IPhaseHandle ) -> Any:
        _PHASE_LOG[ : ] = [ handle.log ]
        try:
            return self._act()
        finally:
            _PHASE_LOG.clear()


def configured_workspaces() -> Any:
    """The workspaces file, with the places the bridge itself runs from protected. One reader for the
    application and for the watcher's lane filter, so they cannot disagree about what a coding workspace is."""
    from agent_bridge_worker.workspaces import ConfiguredWorkspaces
    home = Path.home()
    return ConfiguredWorkspaces.load( WORKSPACES_FILE, protected=[
        _HERE, _HERE.parent / "lancedb_memory" / "agent_bridge_worker", _HERE.parent / "lancedb_memory" / "agent_comms",
        _HERE.parent / "agent_bridge", home / ".config" / "agent_bridge", home / ".codex-bridge", home / ".codex",
        home / ".claude", home / ".claude-bridge" ])


def build_application( base_url: str, worker_id: str, hooks: Any = None, lane: WorkerLane = WorkerLane()) -> BridgeTaskRun:
    """The composition root: the only place that names a concrete. `hooks` (an object_trace AdwRunTrace) traces
    the gateway and every agent adapter as objects; without it nothing is traced."""
    from agent_bridge_worker.adapters.git_changes import GitChangeTracker
    from agent_bridge_worker.adapters.http_gateway import HttpTaskGateway, load_worker_token
    from agent_bridge_worker.adapters.jailed_checks import JailedCheckRunner
    from agent_bridge_worker.adapters.registry_guard import AgentRegistryGuard
    from agent_bridge_worker.adapters.json_journal import JsonWriteJournal
    from agent_bridge_worker.adapters.post_office_agent import PostOfficeAgent
    from agent_bridge_worker.repeat_answers import JsonAnswerStore, RepeatAnswers
    from agent_bridge_worker.adapters.workspace_lock import FlockWorkspaceLock
    from agent_bridge_worker.adapters.http_scan_facade import HttpScanFacade, load_scan_token
    from agent_bridge_worker.ports import GatewayError
    from agent_bridge_worker.policy import FixedFirstWorkspaces, ScopedPolicy, scoped_operations
    from agent_bridge_worker.scanner_agent import ScannerAgent
    from agent_bridge_worker.printer_agent import PrinterAgent
    from agent_bridge_worker.notes_agent import NotesAgent
    from agent_bridge_worker.browser_agent import BrowserAgent
    from agent_bridge_worker.download_publisher import DownloadPublisher
    from agent_bridge_worker.adapters.browser_process import UvBrowserCommands
    from agent_bridge_worker.chatgpt_relay_agent import ChatGptRelayAgent
    from agent_bridge_worker.adapters.chatgpt_relay_process import UvChatGptCommands
    from agent_bridge_worker.deploy_agent import DeployAgent
    from agent_bridge_worker.adapters.deploy_process import UvDeployCommands
    from agent_bridge_worker.scala_storage_agent import ScalaStorageAgent
    from agent_bridge_worker.adapters.scala_storage_process import UvScalaStorageCommands
    from agent_bridge_worker.machine_supervisor_agent import MachineSupervisorAgent
    from agent_bridge_worker.android_photos_agent import AndroidPhotosAgent
    from agent_bridge_worker.adapters.android_photos_process import UvAndroidPhotoCommands
    from agent_bridge_worker.adapters.machine_supervisor_process import UvMachineSupervisorCommands
    from agent_bridge_worker.improvement_agent import ImprovementAgent
    from agent_bridge_worker.triage_agent import TriageAgent
    from agent_bridge_worker.adapters.triage_process import UvTriageCommands
    from agent_bridge_worker.adapters.improvement_process import ProcessImprovementCommands
    from agent_bridge_worker.adapters.notes_store import FilesystemNotesStore, HttpNotesEndpoint
    from agent_bridge_worker.adapters.notes_bridge_http import HttpNotesBridge
    from agent_bridge_worker.adapters.notes_activity_log import JsonlNotesActivity
    from agent_bridge_worker.adapters.notes_review_process import UvNotesReviewCommands
    from agent_bridge_worker.notes_ops.commands import default_registry as notes_registry
    from agent_bridge_worker.adapters.printer_process import UvPrinterCommands
    from agent_bridge_worker.redaction import SecretScanner
    from agent_bridge_worker.write_session import ScopedWriteSession
    from agent_comms.executors.jail import BwrapJail, WorkspacePrivatePaths
    from agent_comms.factory import build_post_office
    from agent_comms.models import TaskRequest

    clock      = SystemClock()
    token      = load_worker_token()
    kit        = build_post_office( forward_failures_to_mechanic=False )
    workspaces = configured_workspaces()
    gateway    = HttpTaskGateway( base_url, token, skip=lane.skips( workspaces.write_names()))
    if hooks is not None:                               # observe only: every call and result passes through unchanged
        from agent_bridge_worker.adapters.traced import TracingGateway
        from object_trace.factory import default_tracer
        gateway = TracingGateway( gateway, default_tracer(), lambda: hooks.current )
        hooks.closing( gateway.close )

    def relay( task, line: str ) -> None:              # a worker's real steps, shown live at the gateway
        try:
            gateway.event( task, "progress", line )
        except GatewayError:
            pass
    from agent_bridge_worker.cashy_agent import Machine
    machine_only = Machine.lane_agents( MACHINES_FILE )  # served only by their own machine's lane (Sheila on BATI)
    offered    = { name: ops for name, ops in scoped_operations( kit.registry, SENDER ).items() if name not in machine_only }
    agents     = {}
    for name in offered:
        card    = kit.registry.card( name )
        timeout = max( float( card.settings.get( "timeout_seconds", 600 )),
                       float( card.settings.get( "write_timeout_seconds", 0 ))) + 60   # a writer's longer budget too
        agents[ name ] = PostOfficeAgent( SENDER, kit.dispatcher, kit.replies, kit.canceller, kit.board,
                                          kit.event_log, TaskRequest, clock, timeout_seconds=timeout, relay=relay, mirror=mirror )
    events     = next( iter( agents.values()), None )
    if events is None:
        raise RuntimeError( f"no agent in the post office accepts work from { SENDER }" )
    answers    = JsonAnswerStore( Path.home() / ".cache" / "agent_bridge" / "repeat_answers.json" )
    agents     = { name: RepeatAnswers( agent, answers, time.time ) for name, agent in agents.items()}
    home       = Path.home()
    for name, problem in workspaces.problems().items():
        print( f"workspace { name } is not write-enabled: { problem }", flush=True )
    check_jail = BwrapJail( WorkspacePrivatePaths(), state_dirs=[], env={ "PYTHONDONTWRITEBYTECODE": "1" }, network=False )
    from agent_bridge_worker.adapters.development_jail import development_check_jail
    development_jail = development_check_jail()

    def wrap_check( argv, root ):
        jail = development_jail if root == home / "bridge_workspaces/agent_blocks_dev" else check_jail
        return jail.wrap( argv, root, root, [] )

    def settled( local_task_id: str ) -> bool:
        envelope = kit.board.task( local_task_id )
        status   = getattr( getattr( envelope, "status", None ), "value", "" )
        return envelope is None or status in ( "succeeded", "failed", "cancelled", "timed_out" )

    from agent_bridge_worker.adapters.workspace_refresh import GitWorkspaceRefresher
    refresher = GitWorkspaceRefresher( _HERE.parent, home / ".cache/agent_bridge/development_baseline.json" )

    def refresh_development( workspace: str, workdir: Path ) -> None:
        if workspace != "agent_blocks_dev":
            return
        try:
            report = refresher.refresh( workdir )
        except Exception as exc:                        # an older copy is still workable; say so and go on
            print( f"agent_blocks_dev was not refreshed: { exc }", flush=True )
            return
        if report.updated or report.conflicts:
            print( f"agent_blocks_dev refreshed to { report.commit[ :8 ]}: { len( report.updated )} updated, "
                   f"kept but changed on both sides: { report.conflicts[ :20 ]}", flush=True )

    writes = ScopedWriteSession(
        FlockWorkspaceLock( WRITE_DATA / "locks" ), GitChangeTracker(),
        JailedCheckRunner( wrap_check ),
        JsonWriteJournal( WRITE_DATA ), workspaces.checks, settled, SecretScanner( known=[ token ]),
        write_problem=workspaces.write_problem, refresh=refresh_development, guard=AgentRegistryGuard())
    modes   = { "read_only", "workspace_write" }
    if SCAN_TOKEN_FILE.exists():                        # scanning is off until the façade token is provisioned
        SCAN_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "scanner" ]  = ScannerAgent( HttpScanFacade( SCAN_FACADE_URL, load_scan_token( SCAN_TOKEN_FILE )),
                                             gateway, clock )
        offered[ "scanner" ] = { "scan": False }
        modes.add( "device_control" )
    if PRINT_ENABLED.exists():                          # printing is off until EG creates the flag file
        PRINT_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "printer" ]  = PrinterAgent( UvPrinterCommands( UV, PRINT_ADW, _HERE.parent ), clock )
        offered[ "printer" ] = { "print": False, "print_cancel": False, "print_status": False, "print_discover": False }
        modes.add( "device_control" )
    self_contained: set[ str ] = set()
    if NOTES_ENABLED.exists():                          # the Notes diagnostic is off until EG creates the flag file
        NOTES_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        # Approved-note list/read/update go through the dashboard's token interface; without the token
        # file they are refused as "not provisioned" and only the diagnostic operations run.
        bridge = ( HttpNotesBridge( NOTES_URL, load_scan_token( NOTES_TOKEN_FILE ))
                   if NOTES_TOKEN_FILE.exists() else None )
        # The review_* operations (what blinks, stop it, edit it, resolve it, undo) are each one run of the Notes
        # Review ADW, which reads the same token file and keeps its own guards and undo points.
        review = UvNotesReviewCommands( UV, NOTES_REVIEW_ADW, _HERE.parent )
        agents[ "notes" ]  = NotesAgent( FilesystemNotesStore( NOTES_DIR ), HttpNotesEndpoint( NOTES_URL ), bridge,
                                         JsonlNotesActivity( NOTES_ACTIVITY ),
                                         # review_attach_pdf fetches ChatGPT's uploaded PDF from this same gateway
                                         notes_registry( review=review, uploads=gateway,
                                                         workdir=NOTES_WORKDIR.parent / "attach_tmp" ))
        offered[ "notes" ] = { "inspect": False, "implement": True }
        self_contained.add( "notes" )
    if BROWSER_ENABLED.exists():                        # the Browser Control ADW is off until EG creates the flag file
        BROWSER_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        # A download's files are published to the gateway (the same gateway object, so a traced run records it)
        # so ChatGPT can view them with browser_view_file, not only read that they exist on the desktop.
        agents[ "browser" ]  = BrowserAgent( UvBrowserCommands( UV, BROWSER_ADW, _HERE.parent ), clock,
                                             publisher=DownloadPublisher( gateway ))
        offered[ "browser" ] = { "inspect": False, "implement": True }
        self_contained.add( "browser" )                 # it changes a window, not a git workspace; the ADW verifies the result
    if RELAY_ENABLED.exists():                          # the ChatGPT relay is off until EG creates the flag file
        RELAY_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "chatgpt-relay" ]  = ChatGptRelayAgent( UvChatGptCommands( UV, RELAY_ADW, _HERE.parent ), clock )
        offered[ "chatgpt-relay" ] = { "inspect": False, "implement": True }
        # One name, used as both: `self_contained` is read as agent names in service.py and as workspace names
        # in lane.write_workspaces, so an agent called `chatgpt-relay` writing in a workspace called `relay`
        # would be refused for a workspace that is not write-enabled -- with a message about workspaces that
        # says nothing about the two spellings being different.
        self_contained.add( "chatgpt-relay" )           # it types into a window on another machine, not a git workspace
    if DEPLOY_ENABLED.exists():                         # the Deployment ADW is off until EG creates the flag file
        DEPLOY_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "deploy" ]  = DeployAgent( UvDeployCommands( UV, DEPLOY_ADW, _HERE.parent ), clock )
        offered[ "deploy" ] = { "inspect": False, "implement": True }
        # Agent and workspace share the name `deploy` (see the chatgpt-relay note above). The projects it changes
        # are fixed in adws/deployment/projects.json; the workspace itself is an empty directory.
        self_contained.add( "deploy" )
    if STORAGE_ENABLED.exists():                        # Scala's storage is off until EG creates the flag file
        STORAGE_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "scala-storage" ]  = ScalaStorageAgent( UvScalaStorageCommands( UV, STORAGE_ADW, _HERE.parent ), clock )
        offered[ "scala-storage" ] = { "inspect": False, "implement": True }
        # Agent and workspace share one name (see the chatgpt-relay note above). What it may write is fixed in
        # lancedb_memory/scala/storage/storage_targets.json; the workspace itself is an empty directory.
        self_contained.add( "scala-storage" )
    if SUPERVISOR_ENABLED.exists():                     # the Machine Supervisors' mailboxes are off until EG creates the flag file
        SUPERVISOR_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "machine-supervisor" ]  = MachineSupervisorAgent(
            UvMachineSupervisorCommands( UV, SUPERVISOR_MAILBOX_ADW, SUPERVISOR_TODO_ADW, _HERE.parent ), clock )
        offered[ "machine-supervisor" ] = { "inspect": False, "implement": True }
        # Agent and workspace share one name (see the chatgpt-relay note above). Reading a mailbox is `inspect`;
        # a todo is `implement`, and what the supervisor may then do is fixed by her guard, not by this workspace.
        self_contained.add( "machine-supervisor" )
    if TRIAGE_ENABLED.exists():                         # failure triage is off until EG creates the flag file
        TRIAGE_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "failure-triage" ]  = TriageAgent( UvTriageCommands( UV, TRIAGE_STATUS_ADW, TRIAGE_FIX_ADW, _HERE.parent,
                                                                       lessons_adw=TRIAGE_LESSONS_ADW ), clock )
        offered[ "failure-triage" ] = { "inspect": False, "implement": True }
        # Agent and workspace share one name (see the chatgpt-relay note above). Reading the ledger or the lessons is `inspect`;
        # recording a fix or a re-route is `implement`, and it changes only the triage ledger, never a git workspace.
        self_contained.add( "failure-triage" )
    if ANDROID_ENABLED.exists():                        # the phone's photos are off until EG creates the flag file
        ANDROID_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "android-photos" ]  = AndroidPhotosAgent( UvAndroidPhotoCommands( UV, ANDROID_ADW, _HERE.parent ), clock,
                                                          publisher=DownloadPublisher( gateway ))
        # Inspect only: there is no operation here that changes the phone, so nothing is offered as a write and
        # the workspace is not self-contained. The pictures reach the gateway as a browser download's files do.
        offered[ "android-photos" ] = { "inspect": False }
    if IMPROVE_ENABLED.exists():                        # agent improvement is off until EG creates the flag file
        IMPROVE_WORKDIR.mkdir( mode=0o700, parents=True, exist_ok=True )
        agents[ "agent-improvement" ]  = ImprovementAgent( ProcessImprovementCommands(
            IMPROVE_PYTHON, IMPROVE_CYCLE_ADW, IMPROVE_OPS_ADW, _HERE.parent,
            env={ "AGENT_IMPROVEMENT_RSI_ROOT": str( IMPROVE_RSI_ROOT )}), clock )
        offered[ "agent-improvement" ] = { "inspect": False, "implement": True }
        # Agent and workspace share one name (see the chatgpt-relay note above). What a cycle may change is fixed
        # by the target's profile and gates (adws/agent_improvement/profiles.py); the workspace is an empty directory.
        self_contained.add( "agent-improvement" )
    write_names = lane.write_workspaces( workspaces.write_names(), self_contained )
    resolver = FixedFirstWorkspaces({ "scanners": SCAN_WORKDIR, "printers": PRINT_WORKDIR, "notes": NOTES_WORKDIR, "browser": BROWSER_WORKDIR,
                                      "chatgpt-relay": RELAY_WORKDIR, "deploy": DEPLOY_WORKDIR,
                                      "scala-storage": STORAGE_WORKDIR, "machine-supervisor": SUPERVISOR_WORKDIR,
                                      "agent-improvement": IMPROVE_WORKDIR, "android-photos": ANDROID_WORKDIR,
                                      "failure-triage": TRIAGE_WORKDIR },
                                    workspaces )
    if hooks is not None:
        from agent_bridge_worker.adapters.traced import TracingAgent
        from object_trace.factory import default_tracer
        agents = { name: TracingAgent( agent, default_tracer(), name ) for name, agent in agents.items()}
    return BridgeTaskRun( gateway, ScopedPolicy( offered, write_names, frozenset( modes )),
                          resolver, agents, events, clock, worker_id, writes=writes, self_contained=frozenset( self_contained ))


MACHINES_FILE  = _HERE.parent / "lancedb_memory" / "agent_bridge_worker" / "machines.json"
MACHINE_WORKDIR = _HERE / "adw_data" / "cashy_bridge" / "workspace"         # the `cashy-r46` workspace: empty, nothing runs in it
#: each machine agent's empty workspace directory; a machine with no entry here gets `adw_data/<agent>_bridge/workspace`
MACHINE_WORKDIRS = { "cashy-r46": MACHINE_WORKDIR }


def machine_agent( machine: Any, clock: Any ) -> Any:
    """The one agent a machine lane runs, chosen by the machine's `machines.json` entry: Cashy on R46, the desktop
    Chrome on BATI, a read-only status on Dad's computer. A machine whose agent is none of these runs no lane at all."""
    if machine.agent.endswith( "-computer" ):
        from agent_bridge_worker.adapters.computer_status_process import MailboxStatusCommands
        from agent_bridge_worker.computer_status_agent import ComputerStatusAgent
        return ComputerStatusAgent( MailboxStatusCommands( _HERE / "adw_machine_mailbox.py", _HERE.parent ), clock, machine )
    if machine.agent.startswith( "cashy-" ):
        from agent_bridge_worker.adapters.cashy_process import LoopbackTabTitles, UvBankDesktop, UvCashyCommands, UvHandsFree
        from agent_bridge_worker.cashy_agent import CashyMachineAgent
        return CashyMachineAgent( UvCashyCommands( UV, _HERE, _HERE.parent, port=machine.chrome_port ), clock, machine,
                                  LoopbackTabTitles( port=machine.chrome_port ),
                                  desktop=None if machine.launch_chrome else UvBankDesktop( UV, _HERE, _HERE.parent ),
                                  hands=None if machine.launch_chrome else UvHandsFree( UV, _HERE, _HERE.parent ))
    if machine.agent == "bati-desktop":
        from agent_bridge_worker.adapters.bati_desktop_process import UvBatiCommands
        from agent_bridge_worker.bati_desktop_agent import BatiDesktopAgent
        return BatiDesktopAgent( UvBatiCommands( UV, _HERE, _HERE.parent ), clock, machine )
    raise RuntimeError( f"no machine-lane agent is built for { machine.agent!r}" )


class NoEvents:
    """ITaskEventSource for the machine lane: there is no post office here, so no local audit trail to forward."""

    def lines( self, local_task_id: str ) -> list[ str ]:
        return []


# These agents use Dad's private Bridge principal, including for Post Office dispatch.
DAD_PRIVATE_AGENTS = frozenset({ "dad-email", "cashy-dad", "shiori" })


def build_machine_application( base_url: str, worker_id: str, hooks: Any = None,
                               event_claim: bool = False ) -> BridgeTaskRun:
    """The machine lane's composition root: only this machine's own agents (Cashy on R46; the desktop Chrome and
    Sheila on BATI), only the workspaces the gateway pins to this machine's worker token. No coding workspace and no
    git write session; a post office only when `machines.json` names post-office agents for this machine."""
    from agent_bridge_worker.adapters.http_gateway import HttpTaskGateway, load_worker_token
    from agent_bridge_worker.cashy_agent import Machine
    from agent_bridge_worker.policy import ScopedPolicy, StaticWorkspaces

    machine = Machine.load( MACHINES_FILE, socket.gethostname())
    if machine is None:
        raise RuntimeError( f"{ socket.gethostname()} is not in { MACHINES_FILE.name }; this host runs no machine lane" )
    gateway = HttpTaskGateway( base_url, load_worker_token(), pinned=True )
    if hooks is not None:
        from agent_bridge_worker.adapters.traced import TracingGateway
        from object_trace.factory import default_tracer
        gateway = TracingGateway( gateway, default_tracer(), lambda: hooks.current )
        hooks.closing( gateway.close )
    workdir = MACHINE_WORKDIRS.get( machine.agent, _HERE / "adw_data" / f"{ machine.agent.replace( '-', '_' )}_bridge" / "workspace" )
    workdir.mkdir( mode=0o700, parents=True, exist_ok=True )
    # Cashy inherits the interop socket and Windows PATH from its worker. BATI's desktop ADW discovers its
    # own socket when it needs Windows, so an interop failure cannot delay the shared Sheila queue.
    if machine.agent.startswith( "cashy-" ) or machine.cashy_agent:
        from browser_control.link import WslInteropLink
        windows_ok, why = WslInteropLink().ensure()
        if not windows_ok:
            print( f"machine lane: { why }", flush=True )
    if not machine.agent.endswith( "-computer" ) and "/mnt/c/Windows/System32" not in os.environ.get( "PATH", "" ).split( ":" ):
        os.environ[ "PATH" ] = os.environ.get( "PATH", "" ) + ":/mnt/c/Windows/System32"
    clock    = SystemClock()
    agents   = { machine.agent: machine_agent( machine, clock )}
    if (machine.hostname == "dadscomputer" and machine.agent == "dad-computer"
            and os.environ.get( "DAD_TTY_DIAGNOSTICS" ) == "1"):
        from dad_diagnostics import DadDiagnostics
        from dad_terminal import exchange, ENABLED
        if ENABLED.is_file():
            agents[ machine.agent ] = DadDiagnostics( agents[ machine.agent ], load_worker_token(), exchange, gateway.event )
    caps     = { machine.agent: { "inspect": False, "implement": True }}
    if machine.agent.endswith( "-computer" ):
        caps = { machine.agent: { "inspect": False }}                # status only: nothing on that machine is written
    workdirs = { machine.agent: workdir }
    if machine.hostname == "dadscomputer" and machine.agent == "dad-computer":
        from lady_cash_agent import LadyCash, NAME as browser_name
        agents[ browser_name ] = LadyCash( gateway.event )
        caps[ browser_name ] = { "implement": True }
        workdirs[ browser_name ] = workdir
    if machine.alias == "R46":
        from agent_bridge_worker.download_publisher import DownloadPublisher
        from agent_bridge_worker.r46_terminal_agent import NAME, LocalTerminalAdw, R46TerminalAgent
        agents[ NAME ] = R46TerminalAgent( LocalTerminalAdw( _HERE / "adw_r46_terminal.py" ),
                                           publisher=DownloadPublisher( gateway ))
        caps[ NAME ] = { "inspect": False, "implement": True }
        workdirs[ NAME ] = workdir
    if machine.notes_agent:                                         # Dad's own notes, list and read only
        from agent_bridge_worker.adapters.dad_notes_process import DadHomeNoteReads
        from agent_bridge_worker.dad_notes_agent import DadNotesAgent
        agents[ machine.notes_agent ]   = DadNotesAgent( DadHomeNoteReads( _HERE / "adw_dad_home_note.py", _HERE.parent ), clock )
        caps[ machine.notes_agent ]     = { "inspect": False }      # a read: no workspace, no store is written
        workdirs[ machine.notes_agent ] = _HERE / "adw_data" / f"{ machine.notes_agent.replace( '-', '_' )}_bridge" / "workspace"
        workdirs[ machine.notes_agent ].mkdir( mode=0o700, parents=True, exist_ok=True )
    if machine.cashy_agent:                                          # Cashy alongside this machine's primary agent (BATI)
        cashy_machine = machine.model_copy( update={ "agent": machine.cashy_agent })
        agents[ machine.cashy_agent ]   = machine_agent( cashy_machine, clock )
        caps[ machine.cashy_agent ]     = { "inspect": False, "implement": True }
        workdirs[ machine.cashy_agent ] = _HERE / "adw_data" / f"{ machine.cashy_agent.replace( '-', '_' )}_bridge" / "workspace"
        workdirs[ machine.cashy_agent ].mkdir( mode=0o700, parents=True, exist_ok=True )
    events: Any = NoEvents()
    if machine.post_office_agents:
        events = machine_post_office_agents( machine, gateway, clock, agents, caps, workdirs )
    if hooks is not None:
        from agent_bridge_worker.adapters.traced import TracingAgent
        from object_trace.factory import default_tracer
        agents = { name: TracingAgent( agent, default_tracer(), name ) for name, agent in agents.items()}
    # Agent and workspace share one name (see the chatgpt-relay note in build_application).
    lane   = frozenset( agents )
    from agent_bridge_worker.senders import DAD_EMAIL_SENDER
    private_senders = { name: DAD_EMAIL_SENDER for name in lane & DAD_PRIVATE_AGENTS }
    policy = ScopedPolicy( caps, lane, private_senders=private_senders )
    return BridgeTaskRun( gateway, policy, StaticWorkspaces( workdirs ), agents, events, clock,
                          worker_id, writes=None, self_contained=lane, claim_next=gateway.claim_next if event_claim else None )


def machine_post_office_agents( machine: Any, gateway: Any, clock: Any, agents: dict, caps: dict, workdirs: dict,
                                kit: Any = None ) -> Any:
    """The post-office agents a machine lane also serves (Sheila on BATI), added to `agents`, `caps` and `workdirs`
    in place. Each is a PostOfficeAgent over this machine's own post office; its Bridge workspace has the agent's
    name and is the card's `write_workdir`, which her executor's jail is already bound to. Her writes are not put
    through the git write session: the sandbox is not a repository, and the jail is what bounds them. Returns the
    event source (the post office's audit trail) for the run's CollectEvents phase."""
    from agent_bridge_worker.adapters.post_office_agent import PostOfficeAgent
    from agent_bridge_worker.policy import scoped_operations
    from agent_bridge_worker.ports import GatewayError
    from agent_bridge_worker.senders import APPROVED_BRIDGE_SENDERS, DAD_EMAIL_SENDER
    from agent_comms.factory import build_post_office
    from agent_comms.models import TaskRequest

    def relay( task, line: str ) -> None:
        try:
            gateway.event( task, "progress", line )
        except GatewayError:
            pass
    kit     = kit or build_post_office( forward_failures_to_mechanic=False )
    events  = None
    for name in machine.post_office_agents:
        private = name in DAD_PRIVATE_AGENTS
        if private and machine.hostname != "dadscomputer":
            raise RuntimeError( f"{ name } is pinned to dadscomputer" )
        sender = DAD_EMAIL_SENDER if private else SENDER
        accepted = frozenset({ sender }) if private else APPROVED_BRIDGE_SENDERS
        offered = scoped_operations( kit.registry, sender )
        card = kit.registry.card( name )
        if card is None or name not in offered:
            raise RuntimeError( f"machine lane: { name } is not a post-office agent that takes Bridge work" )
        timeout = max( float( card.settings.get( "timeout_seconds", 600 )),
                       float( card.settings.get( "write_timeout_seconds", 0 ))) + 60
        agents[ name ]   = PostOfficeAgent( sender, kit.dispatcher, kit.replies, kit.canceller, kit.board, kit.event_log,
                                            TaskRequest, clock, timeout_seconds=timeout, relay=relay, mirror=mirror,
                                            accepted_senders=accepted, wake=kit.launcher.wake )
        caps[ name ]     = offered[ name ]
        workdirs[ name ] = Path( str( card.settings.get( "write_workdir", "" ))).expanduser()
        workdirs[ name ].mkdir( mode=0o700, parents=True, exist_ok=True )
        events = events or agents[ name ]
    return events


def build_watcher( base_url: str, settings_path: Path, run_work: Callable[[], int ], lane: WorkerLane = WorkerLane(),
                   wake_url: str = "") -> Any:
    """The composition root for `--watch`: a cheap probe, the schedule, the waiter."""
    from agent_bridge_worker.adapters.http_gateway import HttpTaskGateway, load_worker_token
    from agent_bridge_worker.adapters.poll_state_file import JsonPollStateFile
    from agent_bridge_worker.live.wake import WAKE_FILE
    from agent_bridge_worker.polling import build_schedule, load_settings
    from agent_bridge_worker.watch import PollLoop

    say      = lambda line: print( f"{ datetime.now():%Y-%m-%d %H:%M:%S} watch: { line }", flush=True )  # noqa: E731
    waiter = SignalWaiter()
    observer = JsonPollStateFile( lane.poll_state_path )
    if lane.pinned and socket.gethostname() == "dadscomputer" and not wake_url:
        from agent_bridge_worker.adapters.machine_poll import GuardedMachinePoll
        observer = GuardedMachinePoll( lane.poll_state_path )
        run_work = observer.protect( run_work )
    if wake_url:
        from agent_bridge_worker.live.wake_watch import WakeWatch
        from agent_bridge_worker.live.websocket_wake import WebSocketWake

        source = WebSocketWake( wake_url, load_worker_token(), say )
        return WakeWatch( source.listen, run_work, waiter, observer, say )

    if lane.pinned:
        probe = HttpTaskGateway( base_url, load_worker_token(), pinned=True )
        if not probe.supports_pins():
            raise RuntimeError( "the gateway does not support worker pins yet (?pinned=); the machine worker will not start, "
                                "because it could be offered tasks meant for another machine" )
    else:
        probe = HttpTaskGateway( base_url, load_worker_token(), skip=lane.skips( configured_workspaces().write_names()))
    if not lane.takes_coding_writes and not lane.pinned and not probe.supports_lanes():
        raise RuntimeError( "the gateway does not support worker lanes yet (?skip=); the express worker will not start, "
                            "because it could claim a coding task it must not run" )
    settings = load_settings( settings_path )
    say( f"settings { settings.model_dump_json()}" )
    now      = lambda: datetime.now().astimezone()  # noqa: E731 -- offset-aware, so the dashboard can count down
    listen_for_wakes( WAKE_FILE, waiter.wake, say )
    return PollLoop( lambda: probe.next() is not None, run_work, build_schedule( settings ),
                     waiter, now, say, observers=[ observer ])


def phases( svc: BridgeTaskRun ) -> list[ tuple[ str, str, Callable[[], Any ]]]:
    return [
        ( "claim_task",        "Take the next queued task's lease, if there is one", svc.claim_task ),
        ( "resolve_agent",     "Check this worker's policy (operation, mode, agent, workspace) and pick the adapter", svc.resolve_agent ),
        ( "resolve_workspace", "Turn the workspace name into a directory on this machine", svc.resolve_workspace ),
        ( "prepare_execution", "Last cancel / lease check before anything runs", svc.prepare_execution ),
        ( "prepare_workspace", "Write tasks only: lock the workspace and record a baseline", svc.prepare_workspace ),
        ( "execute_agent",     "Hand off through the post office and wait, heartbeating", svc.execute_agent ),
        ( "verify_changes",    "Write tasks only: what changed since the baseline, then the configured checks", svc.verify_changes ),
        ( "collect_result",    "Write tasks only: files, diff and checks as one report", svc.collect_result ),
        ( "collect_events",    "Forward the on-machine audit trail (names and times only)", svc.collect_events ),
        ( "publish_result",    "Tell the gateway how it ended", svc.publish_result ),
        ( "finalize_task",     "Report what this run did", svc.finalize_task ),
    ]


def _leave( signum: int, _frame: object ) -> None:
    raise SystemExit( 128 + signum )


def _settled() -> None:
    """The run is over. Its own signal handler would mark it failed when this worker is restarted, hours later."""
    for number in ( signal.SIGTERM, signal.SIGINT ):
        signal.signal( number, _leave )


def one_run( args: argparse.Namespace, cfg: Any, boot: ILifecycleLog ) -> RunReport:
    from object_trace.adw_hooks import AdwRunTrace
    from object_trace.factory import default_tracer

    run      = SessionRunFactory( boot ).create( cfg, args.adw_id )
    os.environ[ "BRIDGE_ADW_ID" ] = run.adw_id            # post-office envelopes carry it, for the live terminal
    log      = ConsoleLifecycleLog( run )
    executor = ManualContextPhaseExecutor( boot )
    svc: BridgeTaskRun | None = None
    task_of  = lambda: svc.task.task_id if svc is not None and svc.task is not None else None  # noqa: E731
    # The trace shares the SSSF run's adw_id, so the inspector joins the two. It only observes (OBJECT_TRACE=off stops it).
    with AdwRunTrace( default_tracer(), "adw_bridge_worker", run.adw_id, task_id_of=task_of ) as hooks:
        try:
            svc = default_tracer().construct( "bridge.worker_app", lambda: ( build_machine_application( args.url, args.worker_id, hooks, event_claim=bool( getattr( args, "task_wake_url", "" ))) if args.lane == "machine"
                                                                            else build_application( args.url, args.worker_id, hooks, WorkerLane( name=args.lane ))),
                                              interface="BridgeTaskRun", label="the worker's composition root",
                                              on_created=lambda trace: hooks.closing(
                                                  lambda reason: trace.succeed( message="worker application closed" )
                                                  if reason == "finished" else trace.fail( reason )))
            for name, description, act in phases( svc ):
                executor.execute( run, ServicePhase( name, description, hooks.phase( name, act, description ), log ))
        except BaseException as error:  # noqa: BLE001 -- the lease expires and the gateway retries; the run log has the traceback
            run.finish( accepted=False, reason=f"{ type( error ).__name__ }: { error }"[ :300 ])
            _settled()
            raise
        finally:
            if svc is not None:
                svc.close()            # a write task's workspace lock, whatever happened
    report = svc.report
    # A failed or refused task is a failed run, as the gateway says. The worker itself did its job, so nothing is raised.
    run.finish( accepted=report.outcome not in ( OutcomeKind.FAILED, OutcomeKind.REFUSED ), reason=( log_summary( report ) or "done" )[ :300 ])
    _settled()
    return report


def log_summary( report: RunReport ) -> str:
    # Mail results may include draft approval tokens. Keep them in the authorized
    # gateway result, out of the worker journal and the ADW finish reason.
    return "private mail result withheld" if report.agent == "dad-email" else report.summary


def describe( report: RunReport ) -> str:
    if report.task_id is None:
        return report.summary or "nothing queued"
    outcome = report.outcome.value if report.outcome else "unknown"
    return f"{ report.task_id } ({ report.agent }): { outcome }, gateway state { report.state or '-' } -- { log_summary( report ) }"


def main( argv: list[ str ] | None = None ) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--url", default=os.environ.get( "BRIDGE_URL", "" ), help="gateway base, ending /api/agent-bridge/v1" )
    parser.add_argument( "--lane", choices=[ "general", "express", "machine" ], default="general",
                         help="express never takes coding writes, so it is always free for diagnostics, Machine Ops and Notes; "
                              "machine takes only the workspaces the gateway pins to this machine (Cashy on R46)" )
    parser.add_argument( "--worker-id", default=None )
    parser.add_argument( "--drain", action="store_true", help=f"keep going until nothing is queued (at most { MAX_DRAIN })" )
    parser.add_argument( "--watch", action="store_true", help="keep checking for work, paced by --poll-settings" )
    parser.add_argument( "--task-wake-url", default=os.environ.get( "BRIDGE_TASK_WAKE_URL", "" ),
                         help="authenticated WebSocket wake URL for Dad's machine worker" )
    parser.add_argument( "--poll-settings", default=str( POLL_SETTINGS ))
    parser.add_argument( "--message-out", default="" )
    parser.add_argument( "--config", default=str( _HERE / "adw_sssf_config" / "sssf.config.yaml" ))
    parser.add_argument( "--adw-id", default=None )
    args = parser.parse_args( argv )
    if not args.url:
        parser.error( "set --url or BRIDGE_URL" )
    if args.task_wake_url and (not args.watch or args.lane != "machine"):
        parser.error( "--task-wake-url requires --watch --lane machine" )
    lane = WorkerLane( name=args.lane )
    args.worker_id = args.worker_id or lane.default_worker_id( socket.gethostname().lower())

    boot: ILifecycleLog = PrintLifecycleLog()
    loader = SssfConfigLoader( boot )
    cfg = loader.load( args.config )
    loader.validate( cfg, REQUIRED_AGENTS )

    if args.watch:
        from agent_bridge_worker.polling import WorkerNotAuthorised

        def drain_and_count() -> int:
            count = 0
            while True:
                reports = drain( args, cfg, boot, MAX_DRAIN )
                for report in reports:
                    print( describe( report ), flush=True )
                count += sum( 1 for report in reports if report.task_id is not None )
                if not args.task_wake_url or reports[-1].task_id is None:
                    return count

        try:
            build_watcher( args.url, Path( args.poll_settings ), drain_and_count, lane, args.task_wake_url ).run()
        except WorkerNotAuthorised as error:
            print( f"stopping: { error } -- check the worker token", flush=True )
            return EXIT_NOT_AUTHORISED
        return 0

    reports = drain( args, cfg, boot, MAX_DRAIN if args.drain else 1 )
    text = "\n".join( describe( report ) for report in reports )
    if args.message_out:
        Path( args.message_out ).write_text( text + "\n" )
    print( text )
    return 0


def drain( args: argparse.Namespace, cfg: Any, boot: ILifecycleLog, limit: int ) -> list[ RunReport ]:
    """Run the ADW up to `limit` times, stopping at the first pass that found nothing."""
    reports: list[ RunReport ] = []
    for _ in range( limit ):
        report = one_run( args, cfg, boot )
        reports.append( report )
        if report.task_id is None:
            break
    return reports


if __name__ == "__main__":
    sys.exit( main())
