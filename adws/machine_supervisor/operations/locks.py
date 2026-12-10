"""The lock names the supervisor's passes share, in one place (defect E of the 2026-12-10 reliability repair).

Each pass keeps its own lock so two runs of the same pass never overlap; that is unchanged. What was missing is
a lock on the thing being worked: the idle follow-up and the continuation each picked idle Gateway requests on
their own, and nothing stopped both from starting a model run on the same request at the same minute. Both now
hold `request_lock(id)` while they touch a request, and pass over one another holds.
"""
from __future__ import annotations

import re

SUPERVISOR = "supervisor"          # repairs and the todo worker: one model run on this machine at a time
WATCH = "watch"
FOLLOWUP = "followup"
CONTINUATION = "continuation"
ESCALATIONS = "escalations"
MAIL = "mail"


def request_lock(request_id: str) -> str:
    """The lock on one Gateway request. Anything that is not a plain id becomes a safe file name."""
    return "request-" + re.sub(r"[^A-Za-z0-9_-]", "_", request_id)[:80]
