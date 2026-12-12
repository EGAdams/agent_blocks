# Supervisor reliability follow-up, 2026-12-12

The existing live acceptance request is `rq_a3bc2ec25098a743e86c7550`. The
earlier repair request `rq_3db6f3a751608072c1522069` closed when the Writer
and audit tasks returned. That ledger shows delivery of those results. It
does not establish regression or release acceptance.

## Runtime ownership and observed baseline

| Owner | Responsibility | Runtime evidence |
| --- | --- | --- |
| Gateway queue and lease store | Durable task state, worker claims, lease fencing, idempotency and retry limits | PHP host suite and live Bridge request/result reads |
| Gateway RequestWatch and AlertWatch | Link tasks and evidence to requests, compute waits and stalls, persist and deliver notices | Request histories and live backlog inventory ADW `bf935cf7` |
| Bridge workers | Execute an authorized agent adapter, renew leases, return results, wake via gateway stream when available and otherwise poll | Machine inventory ADW `1aca1b90` and gateway stream tests |
| Post Office and machine handoffs | Correlated request/reply and durable delivery. Machine supervisor handoffs use SSH; each destination owns its inbox | SQMC handoff `20261212T023753Z_31ef3ad3_from_chatgpt-bridge` and controlled mailbox tests |
| Machine Watch and machine supervisor | Two-minute cron checks, todo wakeups, machine repair and rechecks through ADWs | Cron found on all four machines; BATI watch 15/15 |
| Level-3 machine watchdog | Independent systemd user timer, bounded recovery of failed units, stale watch and held supervisor locks | Timer active on all four machines. December 10 controlled R46 timer drill `137fd851` |
| Worker supervisor and dashboard ADW supervisor | SQMC worker-lane polling freshness and recovery. Dashboard ADW coverage and activity reporting | SQMC worker supervisor timer and `adw-supervisor.service` active |
| Request continuation | Claims idle requests and makes bounded progress in a boxed workspace | SQMC continuation source and gateway claim/report/release contract |
| Dashboard and Object Debugger | Project request state and existing supervisor health and activity feeds | Deployed dashboard from the earlier repair; live acceptance of the follow-up requires browser and trace correlation |

The audit observed BATI `3602610` (one pending documentation edit), SQMC
`72f2250` (clean), R46 `72f2250` (one pending edit) and Dad `e0bc0ca`
(52 pending paths). SQMC dashboard was `0116a8cc` with 14 dirty paths. R46's
dashboard checkout was `0116a8cc` and clean. BATI's was `393b100c` with two
dirty paths. These are checkout revisions. Worker PIDs, systemd timers and
the previous release records are available separately from the Git facts.

SQMC reported 29 of 32 checks passing. Its WSL interop probe hung on the
fourth call, a finance-intake run ID `5db57e21` was recorded as running
17 hours after it started, and 57 diagnostic mails were held. Dad reported
7 of 8 checks passing, with a stale Notes ADW `296b8595`. R46 reported 11 of
11. The machine check and a passing watchdog describe different things.
The outstanding stale record and held-mail causes need their own runtime
verification before clearing either red status.

## Follow-up repair

- The earlier Writer task `t_800c1fc0c5f99c2e172d6fbc` changed only the
  development handoff. The underlying continuation change was absent from
  upstream `72f2250`. A report with pending edits or outstanding work now
  leaves the continuation completion flag clear. A pass with no known
  prerequisite releases its request lease for bounded retry. A known
  prerequisite follows an eligible named agent or the request owner, with
  EG named only for an explicit human decision or action.
- SQMC's release todo was refused on scope and still filed under completed.
  The worker had treated a successful provider invocation as completed
  work. It now requires a structured, nonblank finding and honors unmet
  prerequisites. The gateway rejects legacy results that lack correlated
  evidence. A mailbox read is associated by exact todo ID and machine,
  and an explicitly different request cannot supply the result.
- A report of a repair or state change needs a separately run read-only
  probe. An action deliverable declares `acceptance_machine` and
  `acceptance_check` at creation. Submit the matching check name in the
  todo's `acceptance_check`. Reading the completed envelope runs the
  configured unit, HTTP, TCP or disk probe and stores the check and its
  result alongside the exact envelope ID. The gateway compares the
  deliverable, submitted task, handoff and read. A command probe cannot
  qualify. Old action reports lacking a declared criterion remain
  unconfirmed. Existing read-only diagnostics can prove delivery of a
  substantive answer.
- Inbox admission and file movement now use one mailbox lock. Concurrent
  deliveries of the same Bridge task reuse the original envelope. The
  worker restores a claim interrupted before it reached running, and
  keeps a durable transition target if both source and target survived a
  crash. Ambiguous interrupted work remains failed for reconciliation.
  A todo can set `resume_safe: true` when its effect can safely be
  repeated. Quota deferral and explicit quota requeue use that declaration.
- Status distinguishes ready, queued and in-process todos. In-process
  work without an active supervisor appears as awaiting recovery in the
  existing health view. The gateway retains full blocked-request details
  and sends one concise in-band notice per human-owned blocker incident.
  Agent-owned blockers remain visible in the alert board.
- Inventory follows request pagination and classifies the compact rows,
  which contain all active tasks and the latest terminal work. This
  replaces one GET per request and fixes the previous 50-row ceiling.

## Backlog snapshot

ADW `bf935cf7` observed 73 open requests, including 68 blocked and five
with no active follow-up. Thirty-two blocked rows named EG and 15 named
the ChatGPT requester, which records ownership and does not by itself
establish that human intervention is required.

- The visual parity request `rq_b263f3019f512ffcbf228534` was idle with a
  missing deployment and a review result of **NOT READY**. Its existing
  request now names Codex Writer and the exact regression prerequisites.
- Dashboard repair `rq_b3725e7967e0997c14b4f78b` has a prior live Chrome
  validation and deploy ADW `f90f5aca`, with closure evidence still to
  reconcile against all historical tasks. Its state remains open.
- Dashboard accordion work `rq_70ea51ab174e2da435026d47`, Dad email trace
  `rq_086db16a601efbddf76beb6f` and Sheila acceptance
  `rq_7e402704eb114a67726f2b3d` each have a terminal task. Terminal task
  state alone is insufficient to attest the requested outcome.

The raw machine inventory and classification are in the existing SQMC
ADW report at `adws/adw_data/supervisor_audit/20261212T123038Z.json`.

## Reviewed releases and live evidence

| Release | Commit | Deployment ADW | Observed result |
| --- | --- | --- | --- |
| SQMC supervisor and workers | `cf603945d8` | `764a16a2`, release `20261212T075011-764a16a2` | Workers 785285 and 785282 started after release. Independent health read passed 10 checks. |
| BATI supervisor and worker | `cf603945d8` | `26fb3782`, release `20261212T075033-26fb3782` | Machine worker 1167588 started after release. Independent ADW `f09ad520` reported 15 of 15. BATI fast-forwarded over the already-published upstream baseline. Its local HANDOFF edit was restored. |
| PHP gateway policy | `cf603945d8` | `098e3f30`, release `20261212T070343-098e3f30` | Checked in an isolated PHP suite, deployed two source files through the existing staged runner, and independently matched both installed SHA-256 hashes over SSH. Certificate-validated HTTPS health returned 200. Rollback bytes are recorded as `20261212T070343-098e3f30-pre`. |
| SQMC quota parser | `543c259390` | `9291eba9`, release `20261212T083437-9291eba9` | 242 supervisor and inventory tests passed, watch heartbeat fresh. No services needed restarting. |
| BATI quota parser | `543c259390` | `5835f104`, release `20261212T083459-5835f104` | 242 supervisor and inventory tests passed, watch heartbeat fresh. No services needed restarting. |

The first patch passed 838 Python tests plus 13 subtests and the host's
254 PHP tests. Its independent review reproduced all three mailbox
crash windows using disposable mailbox files. An independent readback
verified the running workers and the shared dashboard on SQMC and BATI.
The health view showed four machine rows and the new todo counters.
The supervisor live-activity feeds returned current events.

The two live todo fixtures both reached their mailboxes and were
persistently deferred by the provider's weekly quota. BATI's original
Bridge task is `t_7244203b6ed066605240ef15`. SQMC's is
`t_5ebc741d413941216885181c`. Gateway replay returned the existing
BATI task without starting a second task. The provider announced
December 14 at 3 a.m. Eastern. The parser had ignored the calendar
date and chosen December 13. The reviewed follow-up preserves the
date and normal rollover while retaining the safety margin. The
existing deferrals still hold their earlier timestamps until the
worker tries them again. The terminal success and deliberate rejection
fixtures therefore still need to be read after quota recovery.

A later targeted follow-up makes idempotent replay return the durable
original request ID and link origin. It also emits native Object Inspector
run records for the principal machine ADWs with the ADW ID, Bridge task
ID when known, and the orchestration outcome. The separate SSSF sequence
panel reads a different store and requires separate instrumentation.
Quiet escalation-mail passes continue to use their existing event
sources.

R46 has local Catherine SDK work. Dad's checkout has unrelated live
worker and dashboard changes. A clean-tree release must preserve them.
The December 10 watchdog drills remain the evidence for controlled
unit recovery. This follow-up did not reboot a machine or interrupt a
production unit to create a fault.
