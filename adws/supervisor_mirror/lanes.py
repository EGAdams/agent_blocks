"""Which branch of the n8n workflow shows which ADW, and which successes are routine. Data, not code: a new
supervisor ADW without a row still shows, in the Other ADW lane."""
from __future__ import annotations

from pydantic import BaseModel


class Lane(BaseModel):
    key: str
    node: str                           # the node's name on the canvas
    note: str
    adws: tuple[str, ...]


LANES = (
    Lane(key="watch", node="Watch the Checks", adws=("watch", "cron"),
         note="Cron, every 2 minutes, no model. Looks at every check in machines.json and wakes the supervisor."),
    Lane(key="supervise", node="Incident Opened", adws=("supervise",),
         note="The supervisor wakes for one incident: this machine's, then each peer's."),
    Lane(key="watchdog", node="Level-3 Watchdog", adws=("watchdog",),
         note="Every 5 minutes, no model. Failed units, hung supervisor ADWs, a stale watch."),
    Lane(key="todo", node="Todo", adws=("todo",), note="Work given to this machine's supervisor."),
    Lane(key="messages", node="Messages Between Supervisors",
         adws=("receive", "handoff", "talk", "alert", "collect", "outgoing", "mailbox", "agent"),
         note="Handoffs in and out, alerts, and SQMC's collection from Dad's computer."),
    Lane(key="mail", node="Mail to EG", adws=("mail", "escalations"), note="Sent, held or refused."),
    Lane(key="requests", node="Idle Bridge Requests", adws=("followup", "continue"),
         note="SQMC only: looks at idle requests, and works one at a time."),
    Lane(key="routine", node="Routine Runs (30 min)", adws=(),
         note="Counts of the runs that went well and did nothing, and proof that the mirror is alive."),
)
OTHER = Lane(key="other", node="Other ADW", adws=(), note="A supervisor ADW with no lane of its own yet.")

QUIET_STATES = frozenset({"no_work", "busy"})
READS = frozenset({"watch", "cron", "mailbox", "outgoing"})      # a success here only looked
# The success line of these can hold what somebody wrote. n8n gets their state, never their words.
WORDS = frozenset({"talk", "handoff", "todo", "mailbox", "receive"})


def lane_of(adw: str) -> str:
    return next((lane.key for lane in LANES if adw in lane.adws), OTHER.key)


def is_routine(label: str, state: str) -> bool:
    """A success nobody needs to open."""
    adw = label.split(" ")[0]
    return (state in QUIET_STATES or adw in READS or "--status" in label or "--dry-run" in label
            or label.startswith("outgoing"))
