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

## Changed (committed, pushed and deployed after EG approved; see "Deployed")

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
| Agents | ~~Refresh `agent_blocks_dev`~~ (done 2026-12-04, `6f0fd876`: it refreshes itself); fix BATI sync port; BATI :8790 tunnel; unread Post Office mail |

## Deployed, 2026-11-28 about 09:08-09:20 EST

| What | Evidence |
|---|---|
| Gateway `RequestWatch.php` (673103c) | `php -l` ok, sha256 c6e68452...; backup `~/agent_bridge_backups/RequestWatch.php.pre-673103c`; live: 16 blocked, 7 `idle` |
| SQMC `agent_blocks` | deploy ADW `1e64617a`, release 20261128T090935-1e64617a, health passed; later fast-forwarded to 8cbea33 |
| SQMC dashboard (letta-code 2402d02b) | fast-forward, no restart; new text served. Others' uncommitted files untouched |
| `request-followup.timer` on SQMC, every 30 min | 7 idle requests checked look-only; daily summary mail sent via SQMC gmail |

- The legacy `adws/adws/adw_data/sssf.db` had local contents that the pull would have overwritten: backed up to
  `~/backups/agent_blocks-20261128/`, restored after the pull.
- The first check timed out at 300 s; fixed with a bounded brief and a 600 s limit (8cbea33). Later checks took ~30 s.
- The watch check for the timer was deployed before the timer was enabled. SQMC's supervisor woke at 09:12
  (incident 20261128T141203Z-sqmc-c7c69a), enabled it, passed the recheck and mailed EG. A real recovery, caused by
  this deployment's ordering.
- Not deployed to BATI or DAD (mail diagnostic only matters there).
- Idle follow-up covers acceptance test 5 (attention for stuck work). It reports the next step; it does not take it,
  so test 4 is still not met.

## Alert fixes, same day

- **Mail on escalation:** `operations/escalation_mail.py`, run by its own `escalation-mail.timer` (every minute) on SQMC;
  it first rode the 10-minute follow-up timer, which could add 10 minutes or more.
  Verified live: test request rq_ba1ab209 escalated 09:36, mailed 09:37:15 via SQMC gmail, then cancelled.
  The 23 already escalated were noted without mail. Nothing mails if SQMC is off.
- **Stays visible after "Got it":** a marker bottom-right on every tab (letta-code `open-requests-chip.js`), counting
  open requests whose timer is warning or escalated. It cannot be dismissed. Cards behave as before. Verified in
  headless Chrome on SQMC. No dashboard restart (uncommitted Python edited after server start would have gone live).
- **Cron every 20 min:** left as is. AlertWatch also refreshes on any client or worker call, so it only matters when
  nothing is calling. WATCH.md corrected.

## Timers and cleanup, same day

- EG chose warn at 2 min, escalate at 3 (was 5 and 10). Gateway deployed (50ac229), 210/210 on the host.
- Nine old requests checked. None closed: `request_close` is limited to the client that opened it (ChatGPT), and
  `completed` is refused when any linked task failed. Recommended `cancelled` for rq_2efbd0b9, rq_e7f95a09,
  rq_76c42445, rq_7f83c61c, rq_b3725e79. Keep rq_b0bf4a33 and rq_b8de73e2. EG to decide rq_1c9f0afc, rq_6cea62af
  (the freezer scan was never filed under Yard Work).
- Later: EG says the R46 window problem is fixed. Both Nov 26 seed-bag scans (freezer and window scanners) filed on
  BATI in `/home/adamsl/file_cabinet/yard_work/` (ADW 3d9d2517, 89b16149; SHA-256 checked on BATI; 6b251ae added
  `yard_work`). rq_6cea62af can be closed `completed`, rq_1c9f0afc `cancelled`, by ChatGPT.
