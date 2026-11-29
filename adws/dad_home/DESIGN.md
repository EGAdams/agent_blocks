# Dad's computer home page

A single-page app on Dad's computer (`dadscomputer`), at `https://dadscomputer.tailb8fc54.ts.net/` once published.
Tailnet only: `tailscale serve`, never Funnel. The app has no sign-in of its own, so it must not be made public.

## Tabs

| Tab | Where it comes from |
|---|---|
| Notes (default) | `FileNoteStore`; speech to text by faster-whisper on that computer, in 30 s pieces |
| Plan for Today | its own list (`plan.json`); not the dashboard's Plan for Today on SQMC |
| Terminal | the existing ADW debugger feed (:8765) and the Debugger's `mountRunSequence`; follows the newest run |
| Worker Q | that computer's own file queues (not the gateway's queue) |
| SSH Connections | `ss`, `who`, `~/.ssh/config` host names |
| PC Monitor | `/proc` and `statvfs` |
| Object Debugger | the existing inspector (:8790), proxied under `/od/` |

## Shape

- `interfaces.py` the jobs; `kit.py` the only composition root.
- Pages are one `IPageSource` each (Strategy). Operations are Commands made of `Step`s (`operations.py`);
  `adw.py` runs any of them as one SSSF run, one phase per step (Template Method).
- `web/server.py` Facade; `AdwSubprocessRunner` stands in for the Command (Proxy); `transcribe.py` is an Adapter.
- Browser: one function per tab in `web/static/app.js`; `TABS` is the only list.

## What is an ADW

Install, publish, every write, every transcription, and every page read on open or Refresh. Automatic refresh and
the Terminal's polling are not, or they would bury the run being watched.

## ADWs (`adws/adw_dad_home_*.py`)

`install`, `publish`, `hello`, `note`, `transcribe`, `plan`, `queue`, `ssh`, `monitor`. Run with
`lancedb_memory/.venv/bin/python` from the repository root.

Data lives in `~/.local/share/dad_home/` (notes, previous copies, plan, failed recordings, venv). Service:
`systemctl --user status dad-home` (loopback :8800).

Tests: `cd adws && uv run --with pydantic python -m unittest dad_home.tests.test_dad_home`.

Rollback: `tailscale serve --https=443 off`, `systemctl --user disable --now dad-home`.

**Worker Q rows** (2026-11-28): a row in "Queued and running" or "Failed (history)" (which also shows why it
failed) opens a white-on-black terminal under it and closes
on a second click. `activity.py` reads that task's lines from the post office's `events.jsonl` through
live_activity's reader; a row with no actions yet shows the task's description (sender, receiver, kind, filtered
text, first 2000 characters). Opening is a run (`adw_dad_home_activity.py`); the 1.5 s polls are not. A queued reply
nobody has read shows as "unread reply".
**A terminal closes only when its row is clicked again** (EG). The queue tab keeps one view for the browser tab's
life and edits rows in place; leaving the tab pauses reading; open rows survive a reload (sessionStorage); a row
whose task leaves the queue stays while open. Double clicks, double taps and the space bar do not close it.
