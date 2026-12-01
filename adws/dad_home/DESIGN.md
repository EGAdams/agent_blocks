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

Dad's authenticated Bridge account reaches this store with `submit_agent_task`, agent and workspace
`dad-codex`, operation `implement`. Ask it to run `adws/adw_dad_home_note.py --args JSON` with the
interpreter above. Use `list` or `read` to find the note. To create, use `save` with title and text.
To edit, use `save` with the note ID, the revision from `read` as `expected_revision`, and the fields
to change. To append, use `append` with the note ID, current revision and the exact suffix, including
any leading newline. The dashboard Notes tab reads the same store.

## Current Note

The dashboard links to `/current-note`, a read-only view of note
`20261201-000642-9ef2` (Project Bulletin Board_EG). The page renders escaped
initial HTML and opens one same-origin EventSource to `/dad/api/components`.
The version 1 stream still sends a snapshot on connection and update events
when the selected revision changes. Atomic saves wake Linux inotify.

The browser uses stream events as a signal to refresh the selected note from
`/dad/api/current-note`. The shared monitor kit's fetch runner handles
in-flight deduplication, backoff and last-good data. Its PollScheduler also
checks every five seconds so a failed read or missed signal can recover. The
page keeps its last rendered note on failure, shows connection state, and
renders a successful missing snapshot as unavailable. It updates existing
nodes with `textContent` and restores scroll position after changes.

Dad Home serves the shared modules directly from the read-only snapshot
through exact routes under `/dad/shared/monitor/`. A local compatibility
export supplies the abstract-method dependency omitted from the snapshot.

To select another note, set `DAD_HOME_CURRENT_NOTE_ID` to its ID in a
`dad-home.service` user-unit override, then reload the user units and restart
that service. To activate code updates from the existing checkout, run
`systemctl --user restart dad-home.service`.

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
