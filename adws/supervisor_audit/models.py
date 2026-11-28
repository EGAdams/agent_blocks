"""What the audit carries between its phases."""
from __future__ import annotations

from pydantic import BaseModel, Field


class MachineFacts( BaseModel ):
    machine: str
    reachable: bool
    error: str = ""
    facts: dict = Field( default_factory = dict )


class RequestFinding( BaseModel ):
    request_id: str
    title: str
    gateway_phase: str
    actual: str                 # executing | blocked | awaiting_read | step_failed | abandoned | never_started
    owner: str
    next_action: str
    quiet_hours: float
    tasks: int
    can_close_itself: bool      # False: no deliverables, so only a person's request_close ever ends it
