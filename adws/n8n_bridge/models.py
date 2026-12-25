"""Values that cross the bridge: what n8n asks for, what a run is, what n8n is told.

Pydantic, because each one crosses a boundary (HTTP, SQLite, the supervisor's ledger).
Nothing here carries a document's contents, an amount or a vendor: n8n and the
ledger see ids, phase names, outcomes and counts only.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CORRELATION_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$"

RunStatus = Literal[ "running", "succeeded", "failed" ]
PhaseStatus = Literal[ "running", "success", "fail", "not_run" ]


class ParamSpec( BaseModel ):
    """One argument n8n may give an ADW. `path` values must name a file under the table's inbox."""
    model_config = ConfigDict( extra="forbid" )
    flag:       str
    kind:       Literal[ "path", "text", "block", "int", "choice" ]   # block: text that may span lines
    required:   bool = False
    default:    str | int | None = None
    choices:    list[ str ] = Field( default_factory=list )
    max_length: int = 120


class AdwSpec( BaseModel ):
    """One row of the fixed ADW table: n8n names a row, never a script or a command."""
    model_config = ConfigDict( extra="forbid" )
    name:              str
    script:            str
    python:            str
    cwd:               str
    prompt:            str
    agent:             str
    phases:            list[ str ]
    params:            dict[ str, ParamSpec ]
    content_param:     str | None = None        # file used for deduplication, when the ADW takes one
    result_flag:       str = "--result-out"
    adw_id_flag:       str = "--adw-id"
    timeout_seconds:   int = 3600


class StartRequest( BaseModel ):
    model_config = ConfigDict( extra="forbid" )
    adw:                   str
    correlation_id:        str = Field( pattern=CORRELATION_PATTERN )
    parent_correlation_id: str | None = Field( default=None, pattern=CORRELATION_PATTERN )
    params:                dict[ str, str | int ] = Field( default_factory=dict )
    resume_url:            str | None = None
    n8n_execution_id:      str | None = None
    n8n_workflow_id:       str | None = None


class PhaseState( BaseModel ):
    seq:        int
    name:       str
    status:     PhaseStatus
    started_at: str | None = None
    ended_at:   str | None = None


class ImprovementDemoSummary( BaseModel ):
    """The synthetic demo's lineage, revision checks and verdicts for the n8n report."""
    first_cycle_id:             str
    first_outcome:              Literal[ "activated" ]
    follow_up_cycle_id:         str
    follow_up_outcome:          Literal[ "no_deficiency" ]
    baseline_revision:          str
    activated_revision:         str
    follow_up_baseline_revision: str
    baseline_training_failures: int = Field( ge=0 )
    follow_up_training_failures: int = Field( ge=0 )
    regressions:                 int = Field( ge=0 )
    gates:                       dict[ str, Literal[ "allow", "block", "needs_human" ]]


class FiledWhere( BaseModel ):
    """Where a scan ended up, for the person who must check it. Goes to n8n's result, never to the ledger."""
    machine:     str = ""
    place:       str = ""        # filed, inbox, left_to_mazda, already_handled, dry_run, failed
    folder:      str = ""
    destination: str = ""        # the copy's full path (the original's, when nothing was copied)
    file_name:   str = ""
    original:    str = ""        # the scan as it came off the scanner
    method:      str = ""
    confidence:  float | None = None
    reason:      str = ""


class GateLine( BaseModel ):
    name:   str
    status: str
    detail: str = ""


class ProposalSummary( BaseModel ):
    """What a correction run proposes, for EG to read in n8n before saying yes: keywords and gate results."""
    cycle:     str = ""
    summary:   str = ""
    diff:      str = ""
    tests:     str = ""
    gates:     list[ GateLine ] = Field( default_factory=list )
    filed_as:  str = ""
    filed_in:  str = ""


class RunSummary( BaseModel ):
    """What the ADW's result file may tell n8n: outcomes and counts, no values."""
    accepted:          bool = False
    outcome:           str = ""
    doc_kind:          str = ""
    judgment_calls:    int = 0
    stored_count:      int = 0
    matched_count:     int = 0
    review_pending:    bool = False
    problem_count:     int = 0
    replayed:          bool = False         # the finance journal had already done this work
    mode:              str = ""             # prompt writer: the one OMAPS mode of the drafted prompt
    task_name:         str = ""
    drafted_prompt:    str = ""             # prompt writer only: the one row whose text must reach n8n (never in the ledger)
    open_questions:    list[ str ] = Field( default_factory=list )
    improvement:       ImprovementDemoSummary | None = None
    filed:             FiledWhere | None = None     # n8n only: the ledger never copies it
    proposal:          ProposalSummary | None = None  # n8n only, like `filed`
    cause:             str = ""             # dashboard watch: why it is broken (memory figures, process names)


class RunRecord( BaseModel ):
    correlation_id:        str
    parent_correlation_id: str | None = None
    adw:                   str
    adw_id:                str
    agent:                 str
    content_sha256:        str
    run_dir:               str
    status:                RunStatus = "running"
    pid:                   int | None = None
    exit_code:             int | None = None
    started_at:            float
    ended_at:              float | None = None
    last_update:           float
    last_progress_at:      float
    attempts:              int = 1
    n8n_execution_id:      str | None = None
    n8n_workflow_id:       str | None = None
    resume_url:            str | None = None
    delivered:             int = 0             # how many outbox events n8n has accepted, in order
    delivery_failures:     int = 0
    next_delivery_at:      float = 0.0
    delivery_error:        str | None = None
    phases:                list[ PhaseState ] = Field( default_factory=list )
    summary:               RunSummary | None = None
    error:                 str | None = None   # a short, value-free reason; details stay in run_dir

    @property
    def active( self ) -> bool:
        return self.status == "running"

    def current_phase( self ) -> str | None:
        running = [ p.name for p in self.phases if p.status == "running" ]
        return running[ 0 ] if running else None


class OutboxEvent( BaseModel ):
    """One message for one n8n Wait node; `suffix` is that node's webhook suffix."""
    suffix: str
    body:   dict
