# Supervisor reliability repair, 2026-12-10

The repair record for the Bridge supervisor infrastructure on the four machines (BATI, SQMC, R46, Dad's computer),
the gateway's request supervision, and a new Level-3 watchdog. It covers what was wrong, why earlier repairs did not
hold, what changed, how it was tested, how it was deployed and proven live, how each of the 54 blocked requests was
classified, and how to roll it back. Request `rq_3db6f3a751608072c1522069` tracks it.

The design notes are in `adws/machine_supervisor/DESIGN.md` ("Reliability and the Level-3 watchdog").

## 1. Repair record

Owner of every subtask: Claude Code on Rosemary46, unless a row says otherwise. Evidence is a file, a commit or a
command output named in this document.

| # | Subtask | Status | Acceptance | Evidence | Blocker / next action |
|---|---|---|---|---|---|
| 1 | Inventory and diagnosis | done | every unit, timer, cron line and checkout on the four machines read | section 2 | none |
| 2 | Defects A–I fixed in code | done | one regression test per defect fails before and passes after | section 5 | none |
| 3 | Level-3 watchdog | done, live on all four | restarts a failed unit, stops a hung supervisor ADW, reruns a stale watch, bounded budget | `test_watchdog.py`, section 8 | none |
| 4 | 54 blocked requests classified | done | each request in exactly one class, none closed, resubmitted or deleted | section 7 | EG/ChatGPT decide the "overtaken" class |
| 5 | Dashboard per-supervisor status | done, live | green / yellow / blinking yellow / red-with-white panel on What We're Working On | letta-code `d99431186`, section 8 | none |
| 6 | Regression tests | done | new tests plus every existing suite, nothing weakened | section 6 | none |
| 7 | Deploy | done | the existing deploy ADW and gates; rollback ready | section 8 | Dad's computer is one commit behind (section 8) |
| 8 | Live acceptance, all four machines | done | reversible fault injection, observed recovery | section 8 | anything not observed is listed as unverified |
| 9 | Independent review | done | a separate agent reads the diff for defects | section 9 | none |

## 2. Root causes

What the 2026-12-10 inventory and the gateway's supervision ledger (61 open requests: 54 blocked, 4 idle, 3
waiting) showed, defect by defect:

- **A. Checks counted as progress.** The gateway's `RequestWatch` counted every finished Bridge task against a
  request as progress, and a supervisor `status`, `mailbox`, `machines` or `read` inspection is a task. A request
  that only had its status read for a day looked busy for a day.
- **B. `retryable` was always false.** `Answer.retryable` was hard-coded `False` in `adw.finish`, so a usage
  limit, a lost network or a busy lock read the same as a permanent refusal, and nothing retried.
- **C. Unreachable read as not found.** A mailbox read of a machine that did not answer, and a read of a message
  that does not exist, both came back "not found"; the Bridge agent told ChatGPT the todo did not exist when the
  machine was merely asleep.
- **D. Duplicate assignments after a lost acknowledgement.** When SSH carried a todo but its reply was lost, the
  courier marked the envelope failed and the next attempt queued a *second* todo.
- **E. Inconsistent locks.** The follow-up and the continuation each picked up the same request; lock file
  names were built from raw request ids; a test lock could wipe the real holder's record.
- **F. False success.** Every cron ADW answered `ok` whether it did the work, found nothing, or found another run
  holding the lock. "Supervisor asleep, zero queued todos" was reported while a todo was in flight.
- **G. Recovery was not isolated.** There was nothing that recovered a hung run at all; the only remedy was a
  person restarting a whole unit, which stops every task on it.
- **H. False stall detection.** A running task with a live lease, and work handed to another agent still in
  `new`/`in_process`, were timed against the request's own clock and escalated as stalled.
- **I. The escalation ledger recorded before sending.** A crash between writing "escalated" and sending the mail
  lost the mail forever; a retry could also send it twice. Notification ids were not persistent.

The common root: outcomes were two-valued (ok / not ok) at every layer, and nothing watched the watchers. Level 1
(the cron watch) and Level 2 (the supervisor agents) cannot notice that Level 1 itself stopped, that a supervisor
ADW is hung holding a lock, or that the Bridge worker unit died -- and the supervisor agent's Bash guard forbids
`systemctl restart`, correctly.

## 3. Previous repairs, and why they did not hold

| Commit | What it fixed | Why it was not enough |
|---|---|---|
| 673103c | idle is not running | visibility only; outcomes stayed two-valued |
| 22bb432, 5367af7, 50ac229 | escalation mail, warn at 2 min, escalate at 3 | the ledger still recorded delivery before sending (I) |
| f153056, bd192b9, 5f71147, a4bbb29 | request supervisor and its pause switch | it watched requests, not the supervisors' own machinery |
| 6e65a49 | one failed record per undelivered message | a lost *reply* still produced a second todo (D) |
| 3fde127, 88eb808 | BATI→DAD via SQMC, collecting from DAD | one routing path; no retry semantics (B) |
| 15f573a | a network outage wakes no supervisor | right, but unreachable and not-found still merged (C) |
| 0cf3bec | one read no longer proves two deliverables | reads still counted as progress (A) |
| 3ff7f79, 2fcf239, 72741f6 | watch more SQMC units, deployment-left-failed | detected failed units; nothing restarted them |
| 31e77b1, 564c72b, 79faa28 | todo queued ≠ done, model-free self checks, network retry | each fixed one path, not the shared outcome model |

Each fixed visibility or one path. None changed the shared outcome model, and none added a level that could act
when the supervisors themselves were the thing that broke.

## 4. Architecture, before and after

**Before.** cron (every 2 min) → `adw_machine_watch.py` → wakes a Claude supervisor → SSH handoffs up the ladder
→ mail. Every ADW answered ok/not-ok with `retryable=False`. The gateway counted every task as progress and timed
everything against the request clock. Nothing restarted a dead worker, a hung ADW, or a stopped cron watch.

**After.**

- **Level 1** (unchanged): the cron watch.
- **Level 2** (unchanged role): the supervisor agents.
- **Level 3** (new): `adw_machine_watchdog.py`, a systemd user timer (`machine-watchdog.timer`, every 5 minutes;
  a different scheduler from cron), code with no model and its own lock. Each run:
  - *locks*: a supervisor ADW (`adw_machine_` in its command line) holding a lock past its limit gets SIGTERM,
    then SIGKILL on the next run if the same pid still holds it. The signal reaches what it started (its process
    group when it leads one, as a detached spawn does; otherwise it and its descendants), so its claude or codex
    child is not left running. Nothing else is touched (G). Each limit is at least twice the longest legitimate
    run (a test holds that).
  - *units*: a listed unit systemd reports **failed** is reset, restarted and looked at again. Exit 78 (the
    worker refusing its configuration), a clean stop (inactive) and a unit not installed on that machine are left
    alone and reported.
  - *watch*: a cron watch older than its limit is run once and checked; a missing crontab line is reported with
    the exact line and never edited.
  - one budget per target (`max_restarts` per `window_minutes`): a unit that keeps dying is reported, not
    restarted forever. The budget is saved the moment it is spent, before the action, so a run killed half way
    still counted it. The unit's timeout (1800 s) is above the worst-case run.
  - exception-only mail, through the outbox under a persistent notification id: a failure or a recovery at most
    once per target per state per day; something left alone once, until that target is healthy again.
  - The Chrome relays (`everyday-chrome-relay`, banking sessions) are deliberately **not** in any unit list.
- A new self-probe kind `watchdog` makes the Level-1 watch fail when the Level-3 timer stops, so each level
  watches the other.
- **Outcome states** (`outcomes.py`): completed, running, queued, busy, waiting, no_work, not_found, unreachable,
  retryable_failure, permanent_failure; `retryable` follows from the state (B, C, F).
- **Health colour** (`health.py`): every status read carries `health` (colour, line, reasons), shown per machine on
  the dashboard's What We're Working On (`/api/supervisor-health`).
- **Gateway** (`RequestWatch.php`): supervisor checks are not progress unless a deliverable asked for them (A); a
  live lease is busy up to `busy_max_seconds` (3 h), handed-over work waits on that agent up to
  `waiting_agent_max_seconds` (6 h), both on the gateway's own clock (H).

## 5. Files changed

agent_blocks:

- new: `adws/adw_machine_watchdog.py`, `adws/machine_supervisor/{outcomes.py, health.py}`,
  `machine_supervisor/operations/{locks.py, watchdog.py}`, `machine_supervisor/adapters/watchdog.py`,
  tests `test_reliability_repair.py`, `test_watchdog.py`, `test_health.py`
- changed: `adws/adw_machine_{collect,continue,followup,mail,todo}.py`; `machine_supervisor/{adw.py, interfaces.py,
  kit.py, machines.json, models.py, adapters/self_probes.py, adapters/stores.py}`;
  `machine_supervisor/operations/{collect, continuation, courier, escalation_mail, followup, mailbox, receive,
  todo}.py`; `agent_bridge/gateway/src/RequestWatch.php`; `lancedb_memory/agent_bridge_worker/
  machine_supervisor_agent.py`; their tests

Found live after the first deploy, and fixed (section 8):

- `e0bc0ca`: `adapters/stores.py` (`FileOutbox`): a held mail with a notification id is named
  `{time}_n_{id}.json`, so its age can be read; mails held under the old `n_{id}.json` name are renamed in place
  and keep their identity
- `3602610`: `adapters/self_probes.py` (`StalledAdwProbe`: a run that started before this machine booted was ended
  by the restart, and no longer fails the check); `operations/watch.py` (a handoff left in `handoffs/outbox` for
  over two hours by a run killed mid-carry is filed as undelivered with that reason, never resent); `DESIGN.md`

letta-code (the dashboard):

- `bd911f960`: SQMC's live, uncommitted 2026-12-08 interim priority review, committed so the deploy could pull
- `d99431186`: `monitoring/supervisor_health.py`, `/api/supervisor-health`, `js/abstract/supervisor-health-render.js`,
  `js/boot/supervisor-health.js`, the panel CSS, today's What We're Working On review, and tests
- `ee9207e35`: the five JS failures that kept the dashboard's deploy gate red, fixed at their causes: a reduced-motion
  CSS block from a WIP sync that stopped the deed-review blink, and a test fake missing `querySelectorAll` that the
  controller now needs to keep open details open across a re-render

## 6. Tests

| Defect / scenario | Test |
|---|---|
| A checks not progress | gateway `request reliability A` |
| B retryable from state | `test_b_finish_derives_retryable_from_the_state`, `test_b_an_explicit_state_wins_over_the_data` |
| C unreachable ≠ not found | `test_c_not_found_and_unreachable_are_different_states`; worker `test_an_unreachable_mailbox_is_retryable_and_a_missing_message_is_not` |
| D lost ack, no duplicate | nine `test_d_*`: a lost reply re-carried, a todo whose reply was lost queued once, and counted filed once when it is already running or already done; an unreachable target retryable; an off machine carried once, a timed-out carry twice; a helper still running reported as working, not failed |
| E locks | `test_e_the_followup_passes_over_a_request_the_continuation_holds`, `test_e_request_lock_names_are_safe_file_names`, `test_flock_lock_records_its_holder_and_a_tester_does_not_wipe_it` |
| F distinct states | `test_f_the_todo_worker_says_busy_rather_than_nothing_done`, `test_f_the_collector_says_busy_rather_than_nothing_to_collect` |
| G isolated recovery | `test_g_only_the_hung_holder_is_stopped`, `test_g_real_processes_only_the_hung_supervisor_adw_is_killed` (real processes) |
| H busy vs stalled | gateway `request reliability H` (two) |
| I ledger after send | six `test_i_*`, including a mail not sent while a flush holds the mail lock, and a mail a flush already sent not sent again |
| watchdog | restart and prove, budget, budget refill, exit 78, clean stop, unit not installed (mailed once, not daily), left-alone news again after healthy, stale watch, missing cron line, SIGKILL escalation, second run, probe fails when the timer stops, budget survives a run killed mid-restart, a stop saved before its signal, the child of a hung ADW stopped with it (own group and shared group), lock limits twice the longest run |
| health colour | eight in `test_health.py`; dashboard `supervisor-health.test.js`, `test_supervisor_health.py` |

Results at commit time:

- `machine_supervisor/tests`: 211 passed, 1 skipped (195 before the review fixes); 216 passed, 1 skipped after
  the three live-found fixes (`test_held_mail_with_a_notification_id_has_a_readable_age_...`,
  `test_a_mail_held_under_the_old_name_keeps_its_identity_...`,
  `test_a_run_that_started_before_the_machine_booted_ended_with_it_...`, `test_boot_time_reads_this_machine`,
  `test_a_handoff_left_in_the_outbox_by_a_run_that_ended_is_filed_undelivered_and_never_resent`)
- `agent_bridge_worker/tests`: 409 passed
- gateway `php tests/run_tests.php` on the host: 251 passed
- dashboard JS (`bun test js/tests`): 3136 passed, 0 failed after `ee9207e35`. Dashboard Python: the new tests pass;
  the 5 failures left (`test_http_app_ports` ×3, `test_pipecat_media`, `test_scan_jobs_wiring`) also fail on clean
  `e471eed31` and are not in the deploy gate.

## 7. The 54 blocked requests

Read from the gateway's supervision ledger on 2026-12-10. Nothing here was closed, resubmitted, deleted or marked
complete; task ids and histories are untouched. "Re-check" means read the request's own evidence again now that
the fix is live, not submit it again.

### Blocked by a supervisor defect (re-check once deployed) (12)

| Request | Title | Why |
|---|---|---|
| `rq_8cc16be063ac15f4483a7014` | Fix supervisor follow-through for stalled printing and missing worker handoffs | follow-through on stalled work: D (no duplicate after a lost reply) and F (states) are the missing pieces; re-check with one controlled handoff |
| `rq_0a30b586fba2150a45337d94` | Automatic failure diagnostic emails for Star Trek Bridge agents | failure diagnostic mails: largely built since (failure triage, exception-only supervisor mail, I fixes the ledger); needs one live acceptance |
| `rq_2efbd0b987493fa1bf234914` | Finish Sheila Pi agent on BATI and verify live ADW | 'supervisor reports asleep, zero queued todos' while a todo existed: F (busy vs no_work) and C (mailbox unreachable vs not found) |
| `rq_9687210f337e8999aa7de22d` | Dad Linux server enrollment and hands-free acceptance — supervised | cross-request evidence association: one read proved two deliverables (0cf3bec) and status reads counted as progress (A) |
| `rq_4f92f1e8c6e08fd3221e28c4` | Repair DAD–SQMC Post Office peer routing and prove round-trip delivery | DAD-SQMC routing stalled behind a usage-limit deferral and lost replies: D (courier re-carries the same envelope) and B (retryable) |
| `rq_523301b616ef0c91476b29df` | Verify autonomous Post Office polling and heartbeat visibility | failed on a weekly usage limit and was never retried: B (retryable_failure) |
| `rq_7abc720f9e23f09b1b745efa` | Personal tax project 2020–2025 | 'succeeded' supervisor tasks with no product: F (false success). Needs EG to say where the tax work lives |
| `rq_3db6f3a751608072c1522069` | Supervisor reliability repair — independent audit and regression tests | this repair. Its child task's lease expired (H); evidence is this record |
| `rq_c1e54b8dea0fe94352c8d630` | R46 agent_blocks checkout readiness for Opus | R46 checkout readiness: the todo result was not readable; R46 is now at the repair commit (read it directly) |
| `rq_d59ce7a89bae5a14c565603c` | Install Obsidian desktop on BATI | outcome of a BATI todo unreadable from the Bridge: C (unreachable vs not found) and F; re-read the todo by id |
| `rq_465d4358577625ee6b0a67e4` | BATI disk space audit and safe cleanup | three recovery attempts on supervisor todos with no readable outcome: F and D |
| `rq_a7b698e8ac91ef4b08eb3774` | BofA January and February 2025 n8n statement workflow | n8n execution identity unreadable through supervisor todos (F); EG must still give the BofA personal vs church account mapping |

### Waiting on EG (a decision, a review or hands) (18)

| Request | Title | Why |
|---|---|---|
| `rq_e5da148e7687f3855bd2d93f` | Print the Final PR Deed of Distribution and the Final Affidavit of Identity (511 | documents are drafts; never print drafts |
| `rq_fab34f1d6a771ab57bcfb890` | Print revised one-page Affidavit of Identity and Same Person | print needs EG or staging into the print outbox |
| `rq_10336fe5d287ed742ab19bb2` | Fix Notes deed PDF Print workflow and print two-page review copy | which attachment version, and a real paper check |
| `rq_3a8ba52b02374f5b1280bec2` | Unify hands-free desktop/file operations on BATI, R46, and SQMC | explicit authorization before any new pilot generation |
| `rq_576200553e81ec8b3cbcc038` | Add supervisor as second self-improvement pilot after Sydney | approval gate for a new pilot; EG's decision |
| `rq_2830fa7978db0cc0fe92cb83` | Network-aware worker outage classification and recovery | review and deploy branch commit cf9524c; EG supplies routes |
| `rq_2e74c6bf91af92ad404b4e9e` | Scala autonomous folder creation and pending scan filing | review and deploy branch commit e0b4d3b |
| `rq_b0bf4a3307995bb6ac4e1b92` | Sheila fully operational on BATI: 20-test live acceptance (2026-11-26) | dashboard readiness card waited on SQMC's dirty tree (now committed, bd911f960) and a Sheila RSI profile |
| `rq_c59a849c59e89020990b67e1` | Expose supervisor lifecycle and stalled-task logs in ADW Object Debugger | review and deploy d2, then a live Object Debugger check |
| `rq_902fe2d167257d69c9f417f2` | Dad email family contact aliases | review and deploy branch commit ce7f6e4 |
| `rq_3aa1c46cf88e715611607d41` | Open Chase in Chrome on BATI | widen BATI's desktop URL allowlist to chase.com or not |
| `rq_fc2755f6491183532377a321` | Check current Dad images folder contents | accept the read-only answer already obtained, or build dad-files |
| `rq_cb83df6b408c280ce532c722` | Diagnose Dad Home live image gallery returning JSON | which page EG expects |
| `rq_5d04903c58392c2608349fe6` | Clone Sheila into a financial manager and planning supervisor | Felicia: three EG decisions plus review of 934270b |
| `rq_f333d8fd69a70622c1366e3c` | Restore terminal saver on Dad's physical console | a job on tty1 needs someone at the console |
| `rq_253910f8ba89b89637b491a4` | R46 Bridge, Cashy and desktop control repair (2026-12-05) | gateway host for WebSockets; R46 passwordless sudo for mysql |
| `rq_0c82fddf8be310c0f220db36` | Dad Ubuntu AppArmor and security update audit | privileged aa-status and apt on Dad's computer |
| `rq_037c03fd50ec2b067256b96b` | Enable Cashy on Dad's computer | Dad's administrator must enable sandboxed Chrome; gateway registration |

### Agent or code work with a named owner (15)

| Request | Title | Why |
|---|---|---|
| `rq_b8de73e2636529291425454b` | Fix ADW supervisor coverage for Terminal dashboard deployment | gateway queue inventory beyond the general head is still a code gap; the false 'complete coverage' claim is already fixed |
| `rq_676da2d26121053b04fa1a1f` | Error dialog: Execute agent using Claude Sonnet or optional Opus | Execute-agent acceptance on a real alert |
| `rq_c5102b2bd9f622b8c7fe8bb5` | Dad's Object Debugger: red failed sequence segment and clickable failure detail | record the already-live release through the dad_object_debugger Deployment ADW |
| `rq_f8b5d727be8d46ee9510b1f4` | Dad's Worker Q: readable status colors and queue visibility | Worker Q styling; blocked on 'EG confirms the debugger fix' |
| `rq_7b79cbdd78774988d4b91326` | Live Dad–BATI supervised Post Office test (Nov 28 7 PM) | live Dad-BATI Post Office test needs an authenticated route; re-run after this deploy |
| `rq_ad4ae3e8eb88d59c46a0ebec` | Hands-free email on dad's computer | gateway maintainer must register Dad Email |
| `rq_27fb3054d4c42357e2c9296d` | Cashy: add Chase existing-account navigation | Chase adapter: one failing check in the dev checkout |
| `rq_3a043547591db1bd408641ae` | Verify freezer scan filing machine | 'documents_511/solicitation' is not an approved Scala folder; a config change in storage_targets.json |
| `rq_1adacc323fe81bd8fdcd320d` | Inspect Sheila architecture and memory | pull the two inspect-task outputs and record them; any agent with Bridge read access |
| `rq_c622369f675035c74a05c56e` | Fifth Third today's activity to Mazda | continue the R46 Cashy session: select_account then recent_transactions |
| `rq_82fe7068ec4883b708accb69` | Secure Fifth Third snapshots: River of Life One 6285 and Relationship Money Mark | snapshot-to-Scala handoff still to build |
| `rq_b70187215a272571a5f8208c` | Consolidate terminal deployment into a home-directory shell script | commit the dad-codex script into agent_blocks |
| `rq_5442a608448f72a881f8eb7c` | Cashy on BATI — Bank of America tax records | Cashy on BATI for BofA is not a registered Bridge capability; BATI Cash (EG's personal) must stay separate from Cashy (ROL) |
| `rq_52b1b51e91c8b648ef332ff0` | December 9 Plan for Today — Batty Cash supervised progress | Notes exact-text match failed; Notes maintainer reconciles |
| `rq_4aeef6666ef5e4f0f9a6f575` | Priority: Obsidian memory adapter — Sonnet implementation and acceptance | timed out at 1800 s with no change; re-run with a narrower brief |

### Probably finished or overtaken (EG may close; nothing was closed here) (9)

| Request | Title | Why |
|---|---|---|
| `rq_76c424452f22edfe643e3c60` | BATI Nov 20 Plan for Today: carry over Nov 19 to-dos | a Nov 20 Plan for Today carry-over; the day is past |
| `rq_7f83c61c2b249adfbf5da620` | Nov 21 goal: Verify reading Bati's Plan for Today | a Nov 21 goal; superseded by later Plan for Today reads |
| `rq_e7f95a093cc0deb6a74d886d` | Create and smoke-test Sheila, lightweight Pi agent on BATI | Sheila was created and passed 19/20 live tests on 2026-11-26; superseded by rq_7e402704 |
| `rq_c77075fc167e57757bed31e1` | Cashy: open Fifth Third on Mom's R46 | Cashy read Fifth Third on R46 through the Bridge on 2026-12-01 |
| `rq_7aa188e6ffe4da95675d80c7` | Verify Dad church inbox connection | the read-only diagnosis was delivered (zero messages found); accept as deliverable |
| `rq_3420f5f49d71c2d3e69ba7ff` | Unzip and visually sort Dad's church audio equipment photos | a verified ZIP reached Dad's computer on 2026-12-02 after the truncated one |
| `rq_01c1a38a273f2549859e466b` | Open Fifth Third login on Mom's R46 | Allow is pressed hands-free since 2026-12-05 (c711d39); Fifth Third login reached since |
| `rq_68df10cbbd63728521b4fc4e` | Add Cashy Fifth Third recovery checklist to today's Plan for Today | a Dec 5 Plan for Today checklist; the day is past |
| `rq_c2b79cc0fbea76bfa2b74c00` | Update Dec 5 dashboard Notes with Cashy recovery tasks | a Dec 5 Plan for Today checklist; the day is past |

## 8. Deploy and live acceptance

### Deploys

Every deploy went through `adw_deploy.py` where the machine has a project for it, with its health gate, and the
ADW id and release are in that machine's `~/.local/share/adw_deploy/ledger.jsonl`.

| Target | Commit | How | ADW id / release | Result |
|---|---|---|---|---|
| SQMC agent_blocks | `20b98f6` | `deploy.deploy --project agent_blocks` | `e1c4e051` / `20261210T122245-e1c4e051` | every listed unit restarted, health passed |
| SQMC dashboard | letta-code `ee9207e35` | `deploy.deploy --project dashboard` | `07b8ea74` / `20261210T122318-07b8ea74` | health passed. The live board file differed from git only by Biome wrapping; backed up to `~/working-on-board.js.bak-2026-12-10` first, other dirty files untouched |
| BATI agent_blocks_bati | `20b98f6` | `deploy.deploy --project agent_blocks_bati` | `0ab88f8d` | health passed, `HANDOFF.md` (dirty) kept |
| Gateway `RequestWatch.php` | md5 `4b41a240…` (was `61a574dc…`) | copied with dated backups `src/RequestWatch.php.bak-2026-12-10`, `tests/request_tests.php.bak-2026-12-10` | n/a (the gateway has no deploy ADW project) | host suite 251 passed; `/api/agent-bridge/v1/health` 200 |
| SQMC agent_blocks | `e0bc0ca` | deploy ADW | `b4abb591` / `20261210T123428-b4abb591` | health passed |
| BATI agent_blocks_bati | `e0bc0ca` | deploy ADW | `ef5ed066` | health passed |
| Dad's computer | `e0bc0ca` | `git merge --ff-only --autostash` (no deploy project there); worker restarted | n/a | active. The dirty tree was saved first to `~/agent_blocks_dirty-2026-12-10.patch`; dad-codex was editing the tree during the merge, its six files were stashed and came back cleanly, and its process survived the worker restart |
| R46 | `e0bc0ca`, then `3602610` | the checkout this repair was written in; worker restarted | n/a | active |
| SQMC agent_blocks | `3602610` | deploy ADW | `a2ba9c5f` / `20261210T123954-a2ba9c5f` | health passed |
| BATI agent_blocks_bati | `3602610` | deploy ADW | `8e3a041d` / `20261210T124008-8e3a041d` | health passed, `HANDOFF.md` kept |
| Dad's computer | `3602610` | **not deployed** | — | dad-codex was running a `codex exec` inside `~/agent_blocks` at 17:45Z; no git operation was made under a live agent. Neither fix changes a reading there: its stalled-ADW check and handoff outbox were already clean (green, 8/8) |

### Watchdog installed

`adw_machine_watchdog.py --install` on each machine; every unit in its list was confirmed loaded as a user unit
(none is a Chrome relay or banking unit).

| Machine | Install ADW | First run |
|---|---|---|
| SQMC | `b2e2d560` | 5/5 healthy |
| BATI | `966f571c` | 3/3 healthy |
| Dad's computer | `0bf4697a` | 2/2 healthy |
| R46 | `b8da3505` | healthy |

### Fault injection on every machine (reversible, real adapters)

A drill (`wd_drill.py`, run on each machine with the real `SystemdUserUnits`, `LockFileHolders`, `PosixProcesses`
and `CronWatch`, against a scratch root, a throwaway unit and its own sleeping processes; mail captured, not sent)
ran the same five watchdog runs everywhere. Results on SQMC, BATI, Dad's computer and R46 were identical:

1. a hung request lock past its limit: SIGTERM to its holder, recovered; a holder that ignores SIGTERM: "recovering";
   a bystander process and a busy holder within its limit: untouched; a failed throwaway unit: restarted and proven
   active; a unit that exited 78 (config): left alone and named; a stale watch: rerun, recovered
2. the stubborn holder: SIGKILL
3. the throwaway unit failed again: restarted again
4. and 5. it failed again: "already acted 2 times in 60 min … (no restart storm)", left alone

Seven mails were captured per machine (one per target and state), and every drill cleaned up after itself (no
unit, process or file left behind).

### The installed timer, on a real fault (R46)

1. A failing unit `machine-watchdog-drill.service` (exit 3) was added to R46's watchdog list in `machines.json`.
2. The real timer run `137fd851` at 17:30Z restarted it: "recovered … restarted, now active".
3. It held mail `n_wd-r46-58528d916c-20261210` ("[R46 watchdog] unit:machine-watchdog-drill.service: recovered");
   the watch's flush sent it, and `mail_outbox/sent_ids/` holds the id, so it is never sent twice.
4. Reverted: `machines.json` checked out clean, the unit removed (LoadState `not-found`). The next timer runs read
   `unit:agent-bridge-worker-machine.service healthy`, `watch healthy`.

### Three faults found live, fixed, redeployed

| Found | Cause | Fix | Proof after deploy |
|---|---|---|---|
| R46's held-mail check failed: "held mail with an unreadable name: n_wd-r46-…json" | a mail held under a notification id had no time in its name | `e0bc0ca` | the check passes on R46; the mail was sent once |
| SQMC red: stalled-adw "the supervisor gave up" for seven sssf.db rows still `running` from 2026-12-08 22:49Z–2026-12-09 04:02Z | WSL restarted under them; no process holds them. SQMC's supervisor had called them live worker daemons, which was wrong: today's worker rows close normally | `3602610`: a row started before boot is "ended by the restart", noted and not failing. The rows themselves are not edited | SQMC watch: `ok stalled-adw: 3 run(s) open, none past 20 minutes; … 7 record(s) of runs ended by the restart at 2026-12-10 06:45Z ignored` |
| BATI blinking: "4 handoffs waiting on another machine's supervisor" | four `ask`s to SQMC (created 2026-12-08 22:57Z, 2026-12-09 11:37Z, 14:11Z, 20:31Z) whose carrying runs were killed mid-carry; nothing ever moved them | `3602610`: the watch files an outbox handoff older than two hours as undelivered, with why, and never resends it | BATI cron log: `4 handoff(s) left in the outbox by a run that ended filed as undelivered (not resent): 20261208T225748Z_3ede750f_…, 20261209T113744Z_d6fbae88_…, 20261209T141121Z_6544ff94_…, 20261209T203134Z_b8016397_…`; each is in `handoffs/failed` with its original id and text |

### The panel, read live (`/api/supervisor-health` on SQMC, 2026-12-10 ~17:50Z)

| Machine | Colour | Reason |
|---|---|---|
| BATI | green | every check passing (was blinking yellow for the four orphaned handoffs) |
| SQMC | yellow | wsl-interop failing; the supervisor is working (was red for the reboot-ended runs) |
| R46 | green | every check passing (was yellow after the drill recovery) |
| Dad's computer | green | every check passing |

SQMC's wsl-interop failure is real and not part of this repair: WSL's Windows side is dropping interop calls
("call 2 of 4 hung"). The watch woke SQMC's supervisor as designed; the known remedy is EG running `wsl --shutdown`
on SQMC (see `project-sqmc-wsl-interop`), which no agent does because it would stop everyone's work there.

SQMC's escalation mail path was also seen working: `n_esc-879eb4…` was held and sent at 12:33 by SQMC's clock.

### Not verified live

- A real production unit failing on its own and being restarted by the watchdog (the installed-timer test used a
  throwaway unit; the drills used real adapters on throwaway targets).
- A hung supervisor ADW stopped by the installed timer (proven by the drills' real processes, not in production).
- A todo given over the Bridge to `machine-supervisor`.
- The gateway's 3 h and 6 h escalation ceilings (deliberately long; unit-tested only).
- Dad's computer has `e0bc0ca`, not `3602610` (above).

## 9. Independent review

A separate agent read the whole diff against the brief before deploy. What it found, and what was done:

| # | Finding | Severity | Disposition |
|---|---|---|---|
| 1 | D not closed when the second carry finds the todo already running or done: `TodoPoster` refused anything but `queued` | must | fixed: a reply carrying `filed_as` in queued, running or succeeded is "already filed", ok, with its state; two tests |
| 2 | I not closed: the escalation held the mail in the outbox, then sent it directly, so a flush (watch or watchdog) could send it too | must | fixed: the direct send takes the flush's `mail` lock and sends only while the mail is still held; two tests. A crash between a send and its drop can still repeat it once (at least once, never lost) |
| 3 | Watchdog state saved only at the end; a run killed by its 900 s timeout lost its budget (restart storm) | must | fixed: saved on every spend, stop and notification; timeout 1800 s; two tests |
| 4 | SIGTERM reached only the Python pid; its claude child kept running and a second run could start | should | fixed: the process group when the holder leads one, else it and its descendants; a holder sharing the worker's group is never signalled by group; real-process tests |
| 5 | Lock limits shorter than a legitimate run | should | checked: each limit is ≥ 2× the longest bounded run (followup 3×600 s, continuation 1200+180 s, todo batch 3×900 s); a test now holds it |
| 6 | A unit not installed reads "inactive" and is mailed every day | should | fixed: LoadState read; "not installed" named; left-alone mailed once per episode; two tests. The listed units were checked on each machine at deploy (section 8) |
| 7 | The courier carried twice to a machine that is off; a help handoff carried again while running read as a failed helper | should | fixed: a connect-level failure is carried once; a running helper is reported "still working", not failed; tests |
| 8 | Gateway: a deliverable match can pick a status read; escalation of a busy lease can wait 3 h, handed-over work 6 h | note | kept: deliberate ceilings from the brief's H; both still escalate past them |
| 9 | Nits: the dashboard's first health read blocks one request thread; the watchdog probe is age-only; `held()` briefly takes a free lock; `request-*.lock` files accumulate; `Persistent=true` without `OnCalendar` | nit | `Persistent=true` removed; the probe's description now says it is age-only and the watchdog mails what it cannot fix; the rest are listed in section 10 |

It also confirmed: no authentication or credential change, no Chrome relay or banking unit in any list, pid reuse
guarded (the command line is read again before a signal), zombies handled.

## 10. Remaining limitations

- The watchdog sees a unit as healthy while systemd reports it active. A worker that is alive but hung (holding no
  supervisor lock) is not restarted by it; the gateway's AlertWatch reports its lapsed leases instead.
- The Chrome relays are never restarted by the watchdog, on purpose: a restart would cost the banking session.
- A supervisor is a Claude CLI run. A usage limit or no internet still leaves her unable to act; the state is now
  `retryable_failure` and the ladder moves on, but the work waits for the limit to lift.
- The watchdog does not edit crontabs or unit files other than its own; a missing line is reported with the exact
  line for a person to add.
- An unreachable machine that is not always on (R46, Dad's computer) shows yellow, not red.
- The dashboard's first health read of a machine blocks one request thread (the server is threaded and stays up).
- `LockFileHolders.held()` takes each free lock for an instant to learn it is free; a supervisor ADW starting in that
  instant waits for it. `request-*.lock` files are left on disk after use (empty, harmless).
- A held escalation mail can be sent twice only if the process dies between the send and the outbox drop.
- Dad's computer is on `e0bc0ca`; bring it to `3602610` with `git -C ~/agent_blocks merge --ff-only --autostash`
  only when no dad-codex task is running there (`pgrep -af "codex exec"` empty), then restart its worker.
- An orphaned handoff is filed undelivered after two hours, not resent: whatever it asked is not asked again. That
  is deliberate (its asker is gone), and the record and its reason stay in `handoffs/failed`.
- SQMC's WSL interop drops recur; the check catches them and wakes the supervisor, who cannot fix them herself.

## 11. Rollback

- agent_blocks on any machine: `git -C ~/agent_blocks log --oneline -3`, then on SQMC
  `cd ~/agent_blocks/adws && uv run adw_deploy.py deploy.rollback --project agent_blocks --reason "supervisor repair rollback"`; on BATI, R46 or Dad's
  computer `git -C ~/agent_blocks checkout <previous commit> -- adws lancedb_memory/agent_bridge_worker` (keeps local
  work), then `systemctl --user restart agent-bridge-worker*`.
- The watchdog alone: `systemctl --user disable --now machine-watchdog.timer`. Nothing else depends on it; the
  `watchdog` self-probe will then fail after 20 minutes and say so, which is the intended signal.
- Gateway: restore `src/RequestWatch.php` from the dated backup beside it on the host
  (`RequestWatch.php.bak-2026-12-10`). The new policy keys have defaults, so no config change is needed either way.
- Dashboard: `cd ~/agent_blocks/adws && uv run adw_deploy.py deploy.rollback --project dashboard --reason "supervisor panel rollback"`.
