# Failure notices and operational lessons

Built 2026-12-09. Two halves: the gateway tells the caller about a failure, and SQMC's Failure Triage turns the
failure into a lesson in a shared LanceDB table that any authorized agent can read before a similar task.

## Why

Two failures showed the gap. ChatGPT sent the Notes and Machine Supervisor agents natural language. Both take
JSON, so each worker claimed the task minutes later on another machine and refused it. The refusal was only a
failed row on the dashboard. Nobody told ChatGPT, nothing recorded what the right shape was, and the next
conversation did the same thing again.

## 1. Refuse before queueing (`src/PromptContracts.php`)

`CheckPromptContractPhase` is a submit phase. For an agent with a contract, the prompt must be a JSON object with
a string under the agent's operation key. Anything else is answered `422 prompt_contract`, with a message that
names the shape and gives an example. Nothing is queued, so nothing runs and nothing can run twice. The
`idempotency_key` is not stored, so the corrected prompt may reuse it.

The contracts are data: config `prompt_contracts`, defaulting to `PromptContracts::defaults()`.

| agent | key | example |
|---|---|---|
| notes | `notes` | `{"notes": "list"}` |
| machine-supervisor | `supervisor` | `{"supervisor": "status", "machine": "SQMC"}` |
| deploy | `deploy` | `{"deploy": "status", "project": "dashboard"}` |
| browser | `browser` | `{"browser": "open", "url": "https://example.com"}` |
| chatgpt-relay | `relay` | `{"relay": "ask", "message": "..."}` |
| cashy-r46 | `cashy` | `{"cashy": "status", "machine": "R46", "session": "r46-bridge"}` |
| scala-storage | `storage` | `{"storage": "folders", "machine": "BATI"}` |
| android-photos | `android` | `{"android": "list_recent_photos", "count": 15}` |
| bati-desktop | `bati` | `{"bati": "status", "machine": "BATI"}` |
| failure-triage | `triage` | `{"triage": "status"}` |
| agent-improvement | `improvement` | `{"improvement": "status", "cycle_id": "..."}` |

**Rule:** the gateway checks only what every one of those workers checks first. It must never refuse a prompt a
worker would take. Each worker still validates the rest, and a refusal from it arrives as a `task_rejected`
failure (below). An agent with no entry is not checked.

The refusal is also written to the alert store, already settled ("delivered in the submit reply"). It is keyed
by client, agent and a hash of the prompt, so resending the same mistake makes no second record. That record is
what `/monitor/failures` serves as a `prompt_contract` failure.

## 2. Every failed task is a notice for its submitter (`src/AlertWatch.php`)

Before this change, only crashes (`task_crashed`) and printer or scanner jobs (`device_task_failed`) raised an
alert. Now every failed task does:

| kind | when | what it tells the caller |
|---|---|---|
| `task_rejected` | the worker's summary starts "refused by the worker" | nothing ran; correct the prompt to the shape named and submit it once with a new idempotency_key; never resend it unchanged |
| `task_failed` | any other failure | read the result with `get_agent_task_result`, tell EG what failed and why, resubmit only after the cause is fixed |
| `task_crashed`, `device_task_failed` | unchanged | unchanged; these stay until acknowledged, because EG is told |

Each alert carries the task id, agent, operation, workspace, machine (the label of the worker token that
claimed it), worker id, attempts, error, created and failed times, and the recommended action.

**Not polling, and why there is no push.** MCP gives the gateway no channel back into a ChatGPT conversation,
and the shared host runs no WebSocket server. The notice therefore rides the BRIDGE ALERTS block of the owner's
next MCP tool reply, as the existing alerts do. Nothing polls for it: the watch that raises it runs
inside the gateway's own requests (at most once every `refresh_seconds`), the same trigger the existing alerts use. The submitter's own Bridge tools carry it; EG does not have to open the dashboard.

**Delivery is verified.** When the owner reads the failed task's result (`IFailureDelivery::delivered`), its
`task_failed` or `task_rejected` alert is settled ("delivered in the task result") and is not shown again. An
`alert.delivered` audit event records it. One alert exists per task (dedupe key `failed:<task id>`), so a notice
is never shown twice once it has been read. Until then, an unread failure stays an open alert on the dashboard.

**No flood.** The first watch run records `task_failures_since` (meta). Ordinary failures from before that time
are never raised. A task inside a supervised request is left to RequestWatch's `request_blocked`.

## 3. `GET /monitor/failures` (`src/FailureFeed.php`)

This route is read-only and needs the monitor token. Query parameters are `since` (unix seconds; default one week
ago) and `limit` (at most 200). It returns `{failures: [...], complete, since}`. There is one record per failed
task and one per contract refusal, each with these fields:

`kind, task_id (null for prompt_contract), client, agent, operation, workspace, machine, worker_id, attempts,
error, problem, recommended_action, created_at, failed_at, in_request, notice{state, alert_id, ...},
later_success{task_id, completed_at}`

`later_success` is the first later success of the same agent and operation for the same client. It is the
evidence that a corrected request went through. A record never carries a prompt or a result body: a lesson needs
the shape of the mistake, not what was asked of a bank or written in a note.

Migration `013_failure_lookups.sql` adds the two indexes these lookups need.

## 4. Lessons (`adws/failure_triage/`, on SQMC)

Failure Triage's 15-minute pass reads `/monitor/failures` as a second source (`GatewayFailureSource`) beside the
post office's failed envelopes. A Bridge task that both sources saw is counted once. A new `learn` phase writes
one `OperationalLesson` per cluster into LanceDB (`adws/adw_data/failure_triage/lessons/`, table
`operational_lessons`, HashingEmbedder 256 dims). A lesson holds:

- the task and context, and the error
- the root cause
- the corrective action
- the verified outcome
- the lesson and how to prevent a repeat
- agent, machines, clients, task ids, and first and last seen times

Its state is `open`, then `corrected` (a fix was recorded), then `verified`. A lesson becomes verified when a later
success follows for the same caller, or when its cluster closes quietly after the fix. A text field that looks
like it holds a credential is withheld, never stored. See `adws/failure_triage/DESIGN.md`, "Operational lessons".

**Reading lessons from any machine.** The protected Bridge agent `failure-triage` reads lessons with an `inspect`
task:

```
{"triage": "lessons", "agent": "notes", "query": "list my notes", "limit": 5}
{"triage": "lessons", "cluster": "3f2a9c"}
```

## Recovery, end to end

1. ChatGPT sends notes prose. The gateway answers `422 prompt_contract` with the shape. Nothing is queued.
2. The refusal is on record. The next triage pass writes an `open` lesson for `notes` that names the example.
3. ChatGPT, or any agent, reads `{"triage": "lessons", "agent": "notes"}` before trying again.
4. The corrected JSON prompt runs once.
5. The next pass sees `later_success` and marks the lesson `verified`.

## Deploying

Copy `src/PromptContracts.php`, `src/FailureFeed.php`, `src/AlertWatch.php`, `src/Bootstrap.php`,
`src/GatewayApp.php` and `src/Monitor.php`, the migration and the tests to the host. Back up first. Then run
`php bin/migrate.php`, then the host test suite (see DEPLOY.md). On SQMC, pull the repo. The triage timer needs
the monitor token at `~/.config/agent_bridge/monitor_token`; with none, the gateway source is off and the pass
runs as before. Then restart the worker units.

## Verified live, 2026-12-09

These steps ran against the live gateway and SQMC (deploy ADW `b4c24dbc`, commit `0d6b9dc`). Each was sent over
REST with Toyota's token (`toyota-bridge`). ChatGPT's MCP path has not yet carried one of these requests.

| Step | Evidence |
|---|---|
| 1. Refused, with what to do | `"Please list my notes for me"` to `notes` was sent twice. Both times the gateway answered `422 prompt_contract` with the `{"notes": "list"}` example. Nothing was queued. |
| 2. Recorded | `/monitor/failures` held one record for the two refusals. The triage pass opened cluster `4cc07f448b00` (agent `notes`, source `gateway`, count 1) and wrote one row for it in `operational_lessons`. |
| 3. Retrieved | `{"triage": "lessons", "agent": "notes"}` to `failure-triage` succeeded as task `t_d2e18ed06a0b4882ccb22fea`. It returned the open lesson with its cause and fix. |
| 4. Corrected | `{"notes": "list"}` reused the same idempotency key. It ran once as task `t_189864864518519741b18ec7` (201) and succeeded. Resending it returned 200 with the same task id. |
| 5. Resolved | After the next pass, lessons task `t_757edd0c0d2668e864f62d2b` returned the lesson as `verified`, naming `t_189864864518519741b18ec7`. |
| 6. No duplicates | `/alerts` showed no contract alert for `notes`. The cluster count stayed at 1, and the lesson table held one row. |
| 7. Nothing broken | Host PHP suite: 247 passed, before and after. The deploy ADW's checks passed. `deploy.health` (`e643a4dc`) passed 23 of 23 checks. `agent_registry` was unchanged row for row. |
