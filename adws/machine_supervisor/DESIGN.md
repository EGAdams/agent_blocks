# Machine Supervisor

One supervisor per machine (BATI, SQMC, R46, and DAD on Codex: see below). She sleeps. A cron ADW with no model in it looks at the
machine every two minutes and wakes her only when a check has failed enough times in a row.

## The ladder

1. `adw_machine_watch.py` (cron, no model) runs the machine's checks from `machines.json`. A check that
   fails `threshold` times in a row opens an incident and starts `adw_machine_supervise.py`, detached.
2. Rung 1: this machine's supervisor (Claude CLI, headless) diagnoses and repairs. The checks are run
   again by code; her own word that it is fixed is not taken. Fixed: one mail to EG saying what went
   wrong and what was done. No alert.
3. Rung 2: an alert on every machine, and the first peer's supervisor is woken over SSH to help.
4. Rung 3: the same with the second peer.
5. Nobody fixed it: an alert, and a HIGH PRIORITY mail holding a prompt for a more capable agent. The
   check is then left alone for `cooldown_minutes` so the ladder does not run all night.

A check already passing when she wakes is closed as "recovered by itself" with no agent run.
`adw_machine_supervise.py --drill` climbs every rung in look-only mode, tagged `[DRILL]`.

## What the watch looks at, with no model

Two families of check, both plain code, both counted the same way. A model is started only when one of them
keeps failing.

- **The machine's services** (`adapters/probes.py`): `http`, `unit`, `tcp` and `command` checks.
- **The supervisor's own machinery** (`adapters/self_probes.py`, added 2026-11-27). These catch the failures
  that would otherwise leave a machine unwatched:
  - `todos`: a todo that may be worked has waited more than `minutes` in `inbox/new`, counted from its
    `not_before` when it is waiting out a usage limit. Or a todo has sat in `in_process` longer than
    `agent_timeout` plus `minutes`.
  - `held-mail`: the oldest held mail is older than `minutes`. DAD has no such check, because DAD has no route
    out and its mail is always held.
  - `adw-log`: the latest run of any ADW in `background.log` (`todo --work`, `mail --flush`, `supervise`, ...)
    ended in a traceback. The check passes once that ADW's next run ends cleanly.
  - `disk`: less than `free_gb` free under `target`.
  - `heartbeat`: another machine's `watch_state.json` has not been written in `minutes`, which means its cron
    or its Python is broken and nobody is watching it. SQMC watches BATI, R46 and DAD. BATI watches SQMC.
    A machine that is not `always_on` and does not answer over SSH counts as switched off, so the check
    passes.

## Rules enforced in code

- **Bash guard** (`guards/bash_guard.py`, a PreToolUse hook): denies lasting damage whatever the prompt
  says: recursive delete, git push/reset/commit, reboot, `wsl --shutdown`, credential files, disk tools,
  destructive SQL, crontab replace, package installs, `tailscale down`. Look-only mode (drills, answers
  to a peer) also denies every change. It is a deny table, not a sandbox. It fails closed.
- **Mail guard** (`guards/mail_guard.py`): the mailing agent may call one tool, with one recipient (from
  `~/.config/machine_supervisor/settings.json`, never the repo), one exact subject, and a body whose
  SHA-256 matches. Mail counts as sent only when the connector's tool result says so.
- **Wake limit**: `max_wakes_per_day`; after that a mail is held and the check left alone.
- **A network outage wakes nobody** (`adapters/connection.py`, behind `IConnection`): a supervisor is a model
  run and cannot work offline. The watch logs the outage (no internet, or only names failing) and wakes her on the
  first run back online if the check still fails. Nothing is counted against the wake limit.
- **One supervisor at a time** per machine (lock `supervisor`); the watch has its own lock.
- Gmail has no priority field. "High priority" is a subject prefix.
- **Usage limit is a wait, not a failure** (`adapters/usage_limit.py`, behind `IUsageLimit`): when the Claude CLI
  says "You've hit your 5-hour limit · resets 3:50pm (...)", the todo goes back to `inbox/new` with `not_before`
  set to the reset time (plus 5 minutes) and the watch does not start the worker for it before then; after 6 such
  deferrals it is failed. A todo filed as failed for that reason earlier is tried again only when named:
  `adw_machine_todo.py --work --id ID` (any other failure is refused). Added 2026-11-26 after four Sheila todos
  on BATI were filed as failed for good on 2026-11-24/25.
- **An interrupted todo is resumed once** (`interrupted_resumes`, `MAX_RESUMES = 1`): a todo left in
  `in_process` with nobody holding the lock goes back to `new`, and the watch starts the worker for it; a second
  interruption fails it. Its brief says to check what the first attempt already did. Added 2026-11-27.
- **One Bridge task, one todo**: a todo whose `context.bridge_task` matches one this machine already holds from
  the same sender (in any of new, in_process, completed, failed) is not filed again; the reply names the first as
  `filed_as`, and `TodoPoster` reports that id. Added 2026-11-27, so a Bridge task handed out twice cannot run twice.

## A supervisor on Codex (DAD)

A machine's `cli` in `machines.json` is `claude` (the default) or `codex`. DAD (Dad's Ubuntu computer) is `codex`:
the supervisor runs `codex exec` on Dad's ChatGPT login (`adapters/codex_agent.py`, `CodexCli`), not the Claude CLI.
Both satisfy `IAgentCli`; `kit.py` picks one, and the usage-limit reader (`CodexUsageLimit`: "try again at 3:50 PM")
with it. What differs, all enforced in code:

- Every Codex feature that adds a tool beyond the shell is switched off with `--disable` (apps, plugins, browser and
  computer use, images, goals, sub-agents) and web search is off. `code_mode_host` must stay on: Codex calls its
  tools through it, and with it off nothing runs at all.
- The guard is a PreToolUse hook with matcher `*`, and `bash_guard.py` now denies any tool that is not `Bash`
  (apply_patch, `collaboration*`, anything a later Codex adds). The Claude supervisors' matcher is `Bash`, so
  nothing changes for them.
- TTY execution is off (`unified_exec`, `unified_exec_tty`). With it on, `write_stdin` typed into an open `bash`
  and that typing never reached the hook (seen on DAD, 2026-11-27); with it off, stdin is closed.
- Codex blocks on a hook's exit 2 only when stderr carries a reason; with none it logs "Failed" and runs the
  command. The hook command therefore writes a reason when the guard cannot run.
- `--ignore-user-config`, `--ephemeral`, and `--dangerously-bypass-hook-trust` for this one run, so Codex's own
  config never gets a persisted hook trust.
- No OS sandbox: Codex's bubblewrap sandbox fails on DAD (restricted unprivileged user namespaces, bubblewrap not
  installed; both need sudo). That is the Claude supervisors' footing too: a deny table, not a sandbox.
- No Gmail connector: `NoConnectorMailer` (a Null Object) never sends, so DAD's mail is held in its outbox. DAD has
  no peers.
- Codex reports no cost, and has no system-prompt flag, so the rules go first in the prompt.
- Live output (2026-11-28): `codex exec --json` is read line by line and each step (command, output tail, tool call,
  visible message, never reasoning) goes through `IStepSink` into the post office's `events.jsonl`, which the Object
  Debugger already reads. Same secret filter as a post-office worker. 
- Claude supervisors do the same with `--output-format stream-json`: todos, repairs (under the incident id),
  follow-ups (under the request id) and peer questions. The mail agent's one send is not shown.

## Communication (Swarm-Forge's handoffs)

Messages are `agent_comms.models.Envelope` files; a message's state is the folder it sits in:
`handoffs/outbox -> sent | failed`, `handoffs/inbox/new -> in_process -> completed | failed`.
An envelope sits in `handoffs/outbox` only while the run that posted it carries it. One still there after two
hours was orphaned by a run killed mid-carry; the watch files it under `failed` with that reason, and never
resends it (its asker is gone), so the health panel does not show it as waiting on another supervisor.
Between machines an envelope is carried by SSH to `adw_machine_receive.py`, which files it, runs its
handler and prints the reply envelope. Types: `alert`, `help`, `ask`, `mail` (peer supervisors only)
and `todo` (peers and `policy.todo_senders`). `adw_machine_talk.py` is the real-time question one
supervisor asks another during a repair; the answerer is look-only and may not ask onward.

An undelivered handoff is one record per message: a retry raises `undelivered_times` on it instead of adding a
copy (2026-11-28; older copies are left as they are).

Mail falls back: this machine's Gmail connector, then each peer's, then `mail_outbox/`, retried by the
watch every `mail_retry_minutes`.

## The ADWs (each a thin file over `kit.py`, the only composition root)

| ADW | Does | Model |
|---|---|---|
| `adw_machine_watch.py` | cron: look, count, wake | no |
| `adw_machine_cron.py --job N -- cmd` | wrap any other cron job; a non-zero exit is reported like a failed check | no |
| `adw_machine_supervise.py` | the ladder for one incident, or `--drill` | yes |
| `adw_machine_receive.py` | take one handoff on stdin | by type |
| `adw_machine_handoff.py` | send one handoff | no |
| `adw_machine_talk.py` | ask another supervisor now | far side |
| `adw_machine_alert.py` | toast on every machine | no |
| `adw_machine_mail.py` | send or `--flush` held mail | mail agent |
| `adw_machine_mailbox.py` | `machines`, `mailbox`, `read`, `status` for any machine | no |
| `adw_machine_todo.py` | queue a todo, or `--work` the queue | `--work` only |

## The Star Trek Bridge

Bridge agent and workspace `machine-supervisor` (`lancedb_memory/agent_bridge_worker/
machine_supervisor_agent.py`), off until `~/.config/machine_supervisor/bridge_enabled` exists on the
worker's machine. Prompt JSON: `{"supervisor": "machines"|"status"|"mailbox"|"read"}` as `inspect`,
`{"supervisor": "todo", "machine": ..., "text": ...}` as `implement`. A todo task succeeds when the todo is
*queued*, so its result carries `details.handoff` (the `read` that proves it done) and the gateway's
`RequestWatch` keeps a request's deliverable `submitted` until a later `read` finds the todo in `completed`
(met) or `failed` (failed). Before 2026-11-27 a request closed the moment its todo was queued
(rq_0fc36ccf500810416e5ac792). Gateway registry entry, to add
to `bridge.php` and seed with `bin/migrate.php`:

    ['name' => 'machine-supervisor', 'display_name' => 'Machine Supervisors',
     'description' => 'Read the BATI, SQMC and R46 supervisors\' mailboxes and status; give one a todo.',
     'operations' => ['inspect', 'implement'], 'workspaces' => ['machine-supervisor'],
     'write_workspaces' => ['machine-supervisor']]

## Data

`~/.local/share/machine_supervisor/`: `run.log`, `background.log`, `cron.log`, `watch_state.json`,
`incidents/`, `mail_outbox/`, `handoffs/`, `locks/`. `MACHINE_SUPERVISOR_ROOT`, `_MACHINES` and
`_SETTINGS` move the three inputs, for tests and trials.

## Tests

    cd adws && uv run --quiet --with pydantic --with pytest pytest -q machine_supervisor/tests
    cd lancedb_memory && .venv/bin/python -m agent_bridge_worker.tests.test_machine_supervisor_agent

All offline: no model, no SSH, no mail.

## Idle requests (added 2026-11-28, EG approved)

The Gateway only reports. On SQMC, `request-followup.timer` runs `adw_machine_followup.py` every 10 minutes
(`operations/followup.py`): an open request with nothing queued or running and no blocker, quiet for 30 minutes,
gets ONE look-only agent run per stall (`prompts/followup.md`, the same guard posture as answering a peer; at most
3 a pass and 12 a day, 2 attempts). Once a day from 08:00 everything still idle goes to EG in one mail. It never
writes to the Gateway, resends or prints. It reads requests with SQMC's `toyota_client_token`. The ledger is
`followup.json` in the supervisor's folder. The look-only guard is a deny table, not a sandbox.

EG is mailed what has newly **escalated** by its own timer, `escalation-mail.timer`, every minute
(`adw_machine_escalations.py`, `operations/escalation_mail.py`, ledger `escalations.json`), so a mail is never
behind a model check: one mail per pass, a request named again only after it moved, stalled and 6 hours passed, at
most 12 a day. The first run only notes the backlog. If SQMC is off, nothing mails.

## Collecting from a machine with no route out (added 2026-11-28, EG chose this)

DAD has no peers and holds no key to any machine: Codex there is unrestricted and SQMC has passwordless sudo.
`"collected_by": "SQMC"` on DAD's entry means SQMC takes DAD's mail over the SSH it already has.

- On DAD, a finished todo becomes a reply in `handoffs/collect/`, and a handoff addressed to SQMC is held there
  instead of carried (`CollectedCarrier`, a Decorator on `ICarrier`).
- SQMC's watch starts `adw_machine_collect.py` every pass. It runs `adw_machine_outgoing.py` on DAD
  (`list`, `deliver`, `taken`, `refused`). So a result arrives within about two minutes.
- Taken: a reply that answers a handoff SQMC sent to DAD, and an `echo` request (plain code, no model: hostname,
  time, agent, run id). Everything else is refused and set aside in `collect_refused/`. A `todo`, `help`, `ask` or
  `mail` from DAD is never accepted. Widening `ACCEPTED` hands DAD a way to prompt or act on SQMC: ask EG first.
- Relay (2026-11-28, EG asked): `"relay_from": ["BATI"]` on DAD lets BATI's supervisor give it a todo. BATI carries
  it to SQMC (`RelayedCarrier`), SQMC passes it on over its own SSH (`operations/relay.py`), and the collector
  delivers the result back to BATI's mailbox, within about two minutes. Only a `todo`, only from the named
  supervisor, never twice. BATI files only a reply to something it sent. No key is added anywhere; it needs SQMC up.
- Echo: `adw_machine_handoff.py --to SQMC --type echo --text hi --context '{"correlation":"..."}'`.
- If DAD is off, nothing is lost: it is taken on a later pass.
- Not covered: alerts and mail from DAD still stay on DAD.

## Working idle requests (`adw_machine_continue.py`, SQMC, 2026-11-28)

A Bridge request whose last step finished with nothing following used to wait for the chat that opened it. Now the
`request-continue` timer on SQMC takes one up per pass (`operations/continuation.py`):

1. **Claim** it (`POST /requests/{id}/supervise`, the supervisor's own token, listed in the Gateway's
   `request_supervisors`). The Gateway records a recovery attempt, shows phase `recovering` and holds the stall alert
   for the length of the claim. A claim that lapses or is released brings the alert back.
2. **Work** it: a boxed model run with independent Git clones in `~/supervisor_work/<request>/`, branch
   `supervisor/<request>`. New clones keep the source branch's latest 20 commits and use no shared Git objects.
   The home folder in the box holds no Bridge or SSH keys; `/mnt` and `/run` are empty (no
   Windows, printer or services). Changes are committed inside the box and never pushed or deployed.
3. **Assign review**: record each saved revision and check whether its patch applies to the primary checkout's
   current `main` using a private Git index. This check does not run the patch. Record the review owner and the
   result on the original request, even when the work agent failed to answer. On SQMC,
   `lancedb_memory/.venv/bin/python adws/adw_machine_continue.py --reviews` lists the open review assignments
   with exact branches and workspace paths, including earlier commits recorded in supervisor handoffs.
   The owner runs the appropriate tests and records the evidence before release.
4. **Report**: return findings and prerequisites to the request. The continuation cannot close the request.

One request at a time, 12 agent runs a day, 2 per request a day. The network stays open for the model, so services
on the tailnet that need no token are kept out of reach only by `guards/bash_guard.py` (boxed mode) and the rules:
that is not a sandbox. Test interpreter in the box: `~/supervisor_venv` (pytest, pydantic).

The continuation records workspace and provider failures, and its timer reports blocked requests separately
from idle requests waiting for their 24-hour retry budget. The oldest eligible stall goes first. A verified provider quota refusal defers that
provider until its reset without charging a model run. A claim that races with another worker leaves the
next eligible request available for pickup in the same pass.

**Pause it** (EG, 2026-11-28: its "blocked" reports each raised a spoken alert):
`touch ~/.config/machine_supervisor/continuation_paused` on SQMC; remove the file to resume. Do not stop the timer:
the `request-continue` check sees that as a failure and a supervisor starts it again.

**Switch the model on SQMC** with `lancedb_memory/.venv/bin/python adws/adw_machine_continue.py --provider codex`.
Use `--provider status` to check the selection or `--provider default` to return to the machine default (Claude
on SQMC). The next supervisor invocation reads the local setting. Codex uses the existing ChatGPT sign-in.
The continuation's Codex tool profile grants writes inside the request workspace, reads of the required
runtime paths, and no command network access. Gmail still uses its existing connector. A route that reports
a Claude quota reset waits until it is due, with the original messages kept in the outbox.

### Workspace retention on SQMC

The timer checks workspace retention daily, even when the model is on cooldown. The sweep uses an exact Bridge
request read and the same per-request lock as the work and follow-up passes. Closed requests qualify. Open
requests qualify after 24 hours without progress in an inactive phase with no queued or running child task.
Any work tree touched in the last hour stays in place. The timer archives up to four per pass while catching up.
Missing requests and failed reads leave the workspace in place.

SQMC keeps retired trees in a private local Borg 1.4 repository under `~/supervisor_work_archive/borg`,
including private Git objects and untracked files. Borg stores shared data once across requests. Each
`<request>.borg` file records the request's current verified snapshot. The sweep restores the snapshot in
scratch and compares it against the original before retiring the workspace. On a host without an initialized
Borg repository, the sweep uses a verified tar archive. It can also restore existing tar archives. The next
continuation restores archived work if it resumes. `--reviews` lists the archive reference for a
pending review. From `~/agent_blocks`, `lancedb_memory/.venv/bin/python adws/adw_machine_continue.py
--restore-workspace <request-id>` restores it for inspection. This keeps the compressed copy available.
Run `--sweep-workspaces` for an immediate check. Create `~/.config/machine_supervisor/workspace_retention_paused`
to pause scheduled archival, and remove that marker to resume. Existing archives have no automatic expiry.

## Reliability and the Level-3 watchdog (2026-12-10)

The full record, with the defects, the tests and the live evidence, is
`agent_bridge/docs/SUPERVISOR_RELIABILITY_REPAIR_2026-12-10.md`.

**Outcome states** (`outcomes.py`). Every ADW answer carries one of completed, running, queued, busy, waiting,
no_work, not_found, unreachable, retryable_failure or permanent_failure, passed to `adw.finish(..., state=)`.
`retryable` is derived from it (busy, unreachable, retryable_failure) and is never written by hand. A run that found
the lock held answers `busy`, not "nothing to do"; a machine that did not answer is `unreachable`, not `not_found`.

**Delivery.** The courier carries the same envelope again after a lost reply, and the receiving end recognises the
handoff id, so a todo is queued once (`queued`, not refused). The escalation ledger is written only after the mail is
sent or held in the outbox, and the outbox dedupes on a persistent `notification_id`.

**Locks** (`operations/locks.py`). Request locks have safe file names; the follow-up passes over a request the
continuation holds. `FlockLock` writes "pid epoch" into the file it holds, which the watchdog reads.

**Health** (`health.py`). Each status read carries `health`: green, yellow, yellow_blink (a handoff waiting on
another supervisor) or red, the worst one winning, with every reason kept. The dashboard shows it per machine.

**Level 3** (`operations/watchdog.py`, `adw_machine_watchdog.py`, `machine-watchdog.timer` every 5 minutes, a
systemd user timer so it does not share cron's fate). Code, no model, its own lock, state in
`~/.local/share/machine_supervisor/watchdog_state.json`. Per machine, `machines.json` `watchdog` names the units it
may restart, lock limits and the restart budget. It:

- stops a supervisor ADW holding a lock past its limit (SIGTERM, then SIGKILL next run), and nothing else;
- resets and restarts a listed unit systemd reports *failed*, then checks it came up; exit 78 and a clean stop are
  left alone and reported;
- runs a stale cron watch once; reports a missing crontab line with the line, and never edits a crontab;
- spends one budget per target (`max_restarts` per `window_minutes`), then leaves it for a person;
- mails EG only for exceptions: a failure or recovery at most once per target per state per day, something left alone once until that target is healthy again.

The Chrome relays are never in a unit list. The supervisor agent still may not restart units (its Bash guard): the
watchdog is the only thing that does, and only the units listed. The `watchdog` self-probe fails when the timer
has not finished a run in 20 minutes, so Level 1 watches Level 3. Install with `adw_machine_watchdog.py --install`;
read with `--status`.

## Dad machine worker health (2026-12-12)

The active polling service writes a PID-stamped machine poll record. The
cron unit probe and Level-3 watchdog read it. During a drain, successful
task lease renewals from object_trace.db establish liveness. Silence beyond
180 seconds during a task escalates for inspection. The watchdog never
restarts a working task. No task payload is needed.

Two consecutive errors or a poll more than 180 seconds overdue qualify
for recovery. The watchdog acquires the same file lock used around the
entire drain, then rechecks the PID and finding. It saves the budget before
acting and needs a new poll or lease heartbeat before reporting recovery.
Exit 78, hold, clean stops, unknown state, and gateway backoff do not trigger
active recovery. A failed repair appears in watchdog_state.json and run.log
and uses the existing deduplicated outbox. Dad has no outbound alert route.
The guard is for polling mode. Add equivalent liveness evidence before
enabling the staged WebSocket mode.

## Seen in n8n (2026-12-16)

Each machine's n8n shows its supervisor's ADW runs as executions of "Machine Supervisor · <machine>", red when a run
failed or never finished. Read `adws/supervisor_mirror/DESIGN.md`. The same day:

- `adw.start()` installs a crash hook, so an exception nobody caught ends the run in the trace as `failed` with its
  type and place. Before, it stayed `running` for ever (SQMC had about 200 of them).
- `adw_machine_followup.py` and `adw_machine_escalations.py` answer `unreachable` when the Bridge cannot be reached,
  instead of crashing. The escalations ADW is recorded as a run when it has something to say.
- R46's `watchdog` check fails only after 4 watches: the timer needs up to 5 minutes after the computer wakes, and
  the old limit woke a supervisor for nothing.

## BATI's Windows Tailscale (added 2026-12-22)

`checks/bati_windows_tailscale.py`, a `command` check on BATI only. BATI's Windows host is its own tailnet node, and
the dashboard is opened in a Windows browser, so `tailscaled` in WSL says nothing about it. The check prints one line
each for: the Windows client Running, SQMC an online peer from Windows, and the dedicated admin SSH key still opening an
elevated PowerShell with `ForceDaemon` true (unattended mode). It repairs by itself: with the admin channel up
it runs one fixed command (`tailscale set --unattended`, then `tailscale up`; never logout or reinstall), at most once
per 10 minutes, looks again, and mails EG (the configured `email_to`, through `adw_machine_mail.py`, started detached)
that it worked -- or, at most once per six hours, that it could not. The supervisor's own Bash guard still forbids
`ssh`, key files and `tailscale up`, so the model is never the one repairing; a fault the check cannot fix goes up the
usual ladder. Verified live 2026-12-22: unattended mode switched off, the check repaired it in 17 s and the mail was
sent. Cause of the first incident: unattended mode off, so Tailscale shut itself off whenever a client disconnected.
