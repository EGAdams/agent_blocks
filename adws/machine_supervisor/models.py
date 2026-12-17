"""Values that cross a boundary in the Machine Supervisor. Data only, no behaviour."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SshTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    host: str
    port: int = 22
    user: str = "adamsl"


class Check(BaseModel):
    """One thing the cron watch looks at. `kind` picks the probe; nothing here runs a model."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    kind: Literal["http", "unit", "tcp", "command", "todos", "held-mail", "adw-log", "stalled-adw", "disk", "heartbeat",
                  "watchdog"]
    target: str = ""                    # http: url | unit: unit name | tcp: host:port | disk: path | heartbeat: machine
                                        # | adw-log: log file in the supervisor's folder (default background.log)
    argv: list[str] = Field(default_factory=list)   # command: exit 0 is healthy
    scope: Literal["user", "system"] = "user"       # unit only
    expect: int = 200                   # http only
    timeout: int = 10
    minutes: int = Field(default=30, ge=1)          # todos, held-mail, heartbeat, stalled-adw: how old is too old
    free_gb: float = Field(default=10.0, ge=0)      # disk only
    threshold: int = Field(default=2, ge=1)         # consecutive failures before the agent is woken
    about: str = ""                     # what it is and what usually fixes it, for the agent


class WatchdogSpec(BaseModel):
    """The Level-3 watchdog's table for one machine (operations/watchdog.py). No model reads it; code acts on it.

    `units` are user units it may restart when systemd reports them failed. A cleanly stopped unit is a person's
    choice and is left alone. `lock_minutes` is how long a supervisor ADW may hold each lock before its holder is
    taken to be hung; a name ending in "-" covers every lock that starts with it (request-...)."""
    model_config = ConfigDict(extra="forbid")
    units: list[str] = Field(default_factory=list)
    watch_minutes: int = Field(default=10, ge=4)        # the cron watch is older than this: run it once here
    max_restarts: int = Field(default=3, ge=1)          # per unit or lock, per window: no restart storms
    window_minutes: int = Field(default=60, ge=10)
    settle_seconds: int = Field(default=15, ge=0)       # between a restart and the look that proves it
    lock_minutes: dict[str, int] = Field(default_factory=lambda: {
        "supervisor": 240, "watch": 30, "mail": 30, "collect": 30, "escalations": 30,
        "followup": 120, "continuation": 120, "request-": 120})


class WatchdogFinding(BaseModel):
    target: str                          # "watch", "unit:<name>", "lock:<name>"
    state: Literal["healthy", "recovered", "recovering", "left_alone", "failed"]
    detail: str = ""


class WatchdogState(BaseModel):
    """What the watchdog keeps between runs: when it acted, per target, so a budget can be counted."""
    last_run: datetime | None = None
    restarts: dict[str, list[datetime]] = Field(default_factory=dict)
    notified: dict[str, str] = Field(default_factory=dict)          # target -> the notification id last held
    stopping: dict[str, int] = Field(default_factory=dict)          # lock target -> the pid sent SIGTERM last run
    findings: list[WatchdogFinding] = Field(default_factory=list)   # of the last run, for the status read


class UnitStatus(BaseModel):
    unit: str
    pid: int = 0
    active: str = "unknown"              # systemd ActiveState
    result: str = ""                     # systemd Result: success, exit-code, signal, start-limit-hit...
    exit_status: int = 0                 # ExecMainStatus
    enabled: str = ""                    # UnitFileState
    loaded: str = "loaded"               # systemd LoadState: "not-found" when no such unit is installed


class LockHolder(BaseModel):
    """Who holds a supervisor lock now, as the holder itself recorded it on taking the lock."""
    name: str
    pid: int
    since: datetime
    command: str = ""                    # the holder's command line, as /proc shows it; "" when it is gone


class Machine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[A-Z0-9]+$")       # BATI, SQMC, R46
    hostname: str
    ssh: SshTarget
    always_on: bool = True              # False: being switched off is normal, not a failure
    python: str                         # interpreter with pydantic, by absolute path (cron and ssh have no PATH)
    repo: str
    cli: Literal["claude", "codex"] = "claude"     # which agent CLI the supervisor runs on, on this machine's login
    claude: str = ""                    # its absolute path, when cli is claude
    codex: str = ""                     # its absolute path, when cli is codex
    peers: list[str] = Field(default_factory=list)  # who is woken next, in order
    collected_by: str = ""             # no route out of here: that machine collects results and echoes over its SSH
    relay_from: list[str] = Field(default_factory=list)  # whose supervisor todos the collector passes on to here
    checks: list[Check] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    watchdog: WatchdogSpec = Field(default_factory=WatchdogSpec)

    @model_validator(mode="after")
    def _names_its_cli(self) -> "Machine":
        if not getattr(self, self.cli):
            raise ValueError(f"{self.name}: cli is {self.cli}, so `{self.cli}` must give its absolute path")
        return self

    @property
    def agent(self) -> str:
        """The supervisor's mailbox name. No underscores: they separate handoff filename fields."""
        return f"supervisor-{self.name.lower()}"


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = "sonnet"
    agent_timeout: int = 900            # one repair attempt
    ask_timeout: int = 300              # one answer to a peer's question
    mail_timeout: int = 180
    followup_timeout: int = 600         # one look at one idle request
    continue_timeout: int = 1200        # one piece of work on one idle request
    cooldown_minutes: int = 360         # after an unresolved incident, before the ladder runs again
    settle_seconds: int = 10            # between an agent finishing and the recheck
    recheck_tries: int = 3
    max_wakes_per_day: int = 8          # a flapping check must not wake a model all day
    mail_retry_minutes: int = 30        # how often held mail is tried again
    todo_batch: int = 3                 # todos one worker run takes
    todo_senders: list[str] = Field(default_factory=lambda: ["chatgpt-bridge", "toyota-bridge", "sydney-bridge",
                                                             "operator"])


class CheckResult(BaseModel):
    check: str
    ok: bool
    detail: str = ""


class AgentReport(BaseModel):
    """What one supervisor says it found and did. Never the test of whether it worked: the recheck is."""
    machine: str
    role: Literal["first", "helper", "todo", "followup", "continue"]
    reached: bool = True                # False: the agent could not be woken at all
    diagnosis: str = ""
    actions: list[str] = Field(default_factory=list)
    believes_fixed: bool = False
    needs: str = ""                     # the outstanding prerequisite
    needs_owner: str = ""               # who can clear it, when known
    cost_usd: float | None = None
    error: str = ""


    def todo_blocker(self) -> str:
        """A usable answer can be read-only. Outstanding prerequisites mean unfinished work."""
        return self.needs.strip() or ("" if self.diagnosis.strip() else "the agent gave no finding")


class Attempt(BaseModel):
    rung: int
    machine: str
    report: AgentReport
    recheck: list[CheckResult]
    fixed: bool
    at: datetime


class Incident(BaseModel):
    id: str
    machine: str                        # the machine whose watch saw it and runs the ladder
    opened_at: datetime
    checks: list[Check]
    failures: list[CheckResult]
    attempts: list[Attempt] = Field(default_factory=list)
    status: Literal["open", "fixed", "unresolved"] = "open"
    drill: bool = False
    closed_at: datetime | None = None


class Mail(BaseModel):
    """No address: each machine sends only to the recipient in its own settings file.

    `notification_id`, when set, is the mail's persistent identity: the outbox holds one copy per id and never
    holds an id again once it was sent, so a crash or a retry cannot turn one notification into two."""
    subject: str
    body: str
    notification_id: str = Field(default="", pattern=r"^[a-z0-9-]{0,64}$")


class MailReceipt(BaseModel):
    sent: bool
    via: str = ""
    detail: str = ""


class Alert(BaseModel):
    title: str
    message: str


class CheckCounter(BaseModel):
    fails: int = 0
    since: datetime | None = None


class Unresolved(BaseModel):
    incident: str
    until: datetime


class WatchState(BaseModel):
    counters: dict[str, CheckCounter] = Field(default_factory=dict)
    unresolved: dict[str, Unresolved] = Field(default_factory=dict)
    wakes: list[datetime] = Field(default_factory=list)     # when the supervisor was woken, last 24 hours
    outbox_tried: datetime | None = None                    # when held mail was last tried


class WatchOutcome(BaseModel):
    results: list[CheckResult]
    incident: str | None = None         # the incident the supervisor was woken for, if any
    lines: list[str] = Field(default_factory=list)


class Ran(BaseModel):
    """One finished child process. A missing program or a timeout is a failed run, not an exception."""
    code: int
    out: str = ""
    err: str = ""

    @property
    def ok(self) -> bool:
        return self.code == 0

    @property
    def said(self) -> str:
        """The most useful short text: stderr if there is any, else stdout, one line."""
        text = (self.err.strip() or self.out.strip()).splitlines()
        return text[-1][:300] if text else f"exit {self.code}"


class SavedPatch(BaseModel):
    repository: str
    revision: str
    branch: str
    workspace: str
    main: str = ""
    check: Literal["applies", "already present", "needs rebase", "check unavailable"] = "check unavailable"


class FollowUp(BaseModel):
    """What one look at one idle request found. Kept per stall: request id + the time of its last progress."""
    request_id: str
    title: str
    checked_at: datetime
    attempts: int = 1
    done: bool = False                  # False: the agent did not answer, so it may be tried once more
    found: str = ""
    next_step: str = ""
    error: str = ""
    patches: list[SavedPatch] = Field(default_factory=list)
    review_owner: str = ""
    provider: str = ""


class FollowUpLedger(BaseModel):
    records: dict[str, FollowUp] = Field(default_factory=dict)
    runs: list[datetime] = Field(default_factory=list)      # agent runs in the last 24 hours
    mailed_on: str = ""                                     # local date of the last daily summary
    model_available_at: datetime | None = None
    model_provider: str = ""


class FollowUpOutcome(BaseModel):
    open: int
    idle: int
    checked: list[str] = Field(default_factory=list)
    mailed: str = ""                    # how the daily summary went; empty when none was due
    state: str = ""                     # outcomes.STATES; empty means the pass ran (completed or no_work)


class ContinuationOutcome(BaseModel):
    idle: int = 0
    blocked: int = 0
    state: str = ""                     # outcomes.STATES; busy when another pass held the lock
    request_id: str = ""                # the one taken up this pass, if any
    note: str = ""


class EscalationMailed(BaseModel):
    progress_at: int                    # the stall it was mailed for: the request's last progress
    at: datetime


class EscalationLedger(BaseModel):
    started: bool = False               # False until the backlog present at first run has been noted, unmailed
    mailed: dict[str, EscalationMailed] = Field(default_factory=dict)       # by request id
    mails: list[datetime] = Field(default_factory=list)                     # sent in the last 24 hours
