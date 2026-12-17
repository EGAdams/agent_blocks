"""Values that cross a boundary in the Supervisor Mirror. Data only, no behaviour."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Outcome = Literal["succeeded", "failed", "unfinished"]
Step = Literal["rung 1", "rung 2", "rung 3", "fixed", "mail", "end"]


class Instance(BaseModel):
    """One machine's own n8n: where it listens, and how to publish the workflow into it."""
    model_config = ConfigDict(extra="forbid")
    machine: str = Field(pattern=r"^[A-Z0-9]+$")
    base: str                           # http://host:5678, reachable only from this machine or the tailnet
    unit: str                           # the systemd user unit that runs it
    node: str                           # absolute path of the node binary that runs it
    cli: str                            # absolute path of n8n's own command
    data: str                           # its .n8n folder
    project: str                        # the n8n project the workflow belongs to
    allow: list[str]                    # the only addresses the webhook answers


class TracedRun(BaseModel):
    """One supervisor ADW run as the Object Trace recorded it."""
    object_id: str
    adw_id: str
    label: str                          # "watch", "supervise <incident>", "todo --work"
    task_id: str | None = None
    created_at: float
    ended_at: float | None = None
    pid: int | None = None
    state: str                          # succeeded, failed, cancelled, running
    line: str = ""                      # its own one-line answer, or the exception that ended it
    error_type: str = ""                # set when an exception ended it
    where: list[str] = Field(default_factory=list)
    outputs: dict = Field(default_factory=dict)
    seq: int = 0                        # the event that ended it; 0 while it is running

    @property
    def adw(self) -> str:
        return self.label.split(" ")[0]


class Rung(BaseModel):
    """One rung of the repair ladder, with where it led."""
    rung: int
    machine: str
    fixed: bool
    diagnosis: str = ""
    needs: str = ""
    actions: int = 0
    still_failing: list[str] = Field(default_factory=list)
    next: Step


class IncidentView(BaseModel):
    id: str
    status: str
    drill: bool = False
    failing: list[str] = Field(default_factory=list)      # "check: detail"
    rungs: list[Rung] = Field(default_factory=list)
    next: Step = "end"


class Beat(BaseModel):
    """One n8n execution: a run worth opening, or half an hour of routine ones."""
    schema_version: int = 1
    machine: str
    lane: str
    title: str
    outcome: Outcome
    adw: str = ""
    adw_id: str = ""
    task_id: str | None = None
    started: str = ""
    ended: str = ""
    seconds: float | None = None
    state: str = ""
    retryable: bool | None = None
    line: str = ""
    error_type: str = ""
    where: list[str] = Field(default_factory=list)
    repeats: int = 0                    # the same failure, this many more times since the last execution for it
    repeat_adw_ids: list[str] = Field(default_factory=list)
    recovered_after: int | None = None  # this success ended a failure seen this many times
    incident: IncidentView | None = None
    routine: dict[str, dict] = Field(default_factory=dict)
    look: list[str] = Field(default_factory=list)         # where to read more, on this machine


class OpenFailure(BaseModel):
    """A failure that has been shown once and is still going on."""
    adw: str
    signature: str
    posted_at: float
    count: int = 1                      # since it began
    unposted: list[str] = Field(default_factory=list)     # adw ids not shown yet


class MirrorState(BaseModel):
    seq: int | None = None              # the last ending event mirrored; None: never run here
    since: float = 0.0                  # runs that began before this are history and are not mirrored
    unfinished: list[str] = Field(default_factory=list)   # runs already shown as never finished
    failures: dict[str, OpenFailure] = Field(default_factory=dict)       # label -> its open failure
    routine: dict[str, dict] = Field(default_factory=dict)
    routine_since: float = 0.0
    last_pass: float = 0.0
    last_ok: float = 0.0                # the last pass that n8n answered
    last_error: str = ""
    posted: int = 0


class PassReport(BaseModel):
    posted: int = 0
    routine: int = 0
    repeats: int = 0
    backlog: bool = False
    error: str = ""
