"""The Machine Supervisor's only composition root: the one module that names the classes behind the interfaces.

Three environment variables move it, for tests and for a trial beside the real one:
    MACHINE_SUPERVISOR_ROOT      this machine's record   (default ~/.local/share/machine_supervisor)
    MACHINE_SUPERVISOR_MACHINES  the machine table       (default machines.json beside this file)
    MACHINE_SUPERVISOR_SETTINGS  {"email_to": "..."}     (default ~/.config/machine_supervisor/settings.json)
"""
from __future__ import annotations

import os
from pathlib import Path
from shutil import which

from supervisor_audit.adapters import GatewayRequestSource

from .adapters.agent import (AgentDirectory, ClaudeCli, LocalAnswerer, LocalRepairAgent, LocalRequestChecker,
                             LocalTodoAgent)
from .adapters.briefs import FileBriefWriter
from .adapters.carrier import RelayedCarrier, SshCarrier, SshRemoteAdw
from .adapters.collection import (CollectedCarrier, FileOutgoingBox, HeldResults, NoResults, SshCollectionPoint)
from .adapters.catalog import JsonMachineCatalog
from .adapters.handoffs import FileHandoffBoxes
from .adapters.codex_agent import CodexCli
from .adapters.continuation import (BoxedContinuationAgent, Bubblewrap, CloneWorkspace, GatewayRequestDesk)
from .adapters.workspace_archive import WorkspaceArchive
from .adapters.connection import SocketConnection
from .adapters.live import PostOfficeSteps
from .adapters.mailer import ChainMailer, GmailConnectorMailer, NoConnectorMailer, QuotaAwareMailer, peer_mailers
from .adapters.probes import CommandProbe, HttpProbe, ProbeRegistry, TcpProbe, UnitProbe
from .adapters.runtime import child_env
from .adapters.self_probes import (AdwLogProbe, DiskProbe, StalledAdwProbe, HeartbeatProbe, HeldMailProbe, TodoAgeProbe,
                                  WatchdogProbe)
from .adapters.bridge_health import BridgeHealth, MonitoredUnitProbe
from .adapters.watchdog import CronWatch, FileWatchdogState, LockFileHolders, PosixProcesses, SystemdUserUnits
from .adapters.stores import (DetachedNudge, DetachedWaker, FileEscalationLedger, FileFollowUpLedger, FileIncidentStore, FileOutbox,
                              FileRunLog, FileWatchState, FlockLock, SystemClock)
from .adapters.toast import PowerShellToast
from .adapters.usage_limit import ClaudeUsageLimit, CodexUsageLimit
from .operations.alerting import AllMachinesAlerter
from .operations.collect import Collector
from .operations.continuation import Continuation
from .operations.workspace_retention import WorkspaceRetention
from .operations.courier import Courier
from .operations.escalate import Escalation
from .operations.escalation_mail import EscalationMail
from .operations.followup import IdleFollowUp
from .operations.handlers import AlertHandler, AskHandler, EchoHandler, HelpHandler, MailHandler
from .operations.mailbox import Mailboxes
from .operations.receive import Receiver
from .operations.relay import Relay
from .operations.todo import TodoPoster, TodoWorker
from .operations.watch import Watch
from .operations.watchdog import Watchdog

_PACKAGE = Path(__file__).resolve().parent
_ADWS = _PACKAGE.parent


class Kit:
    def __init__(self, me: str | None = None) -> None:
        root = Path(os.environ.get("MACHINE_SUPERVISOR_ROOT") or Path.home() / ".local/share/machine_supervisor")
        table = Path(os.environ.get("MACHINE_SUPERVISOR_MACHINES") or _PACKAGE / "machines.json")
        settings = Path(os.environ.get("MACHINE_SUPERVISOR_SETTINGS")
                        or Path.home() / ".config/machine_supervisor/settings.json")
        self.provider_file = settings.with_name("agent_provider")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.root = root
        self.catalog = JsonMachineCatalog(table, me)
        machine, policy = self.catalog.me(), self.catalog.policy()
        self.clock = SystemClock()
        self.log = FileRunLog(root / "run.log")
        self.lock = FlockLock(root / "locks")
        self.state = FileWatchState(root / "watch_state.json")
        self.incidents = FileIncidentStore(root / "incidents")
        self.outbox = FileOutbox(root / "mail_outbox")
        self.boxes = FileHandoffBoxes(root / "handoffs")
        units = SystemdUserUnits()
        bridge = BridgeHealth(_ADWS / "adw_data/object_trace.db") if machine.hostname == "dadscomputer" else None
        probe = MonitoredUnitProbe(UnitProbe(), units, bridge, self.clock) if bridge else UnitProbe()
        self.probe = (ProbeRegistry().register("http", HttpProbe()).register("tcp", TcpProbe())
                      .register("unit", probe).register("command", CommandProbe())
                      # the supervisor's own machinery: no model until one of these keeps failing
                      .register("todos", TodoAgeProbe(self.boxes, self.clock, policy.agent_timeout))
                      .register("held-mail", HeldMailProbe(self.outbox, self.clock))
                      .register("adw-log", AdwLogProbe(root))
                      .register("stalled-adw", StalledAdwProbe(Path(machine.repo) / "adws/adw_data/sssf.db", self.clock)).register("disk", DiskProbe())
                      .register("heartbeat", HeartbeatProbe(self.catalog))
                      .register("watchdog", WatchdogProbe(root / "watchdog_state.json", self.clock)))

        self.remote = SshRemoteAdw(machine)
        self.outgoing = FileOutgoingBox(root / "handoffs")
        carrier = CollectedCarrier(RelayedCarrier(SshCarrier(self.remote), self.catalog), machine, self.outgoing, self.clock)
        self.courier = Courier(self.catalog, self.boxes, carrier, self.clock)

        briefs = FileBriefWriter(self.catalog, _PACKAGE / "prompts")
        guard = _PACKAGE / "guards" / "bash_guard.py"
        try:
            override = self.provider_file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            override = ""
        self.agent_provider = override if override in ("claude", "codex") else machine.cli
        codex = self.agent_provider == "codex"
        binary = machine.codex or which("codex", path=child_env()["PATH"]) or str(Path.home() / ".local/bin/codex")
        model_machine = machine.model_copy(update={"codex": binary}) if codex else machine
        self.steps = PostOfficeSteps(Path(os.environ.get("AGENT_POST_OFFICE_ROOT") or _ADWS / "adw_data" / "post_office")
                                     / "events.jsonl", machine.agent)
        cli = CodexCli(model_machine, policy, guard, self.steps) if codex else ClaudeCli(machine, policy, guard, self.steps)
        usage_limit = CodexUsageLimit() if codex else ClaudeUsageLimit()
        local = LocalRepairAgent(cli, briefs)
        self.agents = AgentDirectory(machine, local, self.courier, policy)

        self.toast = PowerShellToast()
        self.alerter = AllMachinesAlerter(self.catalog, self.toast, self.courier)
        cooldowns = root / "mail_cooldowns"
        self.gmail = (NoConnectorMailer(machine) if not machine.claude else
                      QuotaAwareMailer(GmailConnectorMailer(machine, policy, settings, _PACKAGE / "guards" / "mail_guard.py"),
                                       cooldowns / machine.name, self.clock, f"{machine.name} gmail"))
        self.mailer = ChainMailer([self.gmail, *peer_mailers(self.catalog, self.courier, cooldowns, self.clock)], self.outbox)

        env, background = child_env(), root / "background.log"
        script = lambda name: str(_ADWS / name)                                   # noqa: E731
        work_todos = DetachedNudge([machine.python, script("adw_machine_todo.py"), "--work"], background, env)
        flush_mail = DetachedNudge([machine.python, script("adw_machine_mail.py"), "--flush"], background, env)
        waker = DetachedWaker(machine.python, _ADWS / "adw_machine_supervise.py", background, env)

        self.receiver = Receiver(self.catalog, self.boxes, {
            "alert": AlertHandler(self.toast), "help": HelpHandler(local, self.incidents),
            "ask": AskHandler(LocalAnswerer(cli, briefs, policy)), "mail": MailHandler(self.gmail),
            "echo": EchoHandler(machine.hostname, machine.agent, self.clock),
        }, work_todos, self.clock, self.log, Relay(self.catalog, self.boxes, carrier, self.clock, self.log))
        self.todo_poster = TodoPoster(self.catalog, self.courier)
        self.todo_worker = TodoWorker(self.catalog, self.boxes, LocalTodoAgent(cli, briefs), self.lock, self.log,
                                      usage_limit, self.clock,
                                      HeldResults(machine, self.outgoing, self.clock) if machine.collected_by
                                      else NoResults())
        self.collector = Collector(self.catalog, SshCollectionPoint(self.remote), self.boxes, self.receiver,
                                   self.lock, self.log)
        collect = DetachedNudge([machine.python, script("adw_machine_collect.py")], background, env)
        self.watch = Watch(self.catalog, self.probe, self.state, self.incidents, self.lock, self.clock, waker,
                           self.outbox, flush_mail, work_todos, self.boxes, self.log, collect, SocketConnection())
        self.escalation = Escalation(self.catalog, self.probe, self.incidents, self.agents, self.alerter, self.mailer,
                                     self.state, self.lock, self.clock, self.log)
        # The Gateway is read with a client token (a client sees every request over REST); only SQMC runs this.
        token = Path(os.environ.get("MACHINE_SUPERVISOR_GATEWAY_TOKEN")
                     or Path.home() / ".config/agent_bridge/toyota_client_token")
        requests = GatewayRequestSource("https://bridge.americansjewelry.com/api/agent-bridge/v1", token)
        self.escalation_mail = EscalationMail(requests, FileEscalationLedger(root / "escalations.json"), self.mailer,
                                              self.lock, self.clock, self.log, self.outbox)
        self.followup = IdleFollowUp(
            requests,
            LocalRequestChecker(cli, briefs, machine, policy), FileFollowUpLedger(root / "followup.json"),
            self.mailer, self.lock, self.clock, self.log)
        # Working idle requests: Claude machines only, and only with the supervisor's own Gateway token.
        home = Path.home()
        work = home / "supervisor_work"
        self.workspace_archive = WorkspaceArchive(work, home / "supervisor_work_archive")
        self.workspace_retention = WorkspaceRetention(requests, self.workspace_archive, root / "workspace_sweep",
                                                      self.lock, self.clock, self.log)
        self.workspace_retention_paused = home / ".config/machine_supervisor/workspace_retention_paused"
        box = Bubblewrap(home, [_ADWS / "machine_supervisor" / "guards", home / "agent_blocks/lancedb_memory/.venv",
                                home / "supervisor_venv",     # pytest and pydantic for the agent's own tests
                                home / ".local/share/uv", home / ".bun"],
                         [home / ".claude", home / ".claude.json"])
        def boxed(folder):
            if codex:
                return CodexCli(model_machine, policy, guard, self.steps, folder=folder)
            return ClaudeCli(machine, policy, guard, self.steps, box, folder)

        desk_token = Path(os.environ.get("MACHINE_SUPERVISOR_DESK_TOKEN")
                          or home / ".config/agent_bridge/request_supervisor_token")
        self.request_desk = GatewayRequestDesk("https://bridge.americansjewelry.com/api/agent-bridge/v1", desk_token)
        self.continuation = Continuation(
            requests, self.request_desk,
            CloneWorkspace(work, [Path(machine.repo), home / "letta-code"], box, machine, self.workspace_archive),
            BoxedContinuationAgent(boxed, briefs, machine, policy.continue_timeout),
            FileFollowUpLedger(root / "continuation.json"), self.lock, self.clock, self.log, policy.continue_timeout,
            paused=(home / ".config/machine_supervisor/continuation_paused").exists,
            usage_limit=usage_limit, usage_provider=self.agent_provider)
        # Level 3: code only, on a systemd timer, watching the cron watch, the locks and the worker units.
        watch_argv = [machine.python, script("adw_machine_watch.py"), "--json"]
        self.cron_line = f"*/2 * * * * {machine.python} {script('adw_machine_watch.py')} >> {root / 'cron.log'} 2>&1"
        self.watchdog = Watchdog(machine, units, LockFileHolders(root / "locks"), PosixProcesses(),
                                 FileWatchdogState(root / "watchdog_state.json"),
                                 CronWatch(root / "watch_state.json", watch_argv), self.outbox, flush_mail,
                                 self.lock, self.clock, self.log, self.cron_line,
                                 bridge=bridge)
        self.mailboxes = Mailboxes(self.catalog, self.boxes, self.remote, self.probe, self.state, self.lock,
                                   self.outbox, self.clock, FileWatchdogState(root / "watchdog_state.json"))
