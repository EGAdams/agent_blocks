# Supervisor audit, 2026-11-28 (from R46)

**The supervisor system is NOT fixed.** Requests are watched and reported, but nothing carries them forward.
Evidence: ADW `67ae5c96` (`adws/adw_supervisor_inventory.py`, run on SQMC, visible in the Object Debugger).

## Supervisors

| Component | Where | PID / schedule | Dispatches work? | State |
|---|---|---|---|---|
| Gateway RequestWatch + AlertWatch (`agent_bridge/gateway/src/`) | web host | each client call; cron */20 (`bin/watch.php`) | No. Reports only | Runs; deployed files = repo (sha256). Labels idle work "running" |
| Bridge workers (`adws/adw_bridge_worker.py --watch`) | SQMC 27858, express 27855; BATI 1074134; R46 1298313 | poll the queue | Yes: queued tasks only | Working; queue empty |
| Machine Supervisor (`adws/machine_supervisor/`) | SQMC, BATI, R46, DAD | cron */2, no model | Only its own todos and failing checks | Working; heartbeats 65-72 s; SQMC 23/23, BATI 11/11 |
| ADW supervisor (`letta-code/dashboard/monitoring/adw_supervisor.py`) | SQMC 498 | loop | No ("never dispatches") | Working; state 7 s old |
| agent-bridge-supervisor.timer (`agent_bridge_worker/supervisor.py`) | SQMC | timer | Restarts a stalled worker | Timer waiting |
| codex-watchdog | SQMC 505, R46 405 | loop | Kills runaway Codex | Running; not exercised |
| factory-ops-watch | SQMC 511, BATI 554 | 30 s | No | Running; not exercised |
| failure-triage.timer | SQMC | 15 min | Asks owners for a plan | Runs cleanly |
| Post Office (`lancedb_memory/agent_comms`) | all four | per message | Yes, per mailbox | Unread mail in `new`: SQMC post-office 161, scala 74, failure-triage 13 (oldest 738 h) |

No Bridge worker or user services on DAD.

## Root causes

1. **No owner that can act.** After a step ends, the next step belongs to the client ("oauth: ChatGPT"), a chat that
   runs only when someone talks to it. No supervisor reads open requests and dispatches.
2. **False "running".** `RequestPolicy::assess` returned `running` for any open request with past work and no active
   task. 7 of 7 "running" requests had nothing executing, quiet up to 407 h.
3. **No completion rule.** 18 of 23 requests have no deliverables, so only `request_close` ends them.
4. **Alerts go quiet.** The Gateway never mails. 22 of 23 open request alerts were acknowledged; acknowledged
   alerts disappear from the dashboard while the request stays open.
5. **Repairs cannot be made where they are sent.** Codex Writer has `agent_blocks` read-only;
   `agent_blocks_dev` is a stale checkout with no commits and no `RequestWatch.php`. `t_a3414e65f079e6f0e0fb11c8`
   failed BLOCKED at 08:49; `t_a34b29008f43e02accdda017` changed nothing.
6. **DAD Post Office:** `machines.json` gives DAD `peers: []` on purpose, so DAD cannot send. Todos into DAD work.

Not investigated: wrong-parent task linking (the 6 h adoption window limits new cases; old links remain), and
silent queue loss (none seen; not proven absent).

## Changed (local, uncommitted, NOT deployed)

- `agent_bridge/gateway/src/RequestWatch.php` + test: `idle` phase, `next_action` in every open request view.
  Gateway suite on the host in a temp copy: 210 passed, 0 failed (first run 1 failed: my own wrong test edit).
- `adws/adw_supervisor_inventory.py`, `adws/supervisor_audit/` (5 tests), `.gitignore`.
- `adws/machine_supervisor/adapters/mailer.py`: a failed send records what the model answered (111 tests with the above).
- `letta-code/dashboard/js/abstract/remediation-prompt.js` + test: Bridge alerts no longer become
  "re-run the task and add a test" prompts (40 bun tests).

## Acceptance (the 12 tests)

| # | Test | Status |
|---|---|---|
| 1, 10, 11 | pickup, no duplicate, completion evidence | **Live today**: rq_d322bbd4d5a85a98591ecc4f, t_5744117a9be9feabf831bbd7 running at 13 s, resubmit replayed, auto-closed |
| 2 | in Object Debugger | Live today: 67ae5c96 |
| 3 | progress in terminal | Live 11-27 |
| 6 | stall detected | Seen in real request histories; no new drill |
| 7 | recovery | Live drill 11-27 (todo resumed); not for requests |
| 8 | blocker has owner | 16/16 blocked requests name one |
| 4, 5, 9, 12 | next step triggered, failure attention with action, reconnect, restart | **Not proven.** 4 does not exist |

A first test request (rq_f70f7d318aaeecd9fc4c8a2e) was cancelled: my driver sent a malformed task.

## Notifications

One exception mail to EG sent from SQMC, adw `e61bdf14`.

## Next actions

| Owner | Action |
|---|---|
| EG | Approve commit + Gateway and dashboard deploy |
| EG | Choose the continuation owner (recommended: SQMC supervisor, one read-only triage todo per idle request) |
| EG | Gateway mail and re-alert policy; cron to 5 min; `/mcp` Gmail on R46; Dad -> SQMC SSH key if DAD should send |
| Agents | Refresh `agent_blocks_dev`; fix BATI sync port; BATI :8790 tunnel; unread Post Office mail |
