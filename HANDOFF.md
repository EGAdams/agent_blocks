# Agent Assignments Letta OAuth recovery — 2026-12-19 UTC

- Renewed the live `chatgpt-plus-pro` credential through the Letta provider
  API on BATI. The replacement came from BATI's Codex login. Verified the
  account ID and email matched the expired provider and the ChatGPT usage
  probe accepted the replacement. Letta readback matched the update.
- The SQMC dashboard reports the Letta provider valid and the tab up. Chrome
  rendered all 21 Agent Assignments rows with no Letta expiry warning. The
  dashboard host's separate W11 Codex login still reports expired.

# Dad Bridge recovery — 2026-12-12 UTC

- On dadscomputer, PID 6091 started at 18:11. Chrome and i3 installed at
  21:33, and the worker completed work at 21:55. Shiori was added to the
  machine table and private sender routing at 21:58. Starting at 22:02,
  old in-memory routing rejected Shiori while loading the new table before
  a claim. All pinned tasks stalled. The 900-second error delay and the
  active-only local check concealed the failure. A fresh authenticated
  preflight loaded all seven local handlers and found the original close
  task. No gateway credential or permission change.
- Restarted the idle machine worker. Original Codex, Email and Computer jobs
  all completed with one attempt each. The three queue alerts cleared.
  Three follow-up read-only checks succeeded. Gateway states, local trace
  events and lease beats match. Evidence is in
  ~/.local/share/machine_supervisor/incidents/dad-bridge-20261212/.
- Chrome recorded Normal exit. Live and saved bounds were 584 × 446 at
  (28,17). Launch and i3 setup hashes stayed unchanged. tty1 is active in
  KD_TEXT with Bash 6466. The recovery tmux client and shell remain on tty2.
  DRM says On, while fb0/blank reads 4. EG should confirm the physical
  screen. Leave Chrome closed. The queued mail is a draft. Never resend it.
- Deployed guarded polling and lease checks to the existing cron watch,
  status agent and Level-3 watchdog. Three watchdog restarts per hour
  maximum. The local systemd drop-in 50-dad-recovery.conf limits crash
  loops. Alerts remain local on Dad. Existing approval details in older
  worker logs must remain private. New mail summaries are withheld locally.
  Idle timer fallback and local wake both exercised. Remote instant wake
  was not observed on the first two checks. WebSocket mode remains off.
- Worker and machine supervisor suites passed 639, skipped 1. No security
  settings changed. Two pre-boot Notes records (296b8595 and f39f0105)
  still count as stalled until they age out. No live Notes process found.
  Original local modifications retained. No commit, push or reboot.

# Dad Codex WebSocket delivery — 2026-12-10 UTC, staged locally

- Dad Codex shares the pinned machine lane. The current live path is PHP's
  monitor NDJSON stream to SQMC, an SSH wake-file write to Dad, and the
  worker's timer fallback. The shared PHP host cannot upgrade to WebSocket.
- Staged the worker's opt-in WebSocket mode, a loopback WebSocket relay, a
  bearer-authenticated Dad-scoped PHP wake stream, and an atomic claim-next
  endpoint. Migration 014 adds recoverable unconfirmed leases and durable
  claim receipts. Reconnects drain queued tasks. Liveness frames make no
  worker queue requests. The existing Dad pin set, supervisor contact, and
  single-attempt write policy carry over.
- The actual PHP gateway, relay, and wake watcher on loopback drained a
  preexisting saver fixture, one idle task, a burst of 12, and a task queued
  during a disconnect. Duplicating every wake produced one execution per
  task. Latest idle submit-to-claim was 30.2 ms and burst maximum was
  259.5 ms. A separate local WSS smoke verified TLS and authenticated
  delivery. Production network and full Codex runtime latency remain
  unmeasured.
- PHP 253 passed. Worker and Post Office 581 passed plus 13 subtests.
  Git whitespace and worker CLI help checks passed. Dad's HEAD and cached
  origin/main are `e0bc0ca`. Other machines were not queried. The live
  machine worker (PID 593865) and Dad Home (PID 2829672) remained active.
  No commit, push, deployment, live task, or restart.
- Next authorized rollout action is for the gateway owner to apply migration
  014 and install the PHP source, then have the proxy operator expose the
  relay over TLS. Dad's worker operator can then enable the URL and verify
  live acceptance. Steps are in `agent_bridge/docs/DAD_WORKER.md`.

# Cashy BofA statement download works end to end (BATI) — 2026-12-14

- n8n executions 31-35 of `CsBofaStmtBATI01` ended at **Statement Failed** ("I couldn't verify one download for
  February 2026 on account ending 1729"). Cause, read from the live page: the bank's Statements accordion finishes
  opening on animation frames, which a background tab never runs. Cashy's click flipped `aria-expanded` to `true`
  while `.panel-content` stayed `hidden`, so no card was displayed and the card search timed out. Cashy only
  brought the tab forward *after* that search.
- Fix (`adws/cashy/navigation/bofa_statements.py`, `_open_panel`): bring the tab forward first, then open the
  accordion and judge success by the panel body being displayed, not by `aria-expanded`; a click that leaves it
  closed is pressed again, at most three times, then the run fails with a plain message. Two offline regression
  tests added to `cashy/tests/test_cashy_accounts.py`; Cashy suite 110 passed, 4 skipped.
- Live: the same `/get-statement` call (session `bati-bofa`, February 2026, account 1729) now returns ADW
  `2b3d2c78`, `ok: true`, `eStmt_2026-02-06.pdf` (252,973 bytes) in `/mnt/c/Users/NewUser/Downloads/BrowserRecorder/`.
  Its first page names account ending 1729, statement period January 10 to February 6, 2026. Nothing was
  imported into the books. Not yet re-run from the n8n form itself (the call went straight to the :5682 step).

# Cashy Bank of America account and statement routing (BATI) — 2026-12-14

- n8n execution 30 was on `/accounts-home/`. Cashy's saved DOM included
  **Adv Plus Banking - 1729**. The generic statement ranker instead showed
  promotional links based on shared words. Cashy now recognizes the bank's
  account-details link and verifies the selected account and statement date
  before pressing **Download PDF**. Weak matches cannot become statement
  choices.
- BATI n8n workflow `CsBofaStmtBATI01` now sends account ending 1729 with the
  chosen month. The same personal project and workflow ID were verified after
  import. Backup `database-20261214T143218Z-before-bofa-account-route.sqlite`.
- The bank repeats the same download link ID across cards. Cashy scopes the
  link to the dated card, brings the bank tab forward, and opens the card before
  pressing its download link. Chrome saves
  into a separate staging folder and Cashy checks the file before filing it.
- Reproduced in a live browser. The first page of the retrieved PDF names
  account ending 1729 and February 2026. The Cashy suite had 109 passes and
  three skips. The focused account regressions and all 67 n8n
  adapter and contract tests passed. Source changes are uncommitted.

# Cashy Bank of America statement workflow (BATI) — 2026-12-14

- New n8n workflow **Cashy Bank of America Statement (BATI)** (`CsBofaStmtBATI01`, inactive, EG's personal
  project) downloads one month's statement PDF after the login workflow. It follows the login workflow's
  shape: n8n calls `adw_cashy_login.py` on :5682, which runs Cashy's existing `adw_cashy_get_statement.py` and
  `adw_cashy_click_number.py` (no new ADW). Code, tests and docs are in
  `~/ai-agents-sales-lead-enrichment/n8n/` (`cashy-bofa-statement.json`, `ADW.md`), **uncommitted** there.
- Adapter: request bodies are Pydantic models (`REQUESTS`), steps are a handler table plus `SHAPERS`, and two
  new steps `/still-signed-in` (read-only look at the bank tab), `/get-statement`, `/choose-statement`. adapter
  and workflow-contract tests pass under `lancedb_memory/.venv/bin/python` (system Python has no pydantic).
- Live: `adw-cashy-login` restarted with the new code; bad bodies were refused with 400 and `/still-signed-in`
  answered `unclear` on BofA's post-login offers page (`secure-offers-saso`), which is why `unclear` goes on
  rather than stopping. n8n DB backed up to `~/.n8n/backups/database-20261214T135646Z-before-cashy-statement.sqlite`
  before the import.
- Start: an n8n Form Trigger `Pick Month` (replaced the manual trigger). Execute workflow opens a form with a
  **Month** dropdown, the last 24 months newest first, built from `$now` so it moves with the date; the chosen
  month goes into `Statement Request`. 67 tests pass. Re-imported over the same id (no executions were running;
  no fresh DB backup for this import, the one above predates it).
- **Not verified:** no statement has been downloaded yet, and the workflow has not been executed in n8n. That
  includes the dropdown itself: its options are `$now` expressions, so check they render when the form first opens. Cashy has
  no learned BofA route, so the first run explores to "Statements & Documents" and may need guiding once in her chat.
- The live login workflow in n8n still uses the "Wait for Person" form; the repo export `cashy-bofa-login.json`
  uses `wait_signed_in`. They differ; not touched.
- Object Debugger: `CsBofaStmtBATI01` is now in the `n8n_history.py` allowlist on BATI and SQMC and in SQMC's
  `~/.config/n8n-object-trace/BATI.env` (backups `*.bak-20261214`); executions 28 and 29 show as `n8n:bati:28` and
  `:29`. `Execution.workflow_id` and `NodeRun.outcome` now validate against `ALLOWED` / `OUTCOMES`, so a new
  workflow is one dict line plus the env argument. 34 object_trace tests pass on BATI. Execution 29 is waiting at
  "Which Statement?" for a choice.

# n8n mouse navigation on BATI — 2026-12-14

- The local n8n editor now pans on left-drag over empty canvas and zooms
  around the pointer on wheel scroll. Shift-drag box-selects. The BATI
  `canvas-mouse.conf` user service drop-in applies the patch to
  `n8n-editor-ui` 2.50.6 before startup. Update the patch when upgrading the
  editor package. The original asset is under
  `~/.local/share/n8n/canvas-mouse-backup.frqnz6vt/`.
- BATI n8n and its bridge are active. The live editor serves the exact
  patched asset verified in Chrome against an isolated copy of the RSI
  workflow. Left-drag, wheel zoom in and out, middle-drag, and Shift-drag
  passed. All 20 node positions matched after the gestures, and all 32
  bridge tests passed. The live test tab redirected to sign-in after the
  n8n restart. Hard-refresh an already open editor to load the new asset.

# Cashy and n8n in the shared Object Debugger — 2026-12-14

- Cashy execution 19 ran on BATI and recorded `open_bank` as ADW
  `cf41f0eb`. The shared SQMC Inspector previously read only its local
  trace store. Cashy's Chrome check and workflow branches had no shared
  trace. SQMC now imports the allowlisted n8n lifecycle records using the
  existing SSH route from SQMC to BATI.
- The existing sequence diagram rendered Cashy runs `n8n:bati:19` and
  `n8n:bati:16` in Chrome, including the Chrome check, wait, decisions
  and sign-in confirmation. The same trace is enabled for the RSI demo
  on both machines and for Mazda intake and batch on SQMC. The mirror
  passes node names, statuses, timestamps and returned ADW IDs.
- The BATI n8n editor now has the RSI demo at
  `http://localhost:5678/workflow/rsiManualDemo001`, in the same personal
  project and browser session as Cashy. n8n scopes its sign-in cookie to
  the hostname, so the earlier `127.0.0.1` link prompted a separate sign-in.
  The BATI bridge uses n8n's default callback origin
  `http://localhost:5678`. BATI n8n execution 21 passed all 14 ADW phases
  and reached Improvement Report, ADW `41e26681`. SQMC also showed
  execution 22 while Snapshot Current Prompt was waiting and captured
  all 19 nodes after the report.
- SQMC units `n8n-object-trace@BATI`, `n8n-object-trace@SQMC`, and
  `object-inspector` were verified active. All 32 object-trace tests passed.
  Source changes are uncommitted.

# Recursive self-improvement in n8n — 2026-12-14

- Installed **Recursive Self-Improvement / Manual Demo** (`rsiManualDemo001`)
  in the SQMC n8n editor. Click **Execute workflow** and open **Improvement
  Report**. The workflow starts the existing RSI engine through the ADW bridge.
- Generation one activates a tested prompt patch in memory. Generation two
  starts from that revision and stops at `no_deficiency`. The synthetic worker
  uses a separate RSI database per run and makes no provider or Bridge calls.
- An isolated n8n manual execution completed all nodes. SQMC n8n execution
  `13` started from the same Manual Trigger via the CLI and reached the final
  report (ADW `93f8b343`, all 14 phases, 15 events delivered). Failed training
  checks fell from 3 to 0 with zero regressions and all eight gates passing.
  All 54 improvement engine and n8n bridge tests passed. Source edits on BATI
  and SQMC are uncommitted.

# Main dashboard outage — 2026-12-12, 17:19 Eastern

- Confirmed on DESKTOP-2OBSQMC over Windows SSH. At 17:18:58, Windows
  VHDMP events 126 and 11 logged `0xC000007F` (`STATUS_DISK_FULL`) and
  detached Ubuntu-26.04's `ext4.vhdx` after a failed write. The same
  failure recurred during recovery. Windows C: had 302 MiB free at the check.
- WSL reported I/O errors launching `/bin/bash`. Ubuntu's Tailscale node
  went offline and both direct port 8765 and the dashboard's tailnet HTTPS
  route timed out from BATI. The automatic recovery attempts failed.
- Diagnostics were read-only. To recover, free space on SQMC's Windows
  C: drive, then verify Ubuntu boots and the dashboard returns HTTP 200.

# Supervisor account profiles

- Named per-job routes for EG, Mom, and Dad now resolve to the existing
  supervisor ADWs and preserve the actual mailbox on the receipt.
  Local todo and mailbox ADWs accept `--profile`. All 16 Bridge adapter
  tests passed.
- Docs: `agent_bridge/docs/SUPERVISOR_PROFILES.md`. The named Bridge
  profile syntax is a source change pending worker release. The existing
  explicit R46 route remains the verified live switch.

# Temporary Claude routing — 2026-12-12

- Use the existing R46 Claude machine-supervisor route for eligible work
  during the two-day primary account interruption. Confirm machine and result
  through the correlated mailbox. Generic Sonnet and Opus Bridge cards are
  documented on SQMC.
- Priority 1 task `t_13e524f5f29c5f4740a9f1f0` ran on Rosemary46 and its
  completed mailbox reply was read by `t_f7bdcda63cd53d84d9b223e2`.
  R46 confirmed the worker and watchdog are active and the target release
  preserves the same Catherine SDK pin. The clean-tree deployment is pending.

# Request follow-through check — 2026-12-12

- Priority 1 remains blocked on the R46 and Dad rollouts and terminal todo
  acceptance. Recorded independent SQMC Inspector ADW `60627ac8`.
- Of the five idle requests from the previous audit, visual parity is assigned
  to Codex Writer. Plan for Today accordion work now names its missing release
  checks. Dashboard recovery has live evidence and needs ledger reconciliation.
- Sheila readiness check `t_557afad5734f4bfc94d7bd95` is linked to the existing
  BATI acceptance request and reported ready at `fdfd857`. The Sheila self-test
  `t_571da78a0e50a1d225a16feb` exited 0 and the Post Office probe
  `t_5a468886d76ee1b4ed3da2ca` returned a correlated reply. The existing
  request still needs its cross-session recall and debugger evidence. The
  current Bridge account could read Dad's trace request summary but could
  not access its result or update the request.
- No request was closed or duplicated.

# Supervisor reliability follow-up — 2026-12-12, BATI

- Priority request `rq_a3bc2ec25098a743e86c7550` remains open. Independent
  reviews passed for the scoped changes. The prior audit request
  `rq_3db6f3a751608072c1522069` was already closed by the gateway on task evidence.
- Published `cf60394` (outcomes, mailbox recovery and deduplication, acceptance
  evidence, backlog pagination and blocker alerts), `543c259` (weekly provider
  reset date), and `fdfd857` (native Inspector traces and persisted request links
  on replay). `origin/main` and the BATI and SQMC checkouts are at `fdfd857`.
  BATI's pre-existing handoff edit was restored after every deployment.
- Deployment ADWs, in release order: SQMC `764a16a2`, `9291eba9`, `052bafee`;
  BATI `26fb3782`, `5835f104`, `79a81a6b`; gateway staged releases
  `098e3f30` and `a5aff7e2`. The last two machine rollouts needed no service
  restart. Gateway installed hashes matched the reviewed source, TLS health
  returned 200, and live replay returned `t_7244203b6ed066605240ef15` with
  the original request ID and declared link without duplicating work.
- Final gates: 844 Python tests plus 13 subtests, 255 PHP tests on the gateway
  host, and 244 supervisor tests in each final machine Deployment ADW.
  Independent live readback confirmed running worker processes, the four-machine
  dashboard feed and queue counters. Final live status ADWs `a81962d3`
  (BATI) and `beee67da` (SQMC) each showed one durable todo and zero ready.
  Both run objects were retrieved from the live SQMC Inspector with
  their original Bridge task IDs.
- The paged inventory (`bf935cf7`) saw 73 open requests, 68 blocked and
  five without active follow-up. The visual parity request's NOT READY review
  was reassigned to Codex Writer. No backlog request was closed by this work.
- R46 remains at `72f2250` with a pending Catherine SDK checkout change. Dad
  remains at `e0bc0ca` with 52 local paths, including active worker source.
  Both machine watchdog timers were present and both workers active. Preserve
  their work and use a clean reviewed rollout. Dad's direct Bridge assignment
  was refused under the existing request scope.
- The two existing model-backed fixtures wait on Claude's weekly quota. The
  provider stated December 14 at 03:00 Eastern. The original envelopes still
  hold the earlier timestamp until the next attempt updates it. Re-read the
  same IDs after reset, without resubmitting:
  BATI `20261212T125431Z_7f95fb22_from_chatgpt-bridge` should complete its
  hostname check. SQMC `20261212T125425Z_8fc5f92c_from_chatgpt-bridge` should
  fail with the synthetic unresolved prerequisite.
- Remaining work includes R46 and Dad deployment, native SSSF sequence coverage
  for the supervisor ADWs, actual machine/WSL restart acceptance, and SQMC's
  stale finance-intake run `5db57e21` and 73 held mails plus Dad's stale Notes
  run `296b8595`. The latest SQMC status no longer showed a WSL interop
  failure. No production outage was injected.
- Source changes and release record:
  `agent_bridge/docs/SUPERVISOR_RELIABILITY_FOLLOWUP_2026-12-12.md`.

# Main dashboard work summary — 2026-12-07

- Updated What We're Working On on SQMC and in BATI's dashboard source.
  The dated summary covers the Sheila supervisor repair, Dad SSH and verified
  image transfer, R46 terminal acceptance, and Scala/Cashy diagnostic results.
  It sits above the existing live request ledger. No request state changed.
- Verified the summary in the live HTML from both BATI and SQMC; the Bridge
  request feed remained available. No dashboard restart or commit.

# SQMC request pickup and archive deduplication — 2026-12-12

- The continuation timer was running, but all four idle requests were excluded. Three had previous Claude quota refusals and one had an interrupted checkout. The old ledger treated the two-attempt limit as permanent for one progress timestamp and charged quota refusals against the daily budget. Local `2ff4c41` expires attempt counts on a rolling 24-hour limit, recovers attributable legacy Claude quota attempts for Codex, skips lost claim races, and reports blocked and budget-limited counts. The oldest eligible request goes first. The timer took up the spoken-alert, Sheila, and Dad email trace requests using Codex and posted findings for each. All 257 supervisor and audit tests passed.
- Rebuilt the finance checklist workspace's missing Git index and restored the 19 files at the interrupted end of its checkout while preserving the modified image. Saved exactly one checklist item in `2026-12-12_plan-for-today.md`, read it back, and verified the same revision with the Notes worker `t_e0f423081fadc4df906c4f2a`. Bridge request `rq_119671701f7847d7a1ef1937` completed. A one-minute worker network retry at 23:08 resolved before the Notes verification completed. Both SQMC worker PIDs remained fixed.
- The live queue audit initially reported zero idle requests and 80 blocked. Thirty-one blockers named EG, 31 named other owners, and 18 were failed or unconfirmed deliverables with no explicit owner. Closed two additional requests (`rq_c2b79cc0fbea76bfa2b74c00` and `rq_68df10cbbd63728521b4fc4e`) after saving and reading back a single Dec 5 Cashy recovery checklist. Trusted read-only SSH also verified that Dad's images folder contains 90 JPGs and two ZIPs. The replacement ZIP passed integrity and contains 90 images, while the earlier ZIP is invalid. The existing request's owner credential was unavailable for linking that finding. Machine Watch passed 31/32, with held mail the one failing check. The timer, both workers, and the watchdog timer were active with zero failed user units.
- Converted the previous 20 dormant tarballs and four closed-request copies into a private shared Borg repository. Each replacement was restored and checked before the redundant tar was removed. A scratch restore independently read both saved Git heads. The final sweep retired five more dormant workspaces, including one in parallel under its request lock. The seven live folders occupy 2,066,616,320 bytes and all 29 retained snapshots occupy 305,287,168 bytes, down from 3,524,567,040 live bytes and 5,946,552,320 archived bytes. That frees about 6.6 GiB inside WSL. Windows still reported about 5.6 GiB on C: and a 110.1 GiB virtual disk image during the cleanup.
- Final Bridge readback showed 78 blocked requests and zero idle, queued, or running work. Six live folders correspond to requests with recent progress. The completed finance workspace still has files touched within the retention sweep's one-hour quiet window. `borg check --verify-data` passed for the repository and all 29 archive references were present.
- The brief WSL route loss recurred once during final readback. `7850280` retries transient Bridge GET failures once. All 259 supervisor and inventory tests passed after the change. Eight consecutive Gateway HTTPS checks returned 200. Kernel order-7 Hyper-V allocation warnings occurred during the concurrent archive jobs, so SQMC now reserves 192 MiB and uses compaction proactiveness 35. All 12 native Windows launches passed with that adjustment and no new matching warnings in the test window. To revert this adjustment, set `vm.min_free_kbytes=131072` in `/etc/sysctl.d/90-sqmc-interop-memory.conf`, remove the `vm.compaction_proactiveness` line, and apply `sudo sysctl -w vm.min_free_kbytes=131072 vm.compaction_proactiveness=20`. The existing watermark of 150 continues to apply.
- `40d0d2a` in `agent_blocks` and `f5e1c93d` in `letta-code` keep the speech paths concise and preserve diagnostics. Nine Post Office, six receptionist, 26 dashboard Python, and 33 browser unit tests passed. The Bridge release and live speech check are still pending. `9264504` completes the inactive Docker migration gate monitor, and `919da02` requires measured space and margin on both the target and archive disks. Five tests compare Python and n8n fixture behavior. A network-isolated n8n instance imported and ran all eight stages. The review request records both commits. Live migration remains a separate gated operation. The EG category dialog's separate release request now has its 42 Python and 17 browser test results and the local `45f9d930` revision recorded.

# SQMC supervisor workspace retention — 2026-12-12

- All 31 live request workspaces, about 9.4 GiB, belonged to open Bridge requests before this pass. The earlier cleanup had removed 15 clean closed workspaces and moved four other closed workspaces into `~/supervisor_work_archive/closed-requests-2026-12-12_213654.tar.gz`.
- Local main `c3a8b4e` and `f7c848c` add daily retention through the existing SQMC continuation timer. It confirms exact request state under the shared request lock, archives closed or seven-day dormant workspaces after a quiet hour, and compares the archive with its source before retiring the live folder. The restore command is `--restore-workspace <request-id>`. Active work, mounted filesystems and uncertain lookups stay in place. Archives have no automatic expiry. The continuation restores a cold workspace before working it again.
- Live sweep `26896b73` verified and archived 20 dormant workspaces with zero errors. Eleven live workspaces occupy 3.3 GiB, down from 9.4 GiB. The archive directory now occupies 5.6 GiB including the original batch. All eight pending reviews are visible, six with an archive path. A real archive was restored and compared in a scratch directory. New independent 20-commit clones used about 183 MiB together in the boxed canary. The supervisor and inventory suites passed 252 checks. SQMC stayed at 31/32, with held mail the remaining failure.

# SQMC Bridge lease recovery — 2026-12-12

- SQMC interop failures correlated with order-7 Hyper-V `vmbus_alloc_ring` failures under the 6 GiB WSL memory cap with the 2 GiB guest swap full. A one-shot compaction and the first reclaim adjustment gave partial recovery. At 22:26 ET, raised the free-memory reserve to 128 MiB and `vm.watermark_scale_factor` to 150, then compacted memory. Saved the measured settings in `/etc/sysctl.d/90-sqmc-interop-memory.conf`. To roll back, rename the file to `90-sqmc-interop-memory.conf.disabled` and run `sudo sysctl -w vm.min_free_kbytes=45056 vm.watermark_scale_factor=10`. All 30 CMD and PowerShell launches passed from 22:26 to 22:28, with no fresh Hyper-V allocation warnings. The scheduled watch and independent dry-run both reported 31/32, with held mail the only failure. The dashboard and worker kept their PIDs. Read-only dashboard diagnostics for both scanners passed through native AirScan.
- SQMC's worker journal and boot history show orderly WSL shutdowns at 20:47:50 and 20:49:02 ET during the spoken-alert and BATI migration Writer runs. Both gateway leases expired. The cause of the shutdowns is unverified. The general worker has kept PID 523 since 20:51:36. A post-boot Codex inspection succeeded after three recorded heartbeats, and the general lane renewed the lease for the spoken-alert retry.
- Both failed write journals point to the same starting tree. The development workspace matched it before retry. The full workspace, both journals, and the earlier spoken-alert patch are in `/home/adamsl/backups/sqmc-lease-recovery-20261212.ioGjXk`. The archive was compared against the workspace and its checksums verified.
- The spoken-alert retry `t_f496b7370fbde9fb048194bf` succeeded on its first attempt with four heartbeats. Independently passed 11 Post Office and six receptionist tests. Changes are in `agent_blocks_dev`, pending review of safe spoken descriptions, the existing diagnostic email/dashboard consumers, and live speech before release. The suite retry `t_60bdc3a60ada63ff0e2077b1` also succeeded on its first attempt with three heartbeats. All four fixture tests passed independently. Its n8n definition has no connections and references missing child workflows, so workflow parity and migration acceptance remain open.
- BATI passed 14/15 checks and R46 10/11. Each failed held mail only, and their watchdogs were 3/3 and 2/2 healthy. BATI independently saw a fresh SQMC watch. Its four held messages cover the SQMC outage, held mail, and recovery. The mail provider reports a December 14, 03:00 ET quota reset. R46's Gmail route needs a new sign-in. BATI's one queued todo is deferred. Sheila passed readiness. A fresh Pi task (`t_a6742bec1f18558e87a0d41b`) gave a different answer from the legacy recall canary, so full acceptance stayed open.
- Trusted BATI SSH and a scan from Dad's computer matched ED25519 `SHA256:bN5xU9ac5GLdSXAry0100CeaFfXq6ERCm1jxFKYbyQQ`. Preflight retry `t_aa82049f9f31daa428fb5b9f` verified that pin with temporary trust and then hit public-key login refusal. BATI access for Dad's existing key still requires administrator action. No persistent SSH settings changed.
- Readback from BATI Windows showed `desktop-shdbati\NewUser`, working `codex-cli 0.120.0`, a 4 KiB npm cache, and 14 GiB free on C:. The pending Windows upgrade remains with the operator. The supervisor stays on Codex with the same rollback command below.

# SQMC supervisor and pending fixes — 2026-12-12

- SQMC is using Codex. The request timer passed after the switch, the watchdog reported 5/5 healthy, and
  `--reviews` read back eight open review assignments. The local provider is selected by
  `adws/adw_machine_continue.py --provider`. Use `status` to
  read it and `default` to return SQMC to Claude. The boxed Codex canary used the existing ChatGPT sign-in
  and wrote only in its scratch workspace. Standalone sandbox checks denied out-of-workspace reads and
  network connections.
- `--reviews` lists review assignments for open requests, with exact commit, branch and workspace.
  New assignments include a private-index applicability check against local main. Run the appropriate
  tests and update the Bridge request before releasing a candidate.
- Local source fixes include gateway request matching, Cashy bank host checks, optional BATI worker wiring,
  mail quota backoff and Dad Home ADW failure finalization. Tested with 256 PHP gateway checks, 106 offline
  Cashy checks, 33 Cashy worker checks, 242 supervisor checks and 44 Dad Home checks.
- The SQMC Windows interop probe still saw dropped calls. Windows SSH from WSL timed out. Use an authorized
  Windows-side restart window if four consecutive interop probes still fail. Keep held mail until the
  connector becomes available. Dad's existing open run records had no matching process and were preserved.
- The gateway production host and Dad's dirty checkout need separate release handling. BATI's Cashy route
  still needs an approved relay choice and worker pin. No bank, printer, filing or permission change is
  needed for the SQMC provider switch.

# Star Trek Bridge repair — 2026-12-04 (not finished)

- Live: the gateway's task stream and Bridge Live on SQMC wake the right
  worker when a task is queued (`agent_bridge/docs/LIVE_EVENTS.md`). Workers
  still poll as a fallback. The gateway link is a one-way HTTPS stream, not a
  WebSocket, because that PHP host cannot hold one.
- The dashboard's `/api/live` WebSocket carries `worker`, `activity`, `notes`,
  `prompts`, `adws` and `supervisor`. The last was deployed as ADW `be78cc06`
  (`letta-code` `9fdd4ba1`) and seen working in headless Chrome.
- Still on a timer: `/api/agent-bridge-poll`, `/api/pc-metrics`,
  `/api/agent-activity`, and other machines' `/api/live-activity`.
- Code is at `0cf3bec` on all four machines, but the workers on R46 and Dad's
  computer have not been restarted since `0b804a9`.
- The gateway was deployed by hand (`agent_bridge/docs/DEPLOY.md`), since
  `projects.json` allows only health checks for it. Backups are in
  `~/agent_bridge_backups/` on its host.
- Not done: gateway timeout cause; `request_close` text for the finished
  requests (37 were open at the last count, none closed); a live Sheila memory
  test; `last-deploy` seen in a real watch run and its tests rerun; a
  supervising ADW; `letta-code` on the other machines; removing SQMC's
  `~/.cache/bridge_repair`.
- Do not resend `t_6e471cfd5ff10277a30a5fbe`: it needs a person at the tty1
  prompt on Dad's computer. Scala's branch `e0b4d3b` removes the approved-folder
  check on writes, so it waits on EG.

# R46 Terminal over Star Trek Bridge — 2026-12-02

- Registered protected agent/workspace `r46-terminal` on the live gateway,
  pinned to the same worker as `cashy-r46`. The machine lane runs
  `adws/adw_r46_terminal.py` through an authenticated ChatGPT-only adapter.
  See `agent_bridge/docs/R46_TERMINAL.md` for calls and operating limits.
- Deployed four source files on R46's 0ca7757 checkout. Preserved Cashy's
  route and backed up the worker entry point under `~/backups/r46-terminal`.
  Gateway config passed lint and was compared to its backup except for the
  agent card, protected entry and pin. No schema changes.
- Bridge verified the dedicated visible Windows Terminal window
  `chatgpt-r46` (HWND 3082526), foreground with one WSL tmux client.
  The server PID 428025 and session $0 survived worker PIDs 427579, 429236
  and 430030. Bridge reconnected as ADW `b14ac2d2`, focused the same window
  as `6cd0999d`, and reread prior hostname output as `7e7b1869`.
- Actual Bridge read ADWs: hostname `05a1d492` (Rosemary46), whoami
  `40c80b00` (adamsl), pwd `c1d7ab90` (/home/adamsl), date `cdcf94a2`,
  and tmux list-sessions `8c2f9f6b` (one attached session).
  A running sleep was observed via `9161c024` and interrupted by
  `60f7e775` with signal 2. A chained shell command was refused.
- Final Bridge foreground call `858df4f7` verified the same HWND, tmux
  server and attachment with the deployed focus update. The dashboard's
  `/api/live-activity?machine=R46` feed returned command, result, progress
  and deliberate error events, including `858df4f7`, `f39164dc` and
  `1ac8a4d5`. Gateway replay reused hostname job
  `t_4ee4f2726e60afde68b7fe6d` and one pane remained for that job.
  Python compile, PHP lint and Git whitespace checks passed.
- R46's local cabinet is `/mnt/c/Users/rbarn/file_cabinet`; its solicitation
  subtree was absent. The scanner cabinet is on SQMC, with four JPGs in
  `/mnt/c/Users/NewUser/scanned_documents/documents_511/solicitation`.
  Scala Storage Bridge ADW `fa5df734` verified the cabinet and hostname.
  Listed the folder through the trusted SQMC administration path. No documents changed.

---

# Sheila memory on BATI — 2026-12-02

- Resumed Bridge request `rq_1adacc323fe81bd8fdcd320d`. Prior Codex inspection,
  inventory and interface mapping ran as `3c2602f2`, `80d4c721` and
  `ffc8bbd9`. Sheila's sandbox prototype (`48cc9e9e`) was an isolated JSON
  implementation. The live Pi/Post Office path now uses the receptionist
  `MemoryDesk` and the established `Embedder`, `MemoryStore`,
  `RecallStrategy` and `PromptComposer` contracts. Toyota's architecture
  was verified in source. Giz's implementation was not located.
- Sheila uses a private, sender-scoped LanceDB hash-profile table. An explicit
  `memory_remember` write persists one supplied fact and reads it back.
  `memory_ask` uses recalled facts in a fresh Pi conversation. Ordinary
  conversations are not automatically archived. Each interface boundary has
  its own ADW and records its parent, Post Office correlation, tool call and
  sanitized result or failure in the existing SSSF store.
- Use `{"sheila":"memory_remember","fact":"..."}` as `implement`. Use
  `{"sheila":"memory_ask","question":"..."}` as `inspect` in workspace
  `sheila`. `memory_recall` uses the same question field and returns the
  recalled context directly.

| ADW suffix | Input | Output | Failure |
| --- | --- | --- | --- |
| `observe` | Validated fact and sender | Verified persisted turn | Reject invalid facts and credential-like content |
| `embedding` | Fact or question | Vector for the selected profile | Reject invalid vector width |
| `store` | Embedded turn or scoped query | Verified row IDs or scoped matches | Return a failed phase when the repository cannot verify the operation |
| `recall` | Sender scope and question vector | Bounded set of matching turns | Return a failed phase when a query fails |
| `compose` | Recalled turns and current question | Prompt with facts labeled as context | Return a failed phase and leave the original question available |

- Live acceptance returned the synthetic fact `quartz plover 6149` in two
  independent Pi runs. The second was after restarting the idle machine
  worker from PID `1805776` to `1810686`. The private table held one row
  after the deliberate rejection. All 1,321 files in the existing memory
  tree matched their pre-activation SHA-256 manifest.
- BATI's Object Debugger feed and the existing browser sequence panel
  displayed all five live ADWs, including phase, call, result and error.
  The shared SQMC dashboard resolved only its local trace database. The
  browser test loaded BATI's feed in a temporary loopback page.

| Result | Bridge task | Post Office correlation | Memory ADWs |
| --- | --- | --- | --- |
| Verified store | `t_66213c96f4b9b4b286ed6337` | `20261202T141744Z_747f034c_from_chatgpt-bridge` | `cfe05cb7`, `1056174d`, `fc768aab` |
| Fresh recall | `t_c6ca00694da97a4c0a02a354` | `20261202T141914Z_dc246ee7_from_chatgpt-bridge` | `d858cc00`, `b9fea6e7`, `b3824a9e`, `b65d1aaa`, `59e7ffc4` |
| Recall after restart | `t_9407ab0d4592e9c297d258c0` | `20261202T142150Z_6e9ef269_from_chatgpt-bridge` | `6e1de8ee`, `5534acaa`, `eea514d5`, `a836b5d0`, `d948d478` |
| Deliberate rejection | `t_8bba501af85006665099fa33` | `20261202T142220Z_016c3ada_from_chatgpt-bridge` | `cdde1603` |

- Detached Post Office ADWs for those rows, in order: `c93740c6`,
  `37289a22`, `6ceaaa35`, `e225f60c`. Each reply carried its
  original correlation ID.
- Initial live store failed before persistence because the factory wiring
  was placed on the Claude branch. It was moved to the Pi branch and covered
  by a factory test. The rejected task was `t_3c4422ab64f41515ff8d3ca5`,
  correlation `20261202T141606Z_0395505a_from_chatgpt-bridge`.
- StarTrekBridge desktop status hit intermittent Windows/WSL stdio handoff
  errors (`UtilAcceptVsock: accept4 failed 110`). The existing BATI machine
  supervisor now checks repeated launches. Status probes are bounded and
  the read-only relay hello retries once on this precise error. The patched
  probe returned `verified: true` in 23.5 seconds (task
  `t_1d1590e474591dbe1950e003`, ADW `5f1b49bd`). The machine supervisor
  opened incident `20261202T143020Z-bati-a9dff9` (watch ADW `763b7561`).
  It closed the incident after repeated launches passed and dry-run watch
  ADW `8a8bc5b3` passed 12/12 checks. BATI's WSL stayed up throughout.
  The final status returned `verified: true` in 15.8 seconds (task
  `t_cfcb3d38f9cecb92d26e0fe9`, ADW `b7038223`), reporting debug Chrome
  stopped, consistent with the Windows loopback check. The independent
  ChatGPT relay status also succeeded (task
  `t_f33cdd5e5b9f1d691acbbbd9`, ADW `6217a5e5`).
- BATI backup `~/backups/sheila-memory-20261202T1414Z`. BATI was at
  `3fde127` with local changes, while SQMC was at `80fe2b9`. Applied
  focused source patches to BATI and preserved its existing edits.
- Verification suites: 188 focused supervisor, Sheila and desktop tests
  on SQMC, 25 desktop and WSL-link tests on BATI, and real LanceDB
  storage, isolation and trace tests on both machines.

---

# Git checkpoint — 2026-12-02

- User authorized committing and pushing all pending work here and in associated
  repositories on this machine. All 27 audited active project checkouts were clean
  after the source commits; this handoff is the final checkpoint commit.
- Twelve repository branches were pushed and their remote HEADs verified:
  agent_blocks/main, letta-code/main, rol_finances/main,
  spa_documentation/master, chinese_remote_system/master, planner/main,
  rpi-rgb-led-matrix/master, digi/main, yonex/main, wilson/main,
  super-simple-software-factory/main, lettabot/diag/executor-run-trace.
- Local commits only (no remote): server_tools, rivertest2, tactical_debug_toolbox.
  SwarmForge guidance is committed as 96116ea, but GitHub denied writing to
  unclebob/swarm-forge (403). No remote or permission settings were changed.
- lettabot-restored was safely fast-forwarded to the primary checkout’s saved
  checkpoint. Existing branches were preserved. Other machines were untouched.
- Tests: supervisor 145; dashboard focused Python 206; JS 3107 pass/2 skip;
  tax intake 6; smart menu 9; SwarmForge 24 tests/91 assertions. Documentation
  consistency and real browser diagrams passed. Normal dashboard hooks passed.
  Server tools: 6 pass, one pre-existing missing-client-function failure.
- Shared dashboard HTML/boot changes were split by feature in a temporary
  detached checkout with normal hooks; that checkout has been removed.
  Existing Recently Stored edits exactly matched origin and were fast-forwarded
  without changing their bytes. Generated traces, binaries and runtime records
  remain on disk, outside Git. Financial source archives were committed.
- Saved the reusable commit-everything skill for Codex under
  ~/.codex/skills/commit-everything/SKILL.md; validation passed.
- Detailed per-repository commits, push evidence, test limits and preserved
  files: mailbox/git_checkpoint_20261202/report.md (local, intentionally ignored).
  Initial patches and command logs: /tmp/git-checkpoint-20261202/.
- Next action on Mom’s machine: read local instructions and handoffs, preserve
  local edits, fetch and fast-forward agent_blocks/main, letta-code/main,
  rol_finances/main and spa_documentation/master if present. Do not deploy or
  restart services as part of the Git update. BATI/R46 Git was not inspected.

---
# Dad shared development access verification — 2026-12-01 UTC

- On dadscomputer, Git origin main and HEAD matched at `b7b3b91`. The
  documented Git export (`bfb41ee`, updated by `e6ea37a`) lists and reads
  successfully. All 80 file hashes matched the SQMC manifest published
  2026-12-01 00:49:39 UTC. All 12 shared-resource tests passed, including
  allowlist, traversal, link, and off-origin publish refusal checks.
- Bridge result `t_da97f2b5902c5fd1ec406db8` identified the earlier trainer
  copy. Its inline block matches `595c23a3` and differs from the export
  (SHA-256 `ab318d5576ae1c440ffada1edb94cfe57c19f859a1dfe6d459e7e9b837fa8415`).
- Manifest records BATI matching all four updater files and 70 monitor-kit
  files, with four debugger UI differences. The four updater files also
  match local historical dashboard commits `4adef97f` and `a1dfe4b7`.
  Exact BATI debugger bytes and live host sources remain unverified. EG
  would need to designate a BATI export or provide a documented read route.
- Git is the documented channel. The reported Bridge memory-search refusal
  was left in place. No remote personal data, SSH trust changes, code
  changes, deployments, or restarts.

# Shared development resources channel (read only) — 2026-11-30

- `agent_bridge/shared_dev/`: allowlisted, hash-checked copy of the GoF constitution and the live-update code
  (ADW debugger UI, page updaters, monitor kit), published from SQMC, carried by Git; `list`/`show`/`verify` anywhere,
  `publish` on SQMC only. `AGENTS.md` now makes the constitution required reading. No gateway change.
- BATI finding: its `adw-debugger`/`adw-run-sequence` and `gof_debug_tacticts.md` differ from SQMC's (SQMC is newer).
- Dad's checkout is dirty and 4e736e4 behind; copied the folder in additively rather than pulling.

# Dad's hands-free email route (`dad-email`) live on the gateway — 2026-11-30

- New Bridge agent `dad-email` (inspect + implement in its own `dad-email`
  workspace), protected, pinned to Dad's worker token only. New opt-in config
  key `private_agent_routes` (agent -> client_id + Post Office sender) is
  enforced in `ClientScopes::refusal`, so even owner-bound callers with broad
  scopes are refused. Code: `agent_bridge/gateway/src/Policy.php`,
  `GatewayApp.php`, `Bootstrap.php`; test in `tests/client_scope_tests.php`.
- NOT deployed from Dad's checkout: his gateway PHP files are an older base
  and would drop discovery scoping and alert-viewer isolation. The patch was
  ported onto this tree. Full local suite 225/225.
- Host backup and rollback source: `~/agent_bridge_backups/dad_email_20261130T232402Z/`
  on americansjewelry.com (bridge.php.before, bridge.sqlite.before, old src).
- Verified live through Dad's grant (disposable tokens, no mail sent): discovery
  shows dad-email only to Dad; other grants cannot see or submit it; scope
  refusals (notes workspace, dad-codex workspace, owner notes, BATI); inbox
  list, read one message, contact resolve, draft, reply preview; send refused
  without confirm and with a wrong token; status shows unsent.
- ADW ids (adw_dad_email, in SSSF and Object Debugger): ff8f98b6, 7feb2a58,
  ea691fe4, 806b129a (read), 2c434926 (reply preview), 26011ca0 (success);
  974e882b and 3265aad1 are the two deliberate refusals (fail, as intended).
- Dad's machine: isolation ADW 22 private endpoints denied, 2 own healthy;
  supervisor cron every 2 min, 6/6 checks passing; worker suite 359 passed.
- Not verified: a real voice session through Dad's ChatGPT, and any real send
  (needs EG's approval of an exact recipient, subject and body). Heartbeat
  and timeout handling not exercised live. Dad-side worker changes
  (senders.py, post_office_agent.py, policy.py, agents.json) are not yet merged
  into this tree. Nothing committed.

# Dad's read-only Notes route (`dad-notes`) live — 2026-11-30

- Defect: Dad's notes reads went through `dad-codex implement`, so a correct
  read was judged "COMPLETED WITHOUT CHANGES" and marked failed.
- New Bridge agent `dad-notes` (inspect only, no write workspace), served only
  by Dad's machine lane: `agent_bridge_worker/dad_notes_agent.py` +
  `adapters/dad_notes_process.py` run the existing `adw_dad_home_note.py` with
  `list`/`read` only (args on stdin). `machines.json` `notes_agent`, `Machine.notes_agent`,
  wired in `adw_bridge_worker.build_machine_application`.
- Gateway (live config + registry): card added, protected, pinned to
  k_1a5a1a35d3b9530782e631c1, added to Dad's grant scope (operations unchanged);
  dad-codex description now sends list/read to dad-notes. Backup and scripts:
  host `~/agent_bridge_backups/dad_notes_20261130T181337Z/`.
- Live through Dad's grant: list t_66250d46551097aaa7150337 (ADW 5bb179fb),
  read of 20261130-173744-2938 "Test Sermon" t_84e8b6a5d392ee0bc15899c1
  (ADW 71db7c6a), both succeeded; no copy made, note file unchanged. Dad refused
  for dad-notes implement, owner `notes`, notes_*, BATI, SQMC codex. Isolation
  ADW 3d0ed5e5 (22 denied, 2 own healthy). Gateway health ADW 1b649435 ok.
- Tests: worker 358 passed; gateway 224 passed locally and on the host's PHP.
- Not committed. Worker files copied to Dad (Dad's own WIP left alone).

# Working On request follow-through closed — 2026-11-29

- User requested handling escalated rq_9d219f53d2032e2ca7ac3a83.
- Read current record: idle, no deliverables, 11 failed historical attempts,
  76 succeeded tasks; tab already deployed with browser/test evidence.
- Completed closure refused. Closed cancelled with explicit administrative
  reason: superseded by verified deployment; feature/history preserved.
- Re-read confirms state/phase cancelled and timer closed. Alert
  al_a3a5269c659a65607ff90833 resolved, no related active alerts.
- No new task/print/mail/code change. Report updated; evidence:
  agent_bridge/docs/evidence/dashboard_usability_20261129/working-on-request-closure.json.

---

# Dashboard clutter / print handoff repaired — 2026-11-29

- Report: agent_bridge/docs/DASHBOARD_USABILITY_REPAIR_2026-11-29.md.
- Removed the floating 12-item request overlay; compact navigation notice opens
  the complete read-only request ledger, with expandable blockers/progress/history.
  All 25 remaining requests reachable; days/hours, desktop + 390px layout verified.
- Fixed Notes attachment printing: private atomic outbox staging, real catalog
  document_id request instead of rejected document_file/path. Real printer
  PrintRequest/OutboxCatalog regression passes; no physical print submitted.
- Fixed false full queue coverage. General head cannot inventory pinned lanes;
  existing supervisor Decorator now reports incomplete coverage with the gap.
  Full scoped gateway queue inventory remains unimplemented.
- Checks: JS3105 pass/2 skip; focused Python450 pass; final Chrome startup,
  Notes200, Terminal, complete ledger and phone no-overflow all pass. Owner
  HTTPS dashboard/Notes200. Initial Chrome probes had network-change/startup/
  click timeouts; final clean run passes, cause of intermediate timeouts unproven.
- Existing deployment restart ADW f90f5aca healthy; adw-supervisor also restarted,
  persisted coverage=false verified. Server23/23 and SSH7/7 up at triage.
- Six old request records corrected; obsolete Dad OAuth verification request
  rq_222587eaca27582dcd1ecf69 completed using existing production acceptance.
  Open25:23 blocked,2 idle. Working On / restored-dashboard blockers cleared;
  historical failed child tasks prevent completed closure, so no false closure.
- Backup ~/backups/dashboard-usability-20261130T014629Z/ preserves prior WIP.
  No commits/pushes, grants/credentials/auth changes, printers or new agent tasks.
  BATI checked owner HTTPS only; BATI/R46 Git not reconciled. Other WIP preserved.
- Next: resolve full scoped queue inventory and controlled follow-through/Execute
  agent acceptance; reconcile actual document versions before physical printing.
  Current report itemizes all pasted requests and links initial26-request audit.

---

# Dashboard access repaired — 2026-11-29

- Report: agent_bridge/docs/DASHBOARD_ACCESS_REPAIR_2026-11-29.md.
- Owner HTTPS was rejected by the enrollment gate because Serve uses loopback
  with forwarded headers. Existing Strategy now requires configured authenticated
  owner login AND authorized originating machine, matching local Serve route.
  Public browsers get sign-in; API auth remains enforced. No OAuth/firewall change.
- 358 dashboard tests pass; owner HTTPS dashboard/Notes200. Dad isolation ADW
  32f49cff:22 denied,2 own200. Public+Dad real owner-header spoof probes401.
- Owner key hash/trusted peers unchanged; private config0600. Source/config backup
  ~/backups/dashboard-access-repair-20261130T013501Z/. Service restarted and active.
- Real Chrome HTTPS+local:startup complete,nav visible,Notes200,no uncaught errors.
- No commit/push; unrelated WIP preserved. Browser evidence/check limits in report.

---

# Dad enrollment completed — 2026-11-29

- Current report: agent_bridge/docs/DAD_ENROLLMENT_COMPLETE_2026-11-29.md.
- Gateway repair deployed. Existing Dad grant g_b0d8d25dd02a5cb3e65aba89 active
  for dad-computer inspect + dad-codex implement. Six owner viewer IDs preserved;
  grants unchanged, config0600, live source hashes match tested source.
- Reused Dad Home Notes at https://dadscomputer.tailb8fc54.ts.net/; existing
  independent JSON store/ADW/service, lifecycle and revision checks added. No
  SQMC notes copied; no sandbox, execution allowlist or task approvals added.
- Closed SQMC anonymous API, BATI TCP dashboard proxy and BATI native Windows
  Letta API bypasses. Persistent Linux owner-service-boundary on SQMC/BATI;
  Windows ADW-OwnerServices-TailnetBoundary. Dashboard auth covers every route.
  Owner key stays only at SQMC ~/.config/letta-code/dashboard-access.key0600.
- Network ADW a23a3d80: 22 negative private probes pass, 2 Dad endpoints200;
  independent owner API/proxy probes200. No private response bodies disclosed.
- Dad request rq_62a1a872a9c9065e5bab8e27 completed. Health task
  t_53f0951c23fe7c1a8ce9807c / ADW291b8f8b succeeded. Codex task
  t_471be4a8a014b15d8bb69036 succeeded as codex:danger-full-access. Real own
  Notes CRUD/trash/restore, stale refusal and page-data agreement verified.
- Owner actual connector23 agents; Notes task t_f7e86f15aa5b7433e9dfe45d and
  request rq_03caf5fb8adc9405485411ef completed. Gateway d2b0db2e HTTP200;
  dashboard e6491775 healthy; DAD supervisor55fd74da6/6, two-minute cron present.
- Tests: gateway223/0 local+host; dashboard355; Dad Home28 local/29 Dad (his
  existing extra test preserved); Codex/status7. Evidence directory:
  agent_bridge/docs/evidence/dad_enrollment_completion_20261129/.
- Original gateway backup reused: ~/agent_bridge_backups/dad_scope_20261129T151153Z/.
  gateway-isolation/final-verify.py checks live state; verify.php is pre-deploy
  only. Exact source/config rollback exercised on failed preflights; no stale
  DB restore. Other host backups: ~/backups/dad-enrollment-20261129/; Windows
  under NewUser home/backups (firewall export + portproxy dump).
- Remaining direct UI checks: physical iPhone and Dad's actual ChatGPT thread.
  His existing OAuth grant passed production HTTPS; 390px Chrome loaded Notes.
  No cross-account note-sharing message sent (none requested).
- No commits/pushes. SQMC root+letta-code have scoped WIP alongside pre-existing
  changes. Dad's newer queue UI and deployment WIP preserved by surgical edits.
  BATI/R46 repos not reconciled; network/service metadata inspected only. SPA,
  catherine and unrelated changes left alone.

---

# Dad OAuth isolation — 2026-11-29 (repair staged; host access blocks enrollment)

- User authorized gateway isolation repairs, all MCP audit, Dad account inspection,
  regression tests and deployment/activation only after isolation passes.
- Read `agent_bridge/docs/DAD_OAUTH_ISOLATION_2026-11-29.md` for current evidence
  and exact next action. The prior report below describes the earlier config-only run.
- Implemented shared `IRecordVisibility` Strategy for MCP/REST requests, alerts,
  acknowledgements and notices; filtered discovery; device-cache scope backstops;
  same-account request evidence; pinned-worker alert restrictions.
- Tests: baseline 214/0; new regressions against old source 215/8 (seven behavioral
  failures plus absent new API); final local AND gateway-host suites **223/0**.
  Every MCP family audited: 86 tools inventoried, 75 forbidden direct calls denied.
  Candidate policy allows only the two Dad tasks and denies 8,110 other combinations.
  Staged owner migration preserves shared reads for all six existing bound IDs.
- Existing backup reused: `~/agent_bridge_backups/dad_scope_20261129T151153Z/`
  on the gateway. Its `gateway-isolation/` has original source, tested candidate,
  `bridge.ready.php`, private SQLite clone, verifier, tests and hashes. Final staged
  source hashes match local. Live source/config unchanged; OAuth grants unchanged.
- BLOCKER: Dad can read SQMC dashboard and `/api/notes` unauthenticated (200,
  no redirect; notes JSON nonempty). No response content saved/disclosed. A question
  about restricting owner-side access is pending. Do not deploy/activate until
  this is resolved and negative network-access tests pass. No new sandbox/approvals.
- Dad audit: SSH private key + Codex logins + worker token, each 0600. Actual SSH
  checks to gateway/SQMC/BATI/R46 all Permission denied, but TCP services reachable.
  No shared mounts or password-free sudo; Docker/LXD sockets not writable.
- Dad existing machine ADW 172542f7: 6/6 healthy. Post-office ADW execution task
  20261129T154154Z_538e7f55_from_chatgpt-bridge succeeded via
  `codex:danger-full-access`; exact harmless probe file verified in ~/.cache/agent_bridge.
  This proves local existing execution, not live Dad OAuth execution after enrollment.
- Live gateway health ADWs bcf627b0/d27fa363: HTTP 200, ok=true. Existing owner
  connector lists 23 agents. Dad OAuth authentication/health tested only in the
  private DB clone using the original grant ID; production tokens not issued.
- Git: local SQMC main has this scoped WIP plus pre-existing mechanic instruction,
  SSSF DB, catherine_agent_sdk and ad.md changes. Dad checkout has existing deployment
  WIP, left alone. BATI/R46 Git not checked. SPA unrelated WIP untouched. No commits,
  pushes, live changes, service restarts or rollback were performed.

---

# Dad client scope — 2026-11-29 (configuration not activated)

- User authorized backing up and editing the live gateway configuration over
  existing SSH port 2222, with isolation validation and rollback on failure.
- Backup/staged candidate/evidence:
  `~/agent_bridge_backups/dad_scope_20261129T151153Z/` on the gateway.
- Candidate PHP syntax and task policy pass: exactly Dad's inspect and implement
  combinations allowed; 8,110 other combinations denied; foreign task status 404.
- Isolation fails: every `client_scopes` binding becomes an `AlertViewers` viewer,
  granting shared alerts and other clients' request listing/status. Candidate
  was never activated; live `bridge.php` still matches its backup, mode 0600.
  Existing permissions and OAuth grants untouched. No Dad host changes/sandboxes.
- Gateway health verified before/after with Deployment ADWs `e11ee75e` and
  `380a521e`: HTTP 200, ok=true. No commits or pushes.
- Evidence and next action:
  `agent_bridge/docs/DAD_SCOPE_VALIDATION_2026-11-29.md`. Shared alert/request
  authorization must be separated before this scope can meet the isolation
  requirement. Unsandboxed `dad-codex` also retains the local account's network
  credentials; cross-machine isolation cannot be claimed from task scopes.
- Local unrelated WIP preserved (mechanic instruction, SSSF DB,
  catherine_agent_sdk and untracked ad.md); other machines' Git state not checked.
# Dad Email gateway release preflight — 2026-11-30 UTC

- Reviewed the existing entry point, mailbox package, and gateway patch on
  `dadscomputer`. The private source bundle at
  `/home/adamsl/dad-email-gateway-handoff.XR6Jyd/` passed checksum verification
  and the patch passed a reverse-apply check against the staged source.
- Current Dad-authenticated discovery still lists `dad-codex`, `dad-computer`
  and `dad-notes`. SSH on port 2222 reached both SQMC and the gateway and
  returned `Host key verification failed` on both. Source transfer and
  production registration await a verified SSH host key or an authenticated
  private channel to the authorized gateway maintainer.
- Passed 215 gateway tests with a temporary PHP CLI, including Dad-only
  discovery and task submission, owner refusal, and worker pinning. Also
  passed 16 Dad Email, 31 Dad Home, 20 worker scope, 9 Dad Notes worker,
  4 computer status worker, and 24 Post Office tests.
- Fresh ADW `38273f63` authenticated to SMTP and IMAP and opened INBOX
  read-only, confirming `a21ee780`. The Object Debugger records contact
  setup task `t_98d2d564435acf779e1a571e` as succeeded in ADW `dd5bd43a`.
  The machine worker is active. No email was sent, no credentials were
  transferred, and no gateway or local implementation was changed.
- After transfer, apply the reviewed patch with the Dad Notes principal and
  Dad machine worker pin described in `adws/dad_email/README.md`. Verify
  Dad's live registry and a no-send request, and verify live denial for
  other accounts and workers.

---

# Dad Email and Bridge worker recovery — 2026-11-30 UTC

- Dad’s machine worker was alive but its polls failed before the claim phase:
  `RuntimeError: machine lane: dad-email is not a post-office agent that takes Bridge work`
  (ADWs `564cf782`, `4aeaeb53`). The process started at 18:12 UTC,
  before the updated worker code and Post Office registry were written.
  Restarted only `agent-bridge-worker-machine.service` at 21:04 UTC.
- The worker now accepts Dad’s dedicated sender only for `dad-email`;
  existing Notes and other routes retain their established senders.
  Tests passed: 20 worker write/scope, 24 Post Office, 15 Dad Email.
  The live Dad supervisor reported 6/6 checks in a fresh dry run (ADW `f9350222`).
- Original tasks, with no resubmission: `t_a29753566b5617980abb5c93`
  succeeded and published through ADW `64beb1ff`; the worker claimed
  `t_98d2d564435acf779e1a571e` in ADW `dd5bd43a` (trace state: running). Connected MCP task
  status initially returned `not_found: no such task` for both IDs, so
  these observations came from the local Object Debugger trace. The existing
  contact task created Dad’s mode-0600 local contacts file; verified it contains
  exactly EG’s two approved primary addresses. Contact resolution passed in
  ADWs `9465ec30`, `e865b171`, `9a22f1b2`, `c4655331` and `503ac560`;
  unsupported entries were refused in `7541a505` and `ddf8f92b`.
- The root-owned helper is installed at `/opt/dad-email/run_helper.py`
  and enabled via `/etc/sudoers.d/dad-email`. The private state directory
  is owned by `dadmail` with mode 0700. ADW `5364b619` verified SMTP and
  IMAP authentication and opened INBOX read-only. No mail was sent.
- Dad source is under `/home/adamsl/agent_blocks/adws/dad_email/`, entry
  point `/home/adamsl/agent_blocks/adws/adw_dad_email.py`. The gateway
  edits are in `agent_bridge/gateway/src/{Bootstrap,GatewayApp,McpEndpoint,Policy}.php`
  and `agent_bridge/gateway/tests/client_scope_tests.php`. Dad source is
  untracked and gateway files are modified. Base `main` / `origin/main`:
  `4e736e4e45c74badd5e1a321fc138c751460d4c4`.
- Private, source-only SQMC handoff prepared at
  `/home/adamsl/dad-email-gateway-handoff.XR6Jyd/`: patch, runbook, base
  commit and verified checksums. Tailscale ping to SQMC passed. Its
  documented SSH port 2222 answered but returned `Host key verification
  failed.` The connected Bridge roster lists only Dad’s agents and lacks
  `dad-email`. Transfer awaits SQMC’s independently verified SSH host key
  or an authenticated private maintainer channel. The gateway maintainer
  still needs to review and register the private route, then verify live
  Dad/owner scope and the machine pin. No credentials were copied, no
  gateway changes were deployed, and no commit or push was made. The configured
  GitHub origin is public, so it was not used for the private transfer.

---

# Dad's Object Debugger deployment target - 2026-11-29

- Implemented `dad_object_debugger` in the existing Deployment ADW catalog on
  `dadscomputer` for EG's request `rq_c5102b2bd9f622b8c7fe8bb5` and staging task
  `t_33a4959b1ececce9a01d9d9f`. The allowlist covers just the existing embed JS
  and CSS and `object-inspector.service`. Tests and build matching gate the
  backup and release. Failed install, restart or health restores the backup.
- The inspector changes were already committed in `100a03d` before this turn.
  The running inspector and checkout share source hash `33bc5b42`, and both
  served assets match the preserved dashboard diff and rebuilt embed. The
  staged dashboard diff was unchanged. Ran 25 inspector, 71 UI and 20
  deployment tests, UI typecheck and both builds. Deployment status/health
  found zero differing files and four passing checks. A served-bundle DOM
  check clicked real failure markers for `14f2dd42`, `73665f9a` and `25f3e863`.
- No deploy or restart was invoked here. The Bridge deploy flag is absent.
  An authorized local operator with Node on PATH can run the commands in
  `adws/deployment/DESIGN.md` to record the already-live release and backup
  without a restart. A browser operator should verify the markers, lower-box
  detail and persistent historical selection after a refresh. A first
  catalog release backs up the current repaired pair.

---

# Dad's Object Debugger failure display - 2026-11-28

- On `dadscomputer`, actual run `73665f9a` at 5:52:22 PM Eastern had a
  published failed Bridge task (completed without changes), a successful SSSF
  session and 11 passed steps. The served embed showed success and no red
  marker. `14f2dd42` records a real step failure. `25f3e863` records a failed
  session with only passing steps and no recorded reason.
- Uncommitted fixes in `lancedb_memory/object_trace/` and the isolated
  `/home/adamsl/letta-code-debugger-fix` checkout. The inspector joins the
  failed task by exact ADW ID and sanitizes the sequence response. The embed
  shows clickable red failed returns or a red run marker, with detail in the
  existing console. The historical run stays selected.
- Verified 23 Python tests, 71 UI tests, typecheck/build and before/after DOM
  probes using the served bundle and the patched build with Dad's read-only
  trace data. The staged build gave the recorded reason for `73665f9a` and
  correctly showed the missing reason for `25f3e863`. No mail tasks ran.
- Live deployment is pending. Dad's `object-inspector.service` serves
  `/home/adamsl/the-factory/public/vendor/adw-run-sequence/`. The checked-in
  deployment catalog has no target covering that directory and service.
  Next action is EG review and approval for a narrow test-gated deployment
  target for those assets and inspector code. No commit, push, live edit or
  service restart was performed. Other machines were untouched.

---

# Sheila SSH to Dad - 2026-12-01 (BATI / SQMC / DAD)

- BATI and SQMC reached `dadscomputer` at 100.100.229.107 over Tailscale.
  Used SQMC's existing trusted admin login to install a BATI-only, forced
  OpenSSH command for Sheila's dedicated Ed25519 key and pin Dad's ED25519
  host key. Pi sandbox unchanged. See `agent_bridge/docs/SHEILA_DAD_SSH.md`.
- Sheila's Scratch ADW `b30a6a66` on BATI created a directory and file,
  edited/read it and transferred it both ways. Post Office
  `20261202T021259Z_70d7c88d_from_chatgpt-bridge`.
- After BATI worker restart (PID 1294364), Sheila copied and verified all
  of BATI's images tree: one ZIP, 44,826,624 bytes, SHA-256
  `2ba7ea2c912499ec50a261b72bc756fdfc3b10ce4282607cfd7631d09c7a6895`.
  BATI ADW `4d3a56b9`; Post Office
  `20261202T021451Z_2a83046c_from_chatgpt-bridge`. Both deliverables closed
  under `rq_a16545be8961918571dcf467` with no escalations. Original retained.
- Post-restart SQMC supervisor ADW `3f670bdb` closed probe request
  `rq_8b754391c19b4e2733cb18b2` for BATI ADW `603167f2` with reply
  `20261202T021519Z_b24dfe8d_from_request-supervisor`. The Object Debugger
  feed showed SSH, rsync and verification phases. Sheila operations,
  Bridge Worker and lane suites passed. No commit or push.

---

# Sheila and request supervisor - 2026-12-01 (BATI / SQMC)

- Live Gateway request `rq_efb844e028ef435e8933d682` closed with three original
  receipts after exact Sheila operation selectors replaced the ambiguous label
  matching. Echo correlation `20261202T004714Z_2d6a219d_from_sheila`; no replay.
- Deployed the request policy and tightly scoped supervisor credential on the
  Gateway (backups `sheila-reconciliation.9ZDL8A`, `sheila-supervisor.exjVzf`).
  Deployed the supervisor ADW on SQMC (backup `sheila-supervisor.VgEQiA`).
  BATI's machine worker restarted and polled with the Windows probe removed
  from the shared queue path. SQMC dashboard and timers remained active.
- Three supervisor assignments closed with correlated Post Office receipts:
  watch `90ae1933` / `t_4a2ca73343dae04abfaeeeb9`,
  triage `3ef3d495` / `t_636c729156e5380c4cdc049a`,
  source review `20ee2a4b` / `t_f386f2020222d4b7de2d669e`.
  Watch ADW `031e916e` passed 11/11 checks. Object Debugger live feeds
  showed the release, execution and reply records. Replaying the watch key
  read the same result without another dispatch.
- Dispatch an explicitly authorized read-only Sheila assignment on SQMC with
  `adw_machine_continue.py --sheila-key <stable-key> --title <title> --prompt-file <path>`.
  This uses the normal Gateway queue. Use `--retry-refused` once after
  correcting a pre-execution refusal. The ordinary timer keeps its existing
  idle-request behavior.
- Notes report `2026-12-01_sheila-adw-supervisor-repair.md` was read back
  through the dashboard. Completion report delivered to the BATI
  `chatgpt-bridge` Post Office inbox as `20261202T014718Z_08a2897c_from_codex`.
- Production PHP stage ran 196 pass, 3 fail (same 3 as baseline), SQMC
  supervisor tests 11 pass, BATI Bridge Worker and Sheila suites passed.
  BATI's bubblewrap test had one failure that did not reproduce on SQMC.
  No commit or push. BATI and SQMC have working-tree deployments; R46 untouched.
- Next diagnostic actions: inspect existing SQMC Window Scanner eSCL status
  and backend logs, and isolate Cashy's third MachineOps failure before
  treating its original mandatory check as passed. Both freezer filing paths
  under SQMC's Windows scanned_documents cabinet are proven by host hashes.

---

# Supervisor audit - 2026-11-28 (R46)

- Not fixed. Report: `agent_bridge/docs/SUPERVISOR_AUDIT_2026-11-28.md`. Traced ADW `67ae5c96` on SQMC.
- 23 open requests: 16 blocked, 7 labelled running with nothing executing. Nothing continues a request.
- EG approved: committed and deployed to the Gateway, SQMC and the SQMC dashboard (a5352b9, 8cbea33; letta-code
  2402d02b). New `request-followup.timer` on SQMC checks idle requests look-only and mails one daily summary.
- Alert fixes live: SQMC mails escalations (22bb432); dashboard marker keeps stalled requests visible (letta-code
  6f119ef6).
- Escalation mail now has its own 1-minute `escalation-mail.timer` (5367af7). Live proof: test request
  rq_ba1ab209 escalated 09:36, mailed 09:37 via SQMC gmail, then cancelled.
- EG: warn 2 min, escalate 3 min. Gateway deployed (50ac229, 210/210 on host; backup
  `~/agent_bridge_backups/RequestWatch.php.pre-3min`).
- Cleanup of 9 old requests: none closed. Only the opening client (ChatGPT) may close them; the close text was
  given to EG.
- Freezer + window seed-bag scans filed: BATI `~/file_cabinet/yard_work/` (6b251ae). Untracked
  `adws/*dad_home*` is another session's; not touched.
  Open: AUDIT-4 and 6 (Codex workspace, BATI sync and tunnel); BATI/DAD not updated.

---

# Live output re-verified on BATI - 2026-11-27 (Claude Sonnet, BATI)

- Pulled letta-code `4adef97f` (fast-forward, nothing local touched). Tests green on BATI: dashboard
  `test_live_activity` + route inventory (179), `dom-live-activity` (bun, 2), `live_activity/tests` (5),
  `agent_comms` live_output/step_tail/post_office/operations/claude_cli.
- Real probes (`adw_agent_task.py`, Claude haiku): events reached `adw_live_activity.py --after` across
  several polls before the final result (adw `810895d0`); a deliberately blocked `implement` probe ended
  `failed`, state `blocked`, exit 1 (adw `3abb5b87`). All three probe ADWs show in the Object Debugger feed.
- Supervisor events are now in the Object Debugger (letta-code `a1dfe4b7`, **pushed** to origin main, not
  deployed). Same `/api/live-activity` as the Terminal pane, no second reader: a Supervisors pane under
  the run's events with machine (this/SQMC/BATI/R46) and agent filters, an awake/asleep chip, gaps in plain
  words, and a switch keeping only records carrying the selected run's own id (ADW, task, Bridge task or request
  id). Read-only; clearing a run's terminal does not touch it. vue-tsc clean, vitest 67, dashboard Python 367.
  Rendered the built panel (happy-dom) with real BATI output: 302 records, state `asleep`. Not looked at in a
  real browser; SQMC/R46 reads over SSH were not exercised from the UI.
- Same commit lands SQMC's staged `execution_host` + "Dad's Computer Only" filter. No machine is enrolled
  (`REGISTERED_DADS_HOSTS` empty in `host-filter.ts`), so the filter says so.
- SQMC reconciled 2026-11-27: its staged copy was checked blob-by-blob (10 files byte-identical to `a1dfe4b7`,
  the rest a strict subset plus the supervisor work), backed up to `~/backups/letta-code-20261127/` on SQMC
  (`staged.patch`, `unstaged.patch`, `dashboard_html_unstaged.patch`), restored to HEAD, and fast-forwarded to
  `a1dfe4b7`. `dashboard.html` kept its own unrelated edits (startup guard, Plan for Today). Its other
  uncommitted work (alerts, remediation, plan-for-today) is not ours and was left as it was. Stashes untouched.
  SQMC's running dashboard has NOT been restarted: the new bundles are on disk, not served until it is.
- `adw_live_activity.py` ignores `AGENT_POST_OFFICE_ROOT`; probes must use the default root to be seen.
- Not done: SQMC dashboard restart/deploy (needs EG's yes), a browser look at the dashboard (BATI :8765 proxies to SQMC), the live end-to-end watch of an agent through the debugger on SQMC.

---

# Live agent output and supervisor log - 2026-11-27 (R46)

- Root cause of the empty Execute Task view: `adw_op_execute_task` and the bridge
  ADW logged nothing while waiting, and the Codex executor buffered everything
  with `communicate()`.
- False success: exit 0 meant succeeded. Codex also exits 0 on `turn.failed`.
  Now `agent_comms/outcome.py` judges write tasks, and a bridge write with no
  changed file or a failed check is FAILED.
- Live data: `task.progress` (may reach the gateway) and `task.output` (local
  only) in the post office log; `adws/adw_live_activity.py` reads it and the
  supervisor folder on any machine. `adws/adw_agent_task.py` runs a probe
  without the Bridge queue.
- Dashboard (letta-code): `/api/live-activity`, terminal lines, Supervisor log
  pane on the Terminal tab.
- Deployed: agent_blocks to SQMC and BATI; letta-code (4adef97f) is live on SQMC
  now that the other debugger work is committed (a1dfe4b7).
- Verified on SQMC production (:8765): real Codex task in the debugger, and a real
  Claude probe streaming into the Terminal tab before it finished, with the
  Supervisor log showing BATI, SQMC, R46 and DAD.
- Categorizer LLM card (rol_finances 139bd02, 0ffcdcb): retired gpt-5.4, no
  Anthropic key (now the Claude CLI), and CLI tiers dropped their final answer.
  All three tiers categorized for real on SQMC; card reads up.
- Waiting on EG: `codex login` on R46 (also mom's fallback account), Gmail
  re-sign-in on R46.

---

# Git checkpoint for R46 - 2026-11-26

- Added `terminal-saver.sh` as a standalone Linux terminal screensaver.
  Bash syntax and timed output were verified, including clean exit on TERM.
  Run `./terminal-saver.sh` from the repository root.

- BATI prepared the three repositories on main for the next R46 session.
  This checkpoint includes the failure-triage service path fix and runner docs.
- The letta-code debugger feed suite passed all 13 tests on BATI.
- rol_finances commit `68f3665` renames the 2025 workbook with identical contents.
- Local runtime traces, the temporary WebSocket script, the memory ignore file,
  and incoming scans stayed in the BATI working trees.
- Next on R46: check each checkout for local edits and fast-forward from origin
  where possible before starting the R46 work.

---

# Failure triage debugger - 2026-11-25

- The failure-triage unit started one directory below the repository root,
  putting SSSF events in `adws/adws/adw_data/sssf.db`. The installed unit on
  SQMC now starts from the repository root.
- SQMC's live object-debugger proxy returned all five phases for both
  `7bb22989` and `83dfd120` after the dashboard gained a read-only fallback
  for historical runs. The dashboard feed suite passed all 13 tests.
- Verified the installed command resolves the primary database path.
  The next routine timer execution can confirm the first new primary trace.
- Source changes are in the BATI and SQMC working trees. Unrelated changes
  were preserved. Rosemary46 was outside this fix.

---

# Mazda finance under OMAPS - first increment - 2026-11-15

EG's task: rewrite all Mazda finance processes as interface-based ADWs,
deterministic first. **Not complete.** One workflow is built; nothing is cut
over. The single record of status is
`/home/adamsl/rol_finances/architecture/COVERAGE_MATRIX.md` -- read it first.

- New here: `adws/adw_interface_finance_intake.py` (+ `test_finance_intake_adw.py`,
  4 pass on Win11 with `~/rol_finances/.venv/bin/python -m pytest`). It wraps
  the ten phases of `rol_finances/finance_app/intake` with `MonitoredSssfPhase`.
  The phases run without the ADW; the ADW only makes them visible.
- Dashboard (`letta-code` cce87189, deployed and restarted on Win11): a second
  intake engine, off. Switch: `~/.mazda/intake_engine.json`
  (`{"engine": "finance_workflow"}` / `{"engine": "mazda_agent"}`), no restart.
- Verified: unit tests (rol_finances 68, dashboard 4240 with one unrelated
  `pipecat` import failure on Rosemary46 only), live read-only lookups, and a
  read-only 150-receipt comparison. **Not verified:** any real scan through
  the new engine; any write by it; the debugger showing a real run.
- Cutover is blocked on EG's category decision (matrix, "Comparison"): the
  vendor map's category differs from the stored one on 67 of 100 receipts.
- `agent_blocks/mazda/` stubs were not used; the finance code lives with the
  finance application. No RSI/Sydney pilot code was found on any machine.
- Machines: Rosemary46, Win11 (SQMC) and BATI all on main. Unrelated local
  changes on Win11 and BATI were left alone.

Next action: matrix section "Next concrete actions", item 1.

---

# Scala debugger integration - 2026-11-13

User asked to wire Scala into the live Vue debugger and scan the document on
the freezer scanner. Completed on DESKTOP-2OBSQMC over SSH port 2222.

- Scala's filing ADW now wraps its seven existing phases with the reusable
  `adw_modules.monitored_phase.MonitoredSssfPhase` decorator. It preserves
  params, the original handle, results (including skipped work) and exceptions.
  All instances are constructed up front; ExitStack closes unreached monitors.
  Cleanup explicitly describes the monitor scope, not business resources.
- Shared SSSF event adapter/port moved to `adw_modules/debug_events.py`;
  pilot imports remain compatible. Dashboard defaults include
  `adw_interface_scala_file_scan` alongside `adw_debug_pilot`.
- Tests: pilot/monitor 11 passed locally; Scala 24 passed on both machines;
  dashboard feed 9 passed on Win11. Scala CLI tests now isolate their DB and
  runtime folders and assert the seven complete debugger lifecycles.
  Scala's existing failed-Haiku async test emits unawaited-coroutine warnings;
  its suite passes. Win11 memory venv lacks pytest, so the monitor pytest
  suite was run locally through uv rather than installing packages.
- Dashboard restarted at 20:56:24 EST. Feed names include Scala and pilot;
  Executor health remained ok. No watcher restart was needed: it starts a new
  ADW process for each document.
- Real POST /api/scanner-scan {"scanner":"freezer"} captured one page at
  20:58 EST, scan_id `scan_01M7BWCNE2Y6AKCATQRKX4DZ2R`.
  Staged `scan_freezer_1794621489296204548_353158c92a75.jpg` was picked up by
  the normal Scala watcher after settling. Run `cfac6100` (20:58:32-34 EST)
  filed it to `documents_511/probate` by rules with confidence 0.97.
- Live headless Chrome verified running/waiting columns, final success,
  all seven construction/start/end/cleanup events, real event log rendering,
  phase selection and All events, with zero page errors. Feed has 89 Scala
  events. Evidence on Win11: `/tmp/scala-debugger-verification.json`,
  `/tmp/scala-debugger-live.png`, `/tmp/scala-debugger-selected.png`, and
  `/tmp/scala-freezer-scan-result.json`. No second hardware scan was started.

To view it: dashboard Terminal -> Follow live; latest Scala run `cfac6100`.
A previously pinned failed pilot can otherwise keep the old run selected.
Unrelated WIP and existing runtime artifacts were preserved.

---

# Deployment checkpoint - 2026-11-13

User approved: "yes, commit, push and deploy everything."
Completed the dashboard/debugger work and all pending dashboard source changes,
including Terminal/navigation, ADW alerts and attachment printing dependencies.

- letta-code: `552840e0` (dashboard source + fixes), `daee941e` (rebuilt bundle),
  committed and pushed to main. BATI and Win11 are both at `daee941e`.
- agent_blocks: `9f02fc6` (pilot), committed and pushed to main; deployed to
  Win11. This checkpoint is a subsequent documentation commit.
- Live dashboard restarted at 2026-11-13 20:20:42 EST, PID 2961464.
  `/api/adw-debugger/feed` returned ok=true with real events and a 120 s timeout.
  Served JS exactly matched the built file (SHA256
  `ce9075f397c54be86bd87d95435919221b7882181471ae5b16b8b168f361d40b`).
  Executor `/health` returned ok=true after restart; no extra launch was needed.
- Verification: full Python suite 4216 passed / 4 skipped; JS suite 3047 passed /
  2 skipped (re-run after lint fixes); UI 49 passed; pilot 8 passed; UI build,
  vue-tsc and repository tsc passed. Commit hooks passed without bypass.
- Packaging repair: exclude generated `dashboard/js/adw-debugger/**` from Biome,
  matching the repository's generated-output convention. Separate source
  assignment expressions and use matchAll for navigation regex iteration.
  Commit-hook formatting applied to staged source; bundle rebuilt afterwards.
- Live Chrome placement + success smoke test: 2/2 passed on retry, run
  `okfq0yp7`. First attempt reproduced the previously documented first-load
  timing flake: early waiting columns were missed, but the run completed and
  the final success rendered. This is still an intermittent test limitation,
  not a clean first-attempt acceptance. Logs on Win11:
  `/tmp/codex-dashboard-deploy-e2e.log` and
  `/tmp/codex-dashboard-deploy-e2e-retry.log`. Two new pilot sessions retained.

No approval remains for the completed deployment. Existing unrelated changes
were preserved: Win11 voice_latency.json, mechanic_instruction.txt,
adw_interface_browser_open.py and catherine_agent_sdk; BATI runner.md,
lancedb_memory/.gitignore and stray SQLite sidecars. No logs, database files,
credentials or nested-repository changes were committed. The older conflicted
patch and test artifacts were retained. Rosemary46 was not contacted.
Win11's identical untracked pilot files were compared byte-for-byte to origin,
then backed up under `/tmp/codex-pilot-pre-pull-jlv6439n` before fast-forwarding.

Next work, if requested: isolate the first-load browser timing flake. No
functional dashboard or debugger deployment step remains outstanding.

---

# Latest checkpoint - 2026-11-13

## Codex continuation - 2026-11-13: full dashboard suite verified

Continued `mailbox/handoff_2026-11-13_adw_debugger_and_dashboard_tests.md`.
Worked from DESKTOP-SHDBATI against DESKTOP-2OBSQMC over SSH port 2222.
No additional production edits were needed; the four existing fixes passed.

Verified this shift on Win11:
- Full dashboard Python suite: **4216 passed, 4 skipped, 91 warnings**, 143.96 s.
  Command: `.venv/bin/python -m pytest -q -p no:cacheprovider tests/`.
  Log: `/tmp/codex-dashboard-20261113-tests.log` on Win11.
- Dashboard JS: **3047 passed, 2 skipped, 0 failed** (`bun test js/tests`).
  Log: `/tmp/codex-dashboard-20261113-js-tests.log` on Win11.
- Debugger UI: **49 passed** (`bun run test`); `bun run typecheck` passed.
- Pilot: **8 passed** on BATI using the DESIGN.md `uv run` command.
  BATI's memory venv lacks pytest; it was not modified.
- `git diff --check` passed on Win11 letta-code.
- `/tmp/lc-head` is absent and no longer registered as a worktree.

The prior shift's 10/10 browser acceptance results remain prior-shift evidence;
no new live pilot runs or browser acceptance scenarios were run this shift.
Dashboard service is active; no restart, commit, push, database cleanup, patch
removal, or cross-machine synchronization was performed.

Review patch (four test-fix paths only):
`mailbox/dashboard_fix16_review_2026-11-13.patch` on BATI.
The four paths remain those listed in the original handoff.

Commit dependency discovered: the debugger mounts above `#terminal-stream`,
but the Terminal tab, stream, boot module, CSS and navigation are themselves
uncommitted work. A debugger-only commit against current HEAD would lack its
mount target. Account for that dependency before committing the debugger.
Shared `dashboard.html` and `http_app/get_routes.py` include unrelated work.
The repo pre-commit hook can rewrite staged files; do not blindly stage whole
shared files or run that hook against partially staged shared files.

Observed Git state (no fetch/pull): BATI agent_blocks main `78a8b3f`, Win11
agent_blocks main `0f9ae34`; Win11 letta-code main `0fa0cb94` with mixed WIP;
BATI letta-code was clean. Rosemary46 was not contacted this shift.
The referenced sync-all skill was not found in searched skill stores; no sync
was attempted. Preserve existing changes on both machines.

Next action: obtain the approval expressly reserved by the original handoff
for committing the four-file dashboard fix and restarting the live dashboard.
A restart activates concurrent edits and kills the Executor, which then needs
restarting. Debugger commit needs the Terminal dependency resolved first.
Keep the old conflicted patch, pilot DB sessions and E2E artifacts pending the
user's cleanup decision.


---

# Handoff — current checkpoint

**Shift:** Claude (Opus 5), ending 2026-11-08
**Box:** `DESKTOP-2OBSQMC`, WSL2 Ubuntu-26.04, user `adamsl`, `/home/adamsl/agent_blocks`, branch `main`
**Next reader:** Codex / ChatGPT / Claude / Toyota — read `AGENTS.md` first, then this, then the report it points at.


## Cashy on R46 over the Bridge — verified live to the login page (2026-11-11)

ChatGPT and Toyota can drive Cashy on **R46** (Mom's Windows computer, hostname `Rosemary46`) through the
Bridge: agent and workspace `cashy-r46`, prompt `{"cashy":"status","machine":"R46","session":"r46-bridge"}`.
Read `agent_bridge/docs/CASHY_R46.md` for every call, polling, and what to do after EG says "I'm logged in".

- **Gateway (deployed):** `WorkerPins.php`. `worker_pins` in `bridge.php` offers `cashy-r46` only to R46's
  worker token, and a cross-pin claim gets 409. The `cashy-r46` agent is seeded with `bin/migrate.php`.
  Rollback copies are in `~/agent_bridge_backups/pre_pins_20261111_191544`.
- **R46 worker (running):** `agent-bridge-worker-machine.service`, `--lane machine`, worker id
  `wsl-rosemary46-machine`. It runs `CashyMachineAgent`, which refuses a task naming any other machine. The
  actor is the Bridge sender, never `user`.
- **Live tasks:**
  - `status` (t_f2edf22a933bd6442b59e8bd)
  - a wrong-machine refusal (t_bc049199db5a59378ea2e3c3)
  - `open_bank fifth_third` (t_7e168f50f91e465494cbe415, then t_4ea3b3b731f8dc354c9a5260 after the domain fix)
  - `status` (t_bcc5e26dad81c4dafe568ea2): `awaiting_user_login`, tab `59A58533D342448FFCB91DB15DBF452A`,
    `secure.53.com/olb/login`, title "login - Fifth Third Bank", and the window is visible in R46's Console
    session. The repeat `open_bank` reused the same tab.
- **Fixes from the live run:**
  - `cdp_browser` waits out "Cannot find default execution context" on a just-opened tab.
  - `open_bank` now waits for the bank's own domain and fails on a look-alike. Before, it had reported ready
    from Fifth Third's `about:blank` redirect page.
- **Not yet done:** `logged_in` and `list_options` after a real sign-in. Those wait for EG. Toyota's path to
  `cashy-r46` has no route of her own yet.

## Browser downloads ChatGPT can look at — verified live through MCP (2026-11-08)

ChatGPT can now save a file from a web page and look at it: `browser_download` -> `browser_view_file`
(`browser_downloaded_files` lists earlier ones). The whole path, ChatGPT -> MCP -> worker -> ADW -> Chrome ->
verified file -> rendered pages -> gateway -> ChatGPT, was tested through the live MCP endpoint, not only offline:
both PLATS-38123 TIFFs (349.21 KB and 225.31 KB, checksums matched on disk, pages viewed: the 1874 Fralick's
Addition plat), a PDF from a link that opens in Chrome's viewer, a duplicate (`0337201 (2).tif`), and two
failures. Details, md5s and rollback: `agent_bridge/docs/BROWSER_CONTROL.md` ("Downloads ChatGPT can look at")
and `agent_bridge/docs/DEPLOY.md`. Two fixes came out of the live run: a click on a tab Chrome is not drawing
(`visibilityState: hidden`) now uses `this.click()`, and a PDF that opens in the viewer is saved from it.

## ChatGPT relay — rebuilt here, and reachable by all three callers

The old relay was `~/letta-code/browser_tools/browser_server.py` driven by hand with `curl` (or by
`~/server_tools/relay_message_to_chatgpt.py`). It is now `adws/adw_chatgpt_relay.py` over
`adws/chatgpt_relay/`, and three callers reach the **same** ADW -- me, ChatGPT over the Star Trek Bridge,
and Toyota. `browser_server.py` and the Chrome in front of it are unchanged; what was rebuilt is everything
on this side of its HTTP.

Read `adws/chatgpt_relay/DESIGN.md` first -- it names every GoF pattern and where it lives, the five rules
that are enforced at every layer, and the two numbers that were measured rather than chosen.

| layer | file | state |
|---|---|---|
| the operations | `adws/chatgpt_relay/` | **verified live.** `relay.ask` 7/7 phases, ADW id `5ea1a596`, `bati says: RELAY OK`, `settled: true` |
| the ADW | `adws/adw_chatgpt_relay.py` | same run |
| the worker agent | `lancedb_memory/agent_bridge_worker/chatgpt_relay_agent.py` + `adapters/chatgpt_relay_process.py` | 14 offline tests pass; **registered and running** -- `~/.config/startrek_relay/enabled` exists and the worker was restarted at 23:11 on 2026-11-07 (it created `adws/adw_data/chatgpt_relay/workspace/`, which only happens inside that flag's branch) |
| ChatGPT's door | `agent_bridge/gateway/src/RelayTools.php` (nine `chatgpt_*` tools) + `Bootstrap.php`, `McpEndpoint.php` | 13 gateway tests pass (131 total, 0 failed); **not deployed to the host** |
| Toyota's door | `receptionist_team/bridge_client/relay_plans.py`, `agents/bridge_chatgpt/`, `tests/test_bridge_chatgpt_route.py` | 101 offline checks pass; **no live run through her** |
| my door | `~/.claude/skills/chatgpt-browser-relay/SKILL.md` | rewritten to run the ADW; the raw HTTP table is kept only for debugging the relay itself |

So: the relay works, the worker will now accept a `chatgpt-relay` task, and two of the three front doors
are built and tested but have never carried a real message. Don't report either as verified.

**Two things to finish, in this order.**

1. Deploy the gateway files -- `RelayTools.php`, and the modified `Bootstrap.php` and `McpEndpoint.php` --
   plus an `agents` entry for `chatgpt-relay` with workspace `chatgpt-relay` (one name, used as both; see
   DESIGN.md's last section for why). Established procedure: scp with a backup under
   `~/agent_bridge_backups/`, `php -l` under ea-php83, restart the worker. **This is outward-facing and
   needs EG's yes first** -- I did not do it.
2. One live message each way: ChatGPT asking a session something, and Toyota's `bridge_chatgpt` route.

**Known, not fixed:** `receptionist_team/tests/test_latest_user.py`'s prompt-budget check fails --
Toyota's system prompt plus `LIVE_CAPABILITIES` is 13341 characters against a 12500 ceiling. It was already
over at 13002 before this work; `bridge_chatgpt`'s roster blurb added 339. The ceiling is real (Groq's 8000
tokens *per minute*), so the fix is trimming her prompt, which is its own job.

## browser.download — now works from the Bridge worker, not only from a shell (2026-11-08)

**Objective:** EG said "we need downloads to work for sure. fix that and anything else. Also deploy after
that fix," then redirected the design to a **dedicated download ADW** rather than overloading `browser.click`.

**What changed, as its own operation (`adws/browser_control/downloads.py`, `browser.download` /
`browser_download` / `adws/adw_browser_download.py`):** `browser.click` now refuses a link that saves a file
and names `browser.download` instead (`use_instead`, `saves_file` in the refusal) -- so the other thirteen
operations never gain the power to write files to EG's disk.

**Three real causes, found only by comparing a systemd user service's environment against a login shell's --
invisible to every offline test:**

1. **No Windows PATH inside `agent-bridge-worker.service`** -- `shutil.which("cmd.exe")` was `None`. Fixed by
   `CMD_EXE_PATHS` naming where cmd.exe lives on any Windows install (`adws/browser_workflows/playback/download_directory.py`).
2. **No `WSL_INTEROP`** -- WSL hands each *login shell* its own interop socket; a systemd user service has
   none, so cmd.exe exited 1. Attaching to an already-open tab is plain HTTP and needs no interop, so nothing
   had called `WslInteropLink.ensure()` on that path. Fixed: `Download.perform` now calls
   `self._plane.link.ensure()` before resolving the folder (`adws/browser_control/downloads.py`), the same
   check `browser.open` already does before launching; `download_directory.py` keeps a simpler
   `/run/WSL/1_interop` fallback (`interop_environment()`) for callers with no `WslInteropLink` (Cashy, playback).
3. **Chrome overwrites a same-named download** instead of adding "(1)" -- so a repeat download left the folder
   looking unchanged and was honestly reported as "no file arrived" over a file that actually landed. Fixed:
   `FolderDownloadWatcher` in `adws/browser_workflows/playback/downloads.py` now snapshots a `stamp()` (name +
   size + mtime) per file instead of a bare name, and a file counts as finished only once its stamp stops
   moving for one poll -- so a truncated in-place rewrite is never handed back as the download.

**Tested:** 9 new tests added (`browser_workflows/tests/test_downloads.py`, `browser_control/tests/test_downloads.py`,
plus a `FakeLink.ensured` call counter in `test_operations.py`). Full suites green: `browser_control` +
`cdp_browser` 115 passed/2 skipped, `browser_workflows` 117/5, `cashy` 37/3, `agent_bridge_worker` +
`receptionist_team` bridge-browser route 228, gateway PHP 132/0.

**Deployed and verified end to end through the live gateway**, not only locally: the local re-download of an
already-present file (the overwrite case) reported `Saved python-3.15-docs-text.zip (4757.7 KB) to
C:\Users\NewUser\Downloads\BrowserRecorder.` (adw `05ec5aa7`), and the same request through the Bridge --
task `t_1e691faa592d251616670096`, adw `8255e094` -- came back `state: succeeded`, `ok: true`, `verified: true`,
4,871,863 bytes, head `504b03040a000000`. `tools/list` on the live gateway now shows 45 tools, 15 of them
`browser_*`, including `browser_download`.

Docs updated to match: `agent_bridge/docs/BROWSER_CONTROL.md` (verification rows + the three causes),
`agent_bridge/docs/DEPLOY.md` (new "2026-11-08 -- the ChatGPT relay and browser downloads" entry, with the
backup path and host test counts), `.claude/skills/browser-form-control/SKILL.md` (download example section).

**Not yet done, flagged rather than performed:** host cleanup of `~/deploy_20261108_src/`,
`~/deploy_20261108_tests/` and `~/agent_bridge/gateway.old_20261108` (the real backup,
`~/agent_bridge_backups/pre_relay_download_20261108_084900`, stays). Two things EG should know: `poll_settings.json`
now has `active_hours: null`, so workers poll round the clock (~1440 GETs/day vs. ~900), narrowable from the
dashboard's Poll Settings tab; and a 4.8 MB test zip is sitting in `C:\Users\NewUser\Downloads\BrowserRecorder`
from these runs.

**Still not verified -- do not call it so:** neither ChatGPT's nine `chatgpt_*` relay tools nor Toyota's
`bridge_chatgpt` route has carried a real message. The Michigan `.tif` still cannot be the first live
`browser.download` run -- Accela's attachments panel is empty for an anonymous session, so EG has to sign in
first (see below); the probate deed is untouched.

Committed and pushed to `main`: `18eb6f6` (the operation) and `97d30b1` (the Bridge-worker fix). Three
pre-existing dirty paths were left alone on purpose, as before: `adws/adw_data/mechanic_translator/mechanic_instruction.txt`,
`adws/adw_interface_browser_open.py`, `catherine_agent_sdk`.

## Michigan plat diagnostic — the "More Details" ambiguity, and the empty attachment list

The work order: ChatGPT could read the Accela OLSR record `PLATS-38123` ("FRALICK'S ADD.") through the Bridge but
could not press **More Details** ("ambiguous", three tasks spent on it), and a fresh read of **Attachments**
returned upload rules and no filenames. Commit **`ea4d1ca`**.

**Confirmed cause of the ambiguity.** The real control is **`a#lnkMoreDetail`** — an icon anchor with **empty
text**, `title="Expand More Details"`, `href="javascript:void(0);"`, calling
`ControlDisplay($get("TRMoreDetail"), $get("imgMoreDetail"), …)`. The visible words "More Details" belong to a
*separate* `span#ctl00_PlaceHolderMain_PermitDetailList1_lblMoreDetail`. Twelve elements on the page contain that
text and four match it exactly, so click-by-text can never resolve to one — and the one element that has to be
pressed carries none of the text at all. Taking the first match would press a heading and report success.

**Confirmed cause of the second failure.** `a:has-text('More Details')` is a **Playwright** selector, not CSS.
`document.querySelectorAll` raises `SyntaxError`, and `CdpWorkflowBrowser.find()` catches `exceptionDetails` and
returns `[]` — so an invalid selector is indistinguishable from "nothing matched". That is why it read as "none".

**Confirmed cause of the invisibility.** `div#tab-record_detail.record-tab-content` was `display: none` — it is
not the active tab panel. Every ancestor was 0×0, `body_text()` uses `innerText`, so the panel's 9,749 characters
were unreadable, and the resolver rejects zero-size elements, so even a correct selector refuses until the panel
is shown. The Record Details tab link itself lives in a `ul.dropdown-menu` with `display:none` under the visible
`a[title="Record Info menu, press tab to expand"]` — a two-step: open the menu, then the tab.

**What changed.** Two files, both in the existing ADW, no new mechanism:

- `adws/browser_control/operations.py` — `Click.perform`'s refusal now appends a new `_targeting_hint`, which
  reads the page's own `form_controls` and **names the candidates with their selectors**. `ambiguous`, `hidden`
  and `zero_size` are the same mistake (the words name several things, or the thing is in the page but not on
  it), so they get the same answer: run `browser.form_controls` and aim with the selector it reports. The loop
  ChatGPT got stuck in was that the refusal said "ambiguous" and never said what to do next.
- `adws/cdp_browser/forms.py` — `FORM_CONTROLS_JS`'s selector gained `a[onclick]`. Accela's "Record Details" tab
  anchor has no id, so `form_controls` could not see it, which made the control that reveals a whole panel
  impossible to find by any supported route. The pre-existing `acts` test still drops anchors that are only
  navigation, and `cssFor` already emits `a[title="Record Details"]` for it.

**Focused tests:** `cd adws && uv run --quiet --with pydantic --with pytest --with aiohttp --with selenium pytest
-q browser_control/tests cdp_browser/tests` → **95 passed, 2 skipped** (was 92/2). Three new tests cover the
ambiguous path, the hidden path, and that a plain "found nothing" gets no targeting lecture.

**Acceptance 1 — met, with ADW evidence.** Record Info menu (`aa19790c`) → Record Details (`7c690ef0`) →
`#lnkMoreDetail` (`ed5fed1c`, `verified: true`); the toggler flipped to "Collapse More Details" and
`TRMoreDetail` from `display:none` to `table-row`. Then `#lnkASI` (`b67a0748`), `#lnkParcelList` (`a659ef4f`),
and `browser.read` (`bf686264`, 1080 chars) returned: **County KENT**, Subdivision **FRALICK'S ADD**, Section 31,
Town 07N, Range 11W, Index Code 3372, **Number of Sheets 0**, "No parcel information".

**Acceptance 2 — verified against the rendered page; this is NOT a Bridge limitation.** With `tab-attachments`
active (`display:block`, class `show`, rect 1003×286, `ready: complete`, `pendingAjax: false`, no spinner), the
panel holds only the section header, the upload rules and the upload widget. `attach.tables` was empty, `fileRows`
was 0 page-wide, and the two links Accela renders when documents exist — `#lnkViewRecordDocument` and
`#lnkViewPeopleDocument` — are both server-rendered with class `ACA_Hide` and `display:none`. Neither of the
record's two Reports is a plat image.

**Hypothesis, kept separate.** The session is **anonymous** (`#ctl00_HeaderNavigation_btnLogin` present, no
logout, `$.global.isAdmin === false`). A survey of **10 distinct OLSR plat records** found the identical hidden
state on every one. So the DOM **cannot distinguish** (a) the state attached no scans to these records from
(b) ACA hides attachments from signed-out visitors. The decisive test is to sign in — **EG's step**: no agent
here types a credential into a page.

**Acceptance 3 — no plat image is reachable by this route, with negative evidence.** The MI_Plats ArcGIS
ImageServer (`imagery.michigan.gov/server/rest/services/MI_Plats/ImageServer`) returned `features: []` for
`UPPER(Name) LIKE '%FRALICK%'`, and for `%KENT%` only `kent_Rockford_Plat_1996.ers`. Official routes:
**Kent County Register of Deeds**, 300 Monroe Ave NW, Grand Rapids, (616) 632-7610, online records back to
30 Jan 1874 — that is where Liber 4 of Plats, Page 31 lives; and **LARA OLSR**, 517-241-6321 /
bccolsr@michigan.gov. Note Michigan's own ACA Plat Data Search guide documents the download route as exactly
"Record Info → Attachments" — the path that is empty here.

**Acceptance 4 — the transport was never the defect.** "given:text=More Details: ambiguous" is the
`RankedElementResolver`'s own message, so ChatGPT's connector reached the ADW correctly. Both workers are live:
`agent-bridge-worker.service` and `agent-bridge-worker-express.service` active/running. **Toyota: still no live
run** — her `bridge_browser` route remains implemented + 110 offline tests, tracked separately as before.

**Acceptance 5 — partially resolved, and the deed stays untouched.** County **KENT** matches the deed;
"FRALICK'S ADD" matches "FRALICK'S ADDITION"; Section 31 corroborates tax parcel 41-14-**31**-404-015. But the
record states **no liber/page anywhere**, so **"Liber 4 of Plats, Page 31" is not confirmed** and PLATS-38123
remains a *candidate* — the search returned **8 distinct Fralick plats** (PLATS-55826, 66207, 66208, 1698, 38123,
38147, 37113, 47886). `~/notes/2026-11-03_draft-personal-representative-s-deed-of-distribution.md` was **read
only**; its `[VERIFY: … "ACCORDING TO THE RECORDED PLAT THEREOF"]` highlight is deliberately left in place.

**Remaining limitations.** (1) The sign-in question above. (2) `browser.click` on a record-number link reported
`ok` with an empty `moved_to` and did not navigate (`7a540262`); those anchors are plain hrefs with no onclick and
no target — worked around with `browser.navigate`, root cause not yet established (likely the element was out of
view when the synthetic click was dispatched). (3) **Side effect to disclose:** tab 1's UI state changed — More
Details, Application Information and Parcel Information are now expanded (the panel was returned to Attachments,
its original active tab) — and tab 4, originally `about:blank`, now holds an Accela record page.

## Previous checkpoint — Bridge browser form controls

## Objective and acceptance

"Fix Star Trek Bridge browser controls — dropdowns and form fields," so **ChatGPT can operate website forms
through traceable ADWs.** Accepted when ChatGPT, through its own connector, can list a page's form controls,
set a dropdown, type into a field, submit with the page's own button, and read the result back — with every
step an ADW run that has an id, a lifecycle log and an object trace, and with passwords and file choosers
refused rather than worked around.

## What changed, and what was actually demonstrated

Three new operations (`browser.form_controls`, `browser.select_option`, `browser.fill`) plus three closed gaps:
a dropdown the **site draws itself** (open it, click the item), a field that **takes no typed keys** (a date or
masked input, told its value through the prototype setter so a framework notices), and a field that
**reformats** what it is given (now a success with a note, not a mismatch). Two refusals stayed refusals on
purpose: credential fields and file choosers.

The full report — reused parts, the two opposite kinds of dropdown, every failure `cause`, the safety rules, the
environment table, and a row-by-row planned → implemented → tested → deployed → **verified end to end** ladder —
is **[`agent_bridge/docs/BROWSER_CONTROL.md`](agent_bridge/docs/BROWSER_CONTROL.md)**. Read that before changing
any of it. The agent-facing loop is `.claude/skills/browser-form-control/SKILL.md`.

Verified 2026-11-07, re-checked while writing this:

- Suites green: `adws` **92** (`uv run ... pytest -q browser_control/tests cdp_browser/tests/test_cdp_unit.py`;
  note `lancedb_memory/.venv` has no pytest), worker **21**, gateway **118 passed, 0 failed** — locally **and**
  on the host.
- Deployed to the gateway host with a backup first (`~/agent_bridge_backups/browser_tools_20261108T001059Z/`);
  `md5sum` of the two PHP files is identical on both sides today; `php -l` clean under ea-php83; worker restarted
  and `active`.
- **End to end through ChatGPT's real MCP connector:** `tools/list` → 35 tools including the three new ones;
  `browser_form_controls` (task `t_e584e40c5345f2257fa294ea`, adw `bf9a03f4`) and `browser_select_option` on a
  site-drawn combobox (task `t_a48c153161dfea200262b2af`, adw `3c3a7b8a`) both `verified: true`.

Not demonstrated, and not to be claimed:

- **Toyota's form route is written and tested offline, but has never reached a real page.**
  `receptionist_team/bridge_client/browser_plans.py` (one Plan per operation, same shape as `notes_plans.py`),
  the `bridge_browser` specialist, her `agents/bridge_browser/` folder, and 110 offline checks in
  `tests/test_bridge_browser_route.py`. Same Bridge agent, worker and ADW ChatGPT drives -- a second caller, not
  a second mechanism. Not to be called verified until one live run goes through her. ChatGPT and Toyota are
  still tracked separately for this reason.
- **No live run of a date / masked / `maxlength` field.** Covered only by CDP-boundary unit tests; no public
  https page with a native `<input type=date>` outside an iframe was found, and `checked_url` forbids
  `file:`/`data:` so one could not be authored.
- **ChatGPT must refresh its connector** to see the three tools. The server already serves them. Nothing else is
  pending on our side.
- **No escalation threshold** is configured for a stuck or failed browser task — each call just returns
  `ready=false` and a task id after `browser_wait_seconds` (default 20). Gap recorded in the report with the
  next action.

## Git synchronization (re-checked 2026-11-08, end of this shift)

Repo: `agent_blocks`, intended branch `main`, intended remote commit **the tip of `origin/main`**. Hashes in the
table below were true at the time given and go stale the moment they are written -- re-run
`git fetch origin && git rev-list --left-right --count origin/main...HEAD` on each machine rather than trusting
one of them.

| Machine | Role | Path / context | Branch | HEAD | vs `origin/main` | Dirty | Checked |
|---|---|---|---|---|---|---|---|
| `DESKTOP-2OBSQMC` (EG) | development + bridge worker + debug Chrome | `/home/adamsl/agent_blocks`, WSL2 Ubuntu-26.04 | `main` | `ef8ec9d` | **level, pushed** (2026-11-08 evening) | 3 **pre-existing, deliberately untouched** files: `adws/adw_data/mechanic_translator/mechanic_instruction.txt`, `adws/adw_interface_browser_open.py`, `catherine_agent_sdk` | this shift |
| `DESKTOP-SHDBATI` (BATI Win10, Letta agents server) | Letta server + ChatGPT relay + maps tool | `/home/adamsl/agent_blocks`, WSL on that box, reached via `ssh desktop-shdbati` | `main` | `ef8ec9d` | **level** -- pulled `--ff-only` 2026-11-08 evening | clean | this shift |
| `Rosemary46` (Mom's) | -- | `~/agent_blocks`, WSL at tailscale `100.72.34.38`, **sshd on port 2222**, reached via `ssh 100.72.34.38` (the `rosemary46-24` alias refused on port 22 -- use the `100.72.34.38` host block, which already carries `Port 2222`) | `main` | `ef8ec9d` | **level** -- pulled `--ff-only` 2026-11-08 evening | clean | this shift |

**Update, 2026-11-08 evening:** all three checkouts were pulled to `ef8ec9d` and measured level (`0 0`); the
paragraph below is the earlier state.

**Verified vs pending, stated plainly.** EG's box is verified level with `origin/main` and pushed (`97d30b1`).
Both other machines were **reached and read this shift** -- their branch, HEAD and dirty count are measured,
not assumed -- and both are now **13 commits behind** (up from 2 at the last check: the ChatGPT-relay work,
the Accela frame-reading fix, and this shift's `browser.download` work all landed since). Nothing was pulled
on them. `git -C ~/agent_blocks pull --ff-only` on each closes it. Nothing is running out of either checkout
that these commits affect, so being behind is not currently breaking anything -- but it is growing, not
shrinking, and should be pulled rather than left for a future shift to re-discover.

Two things about reaching them:
**Rosemary46's sshd listens on 2222**, which `~/.ssh/config` records for `100.72.34.38` — port 22 there is
genuinely refused, so that is not a surprise default. And the first ssh after an idle period often times out
while tailscale sets up a path — this shift `tailscale ping rosemary46-24` **timed out entirely** ("no reply")
yet the second ssh attempt connected, so a failed tailscale ping is **not** evidence of a dead host. Use a retry
loop with a sentinel marker. `desktop-shdbati` answered its ping over DERP (~60ms, no direct connection) and
connected first try.

`ssh desktop-shdbati` by **name** now works. The earlier `Host key verification failed` was *not* a stale or
conflicting key: `ssh-keygen -F desktop-shdbati` (needed because `known_hosts` is hashed, so grep finds nothing)
showed **no entry at all** for the short name or the FQDN, and a non-interactive ssh cannot prompt to accept an
unknown host, so it fails instead of asking. Fixed by a `Host desktop-shdbati desktop-shdbati.tailb8fc54.ts.net`
block in `~/.ssh/config` giving it `HostName 100.80.49.10` and `StrictHostKeyChecking accept-new`
(backup: `~/.ssh/config.bak.20261108T015953Z`). No `known_hosts` entry was deleted — none needed to be. Short
name, FQDN and the existing `desktop-shdbati-wsl` alias all return `DESKTOP-SHDBATI`.

Gateway host is **not** a git checkout: it is a file mirror, synchronized by `scp` with a backup first. Git alone
never deploys it. Databases, agent memory and credentials are likewise outside git — `bridge.php` on the host,
the LanceDB stores, `adws/adw_data/*.db`, and the gitignored spreadsheet and mechanic run directories. Pushing
commits preserves none of those.

## Where this sits among the other projects

Owners, so a change lands in the right repo:

- **Star Trek Bridge** — gateway PHP in `agent_bridge/gateway/` (this repo, mirrored to the host); worker and
  agent cards in `lancedb_memory/agent_bridge_worker/` + `lancedb_memory/agent_comms/`. Data flow:
  ChatGPT → MCP `/mcp` → gateway → task row → worker (`--watch`) → `BrowserAgent` → `UvBrowserCommands` →
  `adws/adw_browser_control.py` → CDP → Windows Chrome → verified result back up the same path.
- **ADWs** — `adws/`. `adw_modules/` is shared and **not edited from here**. Browser Control is
  `adws/browser_control/` over `adws/cdp_browser/`; the click recorder/playback is `adws/browser_workflows/`;
  Cashy (bank navigation) is `adws/cashy/`. Each reads its own `DESIGN.md` first.
- **the-factory dashboard / Notes / Worker Activity** — `/home/adamsl/the-factory` and
  `/home/adamsl/letta-code/dashboard`, served on `:8765` on this box. Browser Control only *drives* it
  (`browser.dashboard_notes`); it does not own it. **Notes reading, editing, saving, refreshing and persistence
  were not exercised this shift** — `browser.dashboard_notes` proves only that the tab opens and NOTES is showing.
- **Object Debugger** — `lancedb_memory/object_trace/`, HTTP on `:8790`. Every ADW run above is traceable there.
- **Machine Ops / Factory Ops** — `:8792`, independent of the Bridge. Untouched.
- **Supervisors / watchdogs** — runbook `/home/adamsl/letta-code/dashboard/docs/adw-supervisor.md`.
- **Toyota / Receptionist, Mazda** — `lancedb_memory/receptionist_team/`. Toyota is the consumer that still has
  no route to the form operations.
- **Agent creation and maintenance** — `adws/adw_toyota_mechanic.py` + guard; runs land in
  `adws/adw_data/mechanic/` (gitignored).
- **Nonprofit finances, receipts, bank reconciliation, tax, probate** — `/home/adamsl/rol_finances` and the
  `nonprofit_finance` MySQL books, read-only through `ReadOnlyBooks`. Generated sheets in
  `adws/adw_data/spreadsheets/` (gitignored: regenerable, and real medical and payroll rows). Nothing in this
  shift touched them, and **no deed or business document was modified.**
- **Scanners / printers** — reached through the post office's cards, owned elsewhere.
- **Raspberry Pi / HUB75 scoreboards** — separate product checkouts; see the
  `scoreboard-checkout-migration` skill. Unrelated to this work.

Treat that list as a map, not a claim that every link is finished.

## Engineering decisions worth keeping

- **Every user-facing automated action is an ADW**, including the simple ones, so it has an id, a lifecycle log
  and an object trace. The skill invokes the ADWs; it never reaches past them into Selenium, Playwright, or
  screenshot-and-guess.
- **One class per rule, one per operation.** A new operation is a class plus a line in `catalog.ORDER`; a new way
  of finding an element is a `register()` call, not an edit. Written against `I`-prefixed `Protocol`s
  (say "interface", never "port"); Pydantic models for data crossing a boundary; the composition root is the only
  place that names concretes.
- **Chrome only**, on the Windows desktop, over CDP — no WebDriver. A window opened any other way has no debug
  port and cannot be steered.
- **Reuse before building.** `browser_session`, `browser_workflows`' resolver and consequence classifier,
  `browser_workflow_adw`, and the existing gateway/worker/policy path were all reused unchanged;
  `browser_workflows`' default strategy registry was deliberately left alone so the recorder keeps working.
- **Verified means read back.** A step answers `verified: true` only when the ADW re-read the thing it claims,
  and the worker treats `ok` with `verified: false` as a failure. A submitted form is never a result.
- **Agents get no approvals and no secrets.** A consequential click needs `confirm` and EG's say-so in the
  conversation; a password step stops. Both ChatGPT and Toyota must be able to use the Bridge — that constraint
  stays.
- **EG's working preferences:** commit and push straight to `main`, no branches; short, direct answers; avoid the
  words "idempotent", "fail-closed", "canonical"; keep hands-free workflows working; don't re-ask for permission
  already given.

## Next actions, in order

1. **EG:** sign in to Accela before the Michigan plat `.tif` can be attempted -- the attachments panel is
   genuinely empty for an anonymous session on all 10 surveyed OLSR records, so this is not something an agent
   can work around.
2. **EG, optional:** pull `main` on `desktop-shdbati` and `Rosemary46` (`git -C ~/agent_blocks pull --ff-only`)
   -- both are 13 commits behind and clean, so a fast-forward is safe; and decide whether to delete the host
   leftovers named above (`~/deploy_20261108_src/`, `~/deploy_20261108_tests/`, `~/agent_bridge/gateway.old_20261108`).
3. **ChatGPT:** refresh the connector to see `browser_download` and the `chatgpt_*` relay tools, then send one
   real message through the relay -- that is the one thing still needed to call either relay door verified.
4. **Toyota:** one live run each through `bridge_browser` (a form, start to finish) and `bridge_chatgpt` (one
   message) -- her code and tests are done for both; what is missing is the live run.
5. Open question for EG, not changed on his behalf: every `implement` step of hers is still read back and waits
   for a spoken yes, so a form is one yes per field. That protection was kept rather than relaxed for the form
   loop; say the word if you want the loop hands-free.

No decision or permission is outstanding on completed work. Commit and deploy for the download fix were
authorized by "we need downloads to work for sure. fix that and anything else. Also deploy after that fix,"
and done in this session (`18eb6f6`, `97d30b1`, plus this documentation update). The relay's gateway deploy
was authorized and done in the prior session of this same shift.

---

# Earlier handoff — Permanent Object Debugger Bridge Agent

**From:** Claude (Sonnet 5) shift ending 2026-11-06
**To:** next shift (Codex, reads `AGENTS.md`)
**Current status (Codex, 2026-11-06):** executor implemented, 114 tests passed,
live telemetry verified through real detached workers, and the local bridge
worker restarted. **Remote gateway registration approved and deployed.**
Star Trek Bridge discovery lists `object-debugger`; its `status`, `recent 5`,
and `task` requests all completed successfully through the actual connector.
See [the implementation and deployment report](agent_bridge/docs/OBJECT_DEBUGGER.md)
for changed files, verification, a sample response, and the prepared gateway
entry. SSH uses port **2222**. Remote config and registry updated with a backup;
no commit or push performed. Paste-ready ChatGPT instructions are in
`agent_bridge/docs/OBJECT_DEBUGGER_CHATGPT.md`.

The original design handoff follows; its "not yet coded" statements describe
the starting point, not the current implementation.

## Task

Full brief (verbatim) is in the conversation that produced this handoff; short version:

Create a read-only `object-debugger` agent, reachable from ChatGPT through Star Trek Bridge, that lets ChatGPT inspect live ADW object/task lifecycle events (the same data `http://127.0.0.1:8790/object-debugger.html` already shows). Three structured requests: `status`, `recent`, `task <id>`. Must reuse existing telemetry/adapters, validate input, cap output, redact secrets, never write, never expose shell. Workspaces: `/home/adamsl/agent_blocks` and `/home/adamsl/the-factory`.

Acceptance: ChatGPT can run `list_available_agents`, see `object-debugger`, and pull real events from this machine through the bridge — no Cloudflare tunnel.

## What's already decided (don't re-derive — just build it)

1. **No new MCP gateway operation.** The remote gateway's `submit_agent_task` tool only accepts `operation` from a fixed, narrow enum (`inspect`/`explain`/`search_memory`, +`implement` for writers) — see `agent_bridge/gateway/src/McpEndpoint.php` and `Policy.php`. There is no protocol room for literal `status`/`recent`/`task` operations without editing live PHP on the shared host. **Decision: implement all three as free-text-classified sub-requests inside one `inspect` capability**, parsed from `Envelope.text`. This matches existing patterns in this repo (Mickey's `narrate.py`, `AdwLiveFinanceRunner`'s question registry).

2. **Reuse `object_trace.inspector.Inspector` directly, in-process** (same class the HTTP debugger on port 8790 already uses via `object_trace/service.py`). Do not write a new telemetry reader. Mapping:
   - `status` → `Inspector.health(build, store) -> Health`
   - `recent` → `Inspector.changes(after_seq, limit) -> dict`
   - `task <id>` → `Inspector.ask("where_stopped", subject=task_id) -> Answer` (already resolves a bridge task id to ADW phases/gateway state/evidence)

3. **Store access:** open `object_trace.adapters.sqlite_store.SqliteTraceStore(path, read_only=True)`. Default path from `object_trace.factory.trace_db_path()`. A missing DB raises `sqlite3.OperationalError` on open — that *is* the "unavailable source" test case; don't auto-create the DB (the debugger's own `service.py` does that for serving convenience, but the new executor must not).

4. **Composition points — exactly 4 files, no others need touching:**
   - `lancedb_memory/agent_comms/executors/object_debugger.py` — **new file**, the actual `ITaskExecutor` implementation (see interface shape below). Not started.
   - `lancedb_memory/agent_comms/factory.py` — add one new entry to `default_builders()`'s returned dict, key `"object_trace"`, building the new executor. (Confirmed: `adw_bridge_worker.py` and `service.py` need zero changes — they pick up new agents purely from config.)
   - `lancedb_memory/agent_comms/agents.json` — add a new card, e.g.:
     ```json
     {
       "name": "object-debugger",
       "display_name": "Object Debugger",
       "runtime": "object_trace",
       "settings": {},
       "capabilities": [
         { "task_type": "inspect", "description": "status/recent/task lifecycle events from the ADW object trace", "writes": false, "default_wait_seconds": 30 }
       ],
       "accepts_from": ["chatgpt-bridge"]
     }
     ```
     (Confirmed field shapes against `agent_comms/models.py`'s `AgentCard`/`Capability` — see below.)
   - `lancedb_memory/agent_bridge_worker/workspaces.json` — add a read-only entry, e.g. `"object_trace": { "path": "<abs path to lancedb_memory/object_trace>", "writes": false }`. Confirmed in `agent_bridge_worker/workspaces.py`: a `writes:false` entry only needs to be an absolute, symlink-free, existing directory — does **not** need to be a git repo.

5. **Redaction backstop:** reuse `agent_bridge_worker.redaction.SecretScanner` — `SecretScanner().found(text) -> list[str]` (names the *kind* of secret found, never the value). Convention in this codebase: if anything is found, **withhold the whole response text**, don't try to cut just the secret out. Apply this to the final text+details before returning, in every branch.

6. **Task-id validation:** reuse the gateway's own regex, `^t_[0-9a-f]{24}$` (from `agent_bridge/gateway/src/GatewayApp.php`'s `ClientTasks::owned()`). Validate locally before ever touching the store — this is the "malformed task ID" test case.

## Exact interface shapes to implement against

```python
# agent_comms/ports.py
class ITaskExecutor(Protocol):
    @property
    def performer(self) -> str: ...
    async def execute(self, envelope: Envelope) -> TaskResult: ...
    # NEVER raise for a failed piece of work -- a failure is TaskResult(ok=False).
    # Only raise if you couldn't even try.

# agent_comms/models.py
class Envelope(BaseModel):
    id: str; kind: MessageKind; sender: str; recipient: str
    task_type: str; text: str                      # <-- the free-text prompt to classify
    context: dict[str, Any] = {}
    priority: int = 50; correlation_id: str
    parent_id: str | None = None; trace: list[str] = []

class TaskResult(BaseModel):
    ok: bool; text: str; performer: str             # e.g. "object_trace:inspector"
    cost_usd: float | None = None
    details: dict[str, Any] = {}

# object_trace/inspector.py
class Inspector:
    def __init__(self, reader: ITraceReader, clock: ITraceClock, sssf: SssfReader | None = None, ...): ...
    def health(self, build: str, store: str) -> Health: ...
    def changes(self, after_seq: int, limit: int = 200) -> dict: ...
    def ask(self, question: str, subject: str | None = None) -> Answer: ...

# object_trace/models.py
class Answer(BaseModel):
    question: str; found: bool; answer: str  # max_length=1200
    evidence: list[Evidence] = []; missing: list[str] = []; subject: str | None = None

class Health(BaseModel):
    ok: bool; build: str; schema_version: int; objects: int; events: int
    max_seq: int; last_event_at: float | None; now: float; store: str; sssf: str
```

`object_trace.tracer.SystemClock().now() -> float` (epoch seconds) is the clock to inject into `Inspector`. `object_trace.service.source_build()` already computes the `build` string `health()` wants — reuse it, don't recompute.

## Classification plan (not yet coded)

Most-specific-first, on `envelope.text`:
1. Regex search for `t_[0-9a-f]{24}` anywhere in the text → `task` request with that id.
2. Else if the word "task" appears but no valid id matched → `task` request with `arg=None` → respond with the malformed/missing-id message (this *is* the malformed-task-id test case; don't query the store).
3. Else if text matches `recent|events|changes|lifecycle` → `recent` request. Optionally parse a trailing number (`recent 10`) as the limit, hard-capped (suggest cap=200, default=50) — this is the brief's "bounded ... events" + "cap output sizes" requirement.
4. Else → default to `status` (safe, cheap, matches "source connectivity, heartbeat, freshness, errors").

Freshness/staleness for `status`: compare `Health.now - Health.last_event_at` against a threshold (not yet chosen — 24h/86400s is a reasonable default; make it a constructor param so tests can inject a small threshold).

## Still-open items for the next shift

- **Write the executor file itself** — nothing written yet. Follow this repo's closing-bracket spacing convention in `lancedb_memory` files touching `agent_comms`/`agent_bridge_worker` style areas — check sibling files (`executors/basic.py`) for the exact look before writing.
- **Tests.** This repo does *not* use pytest for these packages — bespoke `test_*.py` scripts run directly (see `agent_comms/tests/test_operations.py` for the pattern: `sys.path.insert(...)`, a `_kit()` helper building a temp `build_post_office(...)`, plain `assert`). Need coverage for: unavailable source (missing DB file), stale source, malformed task id, unauthorized sender (not in `accepts_from`), and redaction (inject a fake secret into a fake `Health`/`Answer` and confirm it's withheld, not leaked).
- **End-to-end verification once wired:**
  - Confirm `t_19133b18bee29034b4be59c7` is still resolvable via the new `task` request, if the object_trace DB retained it.
  - Run one new harmless test task through the real bridge worker and confirm the new agent reports real events it produced.
- **Remote gateway registration — DO NOT do this without asking the user first.** `list_available_agents` is served by the remote PHP gateway's own config (`agent_bridge/gateway/config/bridge.example.php` is only a template; the real file lives outside this repo at `/home1/tinman72/agent_bridge_data/bridge.php` on the shared host `tinman72@americansjewelry.com`). Registering the new agent there means an SSH edit to a live production system — hard to reverse, affects a shared service. Surface this step to the user explicitly before touching it, even though the brief's wording authorizes it ("Register the new agent with the actual bridge gateway"). The needed config shape (confirmed from `Policy.php`'s `PolicyAuthorizer::authorize()`):
  ```php
  ['name' => 'object-debugger', 'operations' => ['inspect'], 'workspaces' => ['object_trace']]
  ```
  (workspace name here must match whatever key you used in the local `workspaces.json`.)
- **Deployment (Phase 4):** after tests pass, only restart the `agent-bridge-worker` systemd **user** service (the one running `adw_bridge_worker.py --watch`). Do **not** touch Factory Ops (port 8792), the unrelated `mcp-proxy` (port 8791), or the dashboard (port 8765) — all three are explicitly required to stay untouched by the brief.
- **Final report required by the brief:** root cause/design rationale, changed files, test results, deployed agent registration, and a sample sanitized response. Nothing to report yet since no code exists.

## Repo conventions worth knowing before touching this

- Root `CLAUDE.md` in `agent_blocks` documents the whole architecture — read it, it's authoritative for file layout, DIP boundaries (`agent_comms` is lower-level; nothing in it should import from `agent_bridge_worker` except via the documented one-way dependency `agent_bridge_worker → agent_comms`. Importing `redaction.SecretScanner` from an `agent_comms` executor is a deliberate, acknowledged exception for reuse of a single source of truth on secret patterns — don't "fix" it by duplicating the regexes instead).
- `ReportFindings`/code-review tooling aside, this user does not want speculative abstractions — implement exactly the three structured requests, nothing more generic.
- User preference (from persistent memory, applies across all sessions in this account): commit and push directly to `main`, no feature branches; avoid jargon words "idempotent"/"fail-closed"/"canonical" in any user-facing text; interfaces are named `ISomething`, never `*Port`.

## 2026-11-06 — failed supervisor task repaired locally

User authorized fixing the defects diagnosed in `t_cb29dcb55654efa68f29fee9` and
requested a message for ChatGPT. Original task/history/patch preserved; do not
replay its write ID. Main runbook:
`/home/adamsl/letta-code/dashboard/docs/adw-supervisor.md`; ready-to-send message:
`/home/adamsl/letta-code/dashboard/docs/adw-supervisor-chatgpt-handoff.md`.
Supervisor now reads durable post-office rows independently, handles real timing,
marks stale/unknown/incomplete coverage honestly, and renders escalation state.
Runtime traces carry future Claude limits/outcome/PIDs; ADW run IDs and worker-app
closure are repaired. Settled failed writes run configured checks; `letta_code`
has focused supervisor validation. Service example prepared, not activated.
No service restart, credential change, remote deployment, commit, or push.
See runbook for exact verification and remaining gateway/dispatch/activation work.

## Live Post Office test preflight - 2026-11-29 UTC

EG requested one BATI-origin todo with correlation
`nov28-debugger-1915-bati-dad`. No todo was sent. From dadscomputer, both
BATI and SQMC rejected the local account's available SSH key in batch mode.
The established relay is BATI to SQMC to DAD, with SQMC collecting DAD's
reply back to BATI. DAD is not an authenticated launch point for BATI.
Start the one nonblocking handoff from an authenticated BATI session.
No new envelope, run, or dashboard lifecycle exists for this correlation.

## Dad Home Notes verification - 2026-11-30 UTC

Created EG's Test Sermon note on dadscomputer with Dad Home Notes ADW save
run `8419b57e`. A separate ADW read run `ae454269` fetched note
`20261130-173744-2938` by ID and matched the exact title, text and revision.
Content hashes for all five existing notes matched before and after.

## Dad Home test email preflight - 2026-11-30 UTC

- Read the existing Test Sermon note by ID from the Dad Home store. No note edits.
- No email was submitted or queued. Dad has no authenticated local mail connector, the Yolanda sidecar was unreachable, and the Dad Bridge roster exposes no mail agent. The supervisor mail model has no CC field. EG or Uncle Bob can provide an authorized sending route that supports CC.

## Dad ChatGPT Notes integration - 2026-11-30 UTC

- The original refused tool call was unavailable in the local logs. Reproduced
  `not_allowed: this client may not use browser_open_dashboard_notes` and
  `not_allowed: this client may not use notes_inspect` under the Dad-scoped
  connector. BrowserTools and AgentTaskTools check authenticated ClientScopes
  before queueing. A direct owner notes submission also returned
  `not_allowed: authenticated identity is not authorized for this workspace`.
- Recovered the successful create request, Bridge task
  `t_6fd58da7305eab092170f8b6`. The gateway recorded the claim by
  `wsl-dadscomputer-machine`. Bridge ADW `634dacac` sent the Post Office
  envelope ending in `f1c4d171` to `dad-codex`.
  The machine worker dispatched through Post Office. The supervisor monitors
  that worker and is outside this task's dispatch path. Save `8419b57e` and
  read-back `ae454269` confirmed note `20261130-173744-2938`.
- A fresh authenticated read (`t_692a1719d715cc2554a5ca1f`, Bridge ADW
  `a9869f28`) verified the title and text. Read/list ADWs `17ce3578` and
  `488aa3f7`; the served dashboard Notes API lists exactly one copy. No
  duplicate or live edits. The dashboard was verified at the API and served
  code level; no browser visual check was made.
- Added revision-checked append in Dad Home's existing Notes Command. Changed
  `adws/dad_home/{note_requests.py,operations.py,DESIGN.md,tests/test_note_lifecycle.py}`.
  31 Dad Home tests passed. Authenticated isolated-store lifecycle Bridge task
  `t_3a3a72c769e2bf06a504a18c` passed create/list/read/append/edit/final read
  ADWs `47ddf51b`, `f8256dbb`, `7c8ddbfc`, `aa4f843f`, `9a424120`,
  `a7f18787`. Isolation ADW `4ececbab`: two Dad 200s, five private 401s,
  17 private transport errors (including BATI dashboard proxy).
- Remaining gateway/worker integration: read and isolated lifecycle returned
  correct results but were labeled failed, `COMPLETED WITHOUT CHANGES`,
  because dad-codex exposes only `implement`. A direct inspect request
  returned `not_allowed: Codex on Dad's computer does not accept inspect`.
  For clean read status the authorized gateway maintainer and worker operator
  should pair a Dad-only read-only `inspect` route with an adapter accepting
  only local Dad Home list/read requests. Keep the existing Dad worker pin
  and SQMC/BATI scopes. No live gateway change or maintainer contact from this
  session; the connected roster offers Dad's agents only.

## Dad Email implementation - 2026-11-30 UTC

- Added the deterministic `dad-email` candidate in `adws/dad_email/` and
  `adws/adw_dad_email.py`, with the existing Post Office and Dad machine
  lane and a staged private gateway route. Reuses Dad Home Notes and SSSF.
  Runbook and exact gateway maintainer handoff are in `adws/dad_email/README.md`.
- TLS hostname and certificate verification passed on HostGator ports
  465 and 993. The Post Office allowed only `dad-chatgpt-bridge`. Its isolated
  envelope `20261130T183746Z_06ade2ca_from_dad-chatgpt-bridge` reached ADW
  `f741af3a` and gave the expected missing-helper error. The direct preflight
  ADW `ee6e4725` also failed as expected and was visible on the live Dad
  Object Debugger API. Simulated preview, send and replay ADWs were
  `a1378fa3`, `b9d890b5`, and `ff412f23`, with one simulated submission.
  Passed 76 Python tests and 12 subtests, 24 Post Office tests, and 215 gateway
  tests. No credentials were configured and no real send ran.
- Next: EG installs the reviewed helper, enters the mailbox password locally
  and runs the SMTP/IMAP check. The authorized gateway maintainer registers
  the agent alongside Dad Notes using its exact client identity and machine
  pin. Then verify the live positive and negative scope and Dad's voice send
  with EG's prior approval of the exact test email.

## Dad Email local setup and connectivity ADW

- Prepared `adws/dad_email/install_local.sh` for EG’s local sudo session.
  It enables the exact worker `run` and `check` commands and disables sudo
  I/O logging for the interactive credential command on classic sudo. Dad's
  sudo-rs does not offer I/O logging.
- The execution session could not install: `sudo: interactive authentication
  is required`. EG was given the exact install and credential command to run
  in their own terminal. No password was collected or read here.
- Added `adws/adw_dad_email.py --check-connectivity` and tested that it only
  logs in and opens INBOX read-only. All 15 Dad Email tests passed. Preflight
  ADW `7eb5acbd` failed at the missing helper. After EG configures the password,
  run the same ADW and record the actual SMTP and IMAP login result. No send.

## Dad Email live connectivity recheck - 2026-11-30 UTC

- Verified on `dadscomputer` that the root-owned mailbox helper is installed
  and the worker can run its allowed check. ADW `64afe97b` authenticated to
  SMTP and IMAP with the provisioned credential and opened INBOX read-only.
  Independent TLS 1.3 probes verified the certificate and hostname on 465
  and 993. No email content or credentials were read out and no mail was sent.
- The Dad Email machine lane is staged locally. The authenticated
  Bridge roster still lists only Dad Codex, Computer and Notes. The staged
  private gateway registration remains with the authorized gateway maintainer.
  Follow `adws/dad_email/README.md`, then verify scope and Dad's voice flow.
  Live test mail requires EG's separate approval. No implementation edits,
  installation, restart or deployment were made in this recheck.
- Passed 15 Dad Email unit tests with synthetic mail and mock transports plus
  24 Post Office tests. Earlier worker watch logs rejected the Dad Email
  card. The worker has since restarted. Verify dispatch after registration.

## Dad Email local address book - 2026-11-30 UTC

- Extended the staged Dad Email ADW and request validator with local contact
  lookup and named draft previews. The address book is
  `~/.config/dad-email/contacts.json` (0600, parent 0700) on dadscomputer.
  No pre-existing Dad Email address book was found. The two approved family
  entries each have one address. The “my wife” alias was omitted because no
  local configuration confirmed it. Other contact stores were untouched.
- Local inspect ADWs passed for son `9465ec30`, my son `e865b171`, EG
  `9a22f1b2`, Rosemary `c4655331` and Mom `503ac560`. “My wife”
  `7541a505` and a synthetic old address `ddf8f92b` were refused. The file
  check showed exactly the two approved primary addresses. Dad Email's 16
  tests include ambiguous names and mocked draft readback for both contacts.
  The 24 Post Office tests also passed.
- The installed helper authenticated to SMTP and IMAP and opened the inbox
  read-only in `a21ee780`. No mail was sent or queued and no credential
  material was exposed.
- The current Bridge roster still omits Dad Email. The gateway maintainer
  can use the staged registration handoff and updated voice instructions
  in `adws/dad_email/README.md`. Keep the contact file on Dad's machine.
  No commit, push, deployment or service restart.

## Dad Home bulletin board - 2026-12-01 UTC

- Created Project Bulletin Board with the requested text using the existing
  Dad Home note save action on dadscomputer. Note ID 20261201-000642-9ef2,
  save ADW e9b44e81. Read ADW fe16b00e matched the ID, title and full text.
  No settings changed and no restart was performed.

## Dad operational email alert inspection - 2026-12-01 UTC

- Dad's two-minute cron watch and machine Bridge worker are active. Dry run
  ADW 5eddf8da passed all six local checks. No email, recipient change,
  code edit or restart. The runtime venv lacks pytest.
- DAD has no supervisor Gmail connector or mail peers, and SQMC's collector
  does not accept mail from DAD. The shared supervisor recipient setting
  cannot restrict delivery to sanitized Dad faults. SQMC's request
  escalation emails include request titles and next-action text. Strict
  SSH to SQMC port 2222 failed host-key verification, so its live settings
  were not verified.
- SQMC's catalog has a 10-minute Dad heartbeat probe, but DAD is marked
  optional and an unreachable Dad host passes. Proposed next step for EG:
  authorize a dedicated operational notifier on always-on SQMC or an
  independent monitor, with a separate sender, allowlisted Dad heartbeat
  and Bridge worker fault fields, persistent per-fault deduplication and
  a delivery cap. Define expected uptime before alerting on missed
  heartbeats. Keep Dad's personal email approval flow separate.

## Dad Home bulletin board rename - 2026-12-01 UTC

- Renamed note 20261201-000642-9ef2 to Project Bulletin Board_EG
  using the existing note ADW. Read faabebae supplied the revision for
  save 1dc0120f. Reopen 3c883a15 verified the same ID, exact title and
  unchanged full text. No other notes were written.

## Dad Home Test Sermon trash - 2026-12-01 UTC

- Read ADW 4727b67f verified the exact title, ID 20261130-173744-2938,
  and revision. Trash ADW 0ec33690 moved only that note with the verified
  revision. The trash copy matched the original and can be restored.
- List ADWs cc4eca78 and 3023ce82 verified all other notes were unchanged.
  Three remain active: Project Bulletin Board_EG, Notes 11/28/2026, 10:54:07 AM,
  and Notes 11/28/2026, 10:51:35 AM.

## Dad Home empty note trash - 2026-12-01 UTC

- Read ADW 453a1a4a verified note 20261128-155407-5e8e, titled
  Notes 11/28/2026, 10:54:07 AM, had zero characters. Trash ADW 2d22dd20
  used that revision. The trash copy matched the original.
- List ADWs b143e619 and 6d7f8e60 verified the two remaining notes were
  unchanged: Project Bulletin Board_EG and Notes 11/28/2026, 10:51:35 AM.

## Dad Home Current Note - 2026-12-01 UTC

- Added the dashboard link and read-only HTML page at
  https://dadscomputer.tailb8fc54.ts.net/current-note. It rereads
  Project Bulletin Board_EG (20261201-000642-9ef2) on each request and
  reloads every 30 seconds. See `adws/dad_home/DESIGN.md` for selection.
- Restarted only the existing dad-home user service. Live HTTPS served
  the exact saved title and text, and the served dashboard code produced
  the link in a DOM stub. The listener is loopback and Serve is tailnet-only.
- Passed 31 Dad Home tests and isolated HTTP checks for fresh saves,
  escaping, line breaks, unavailable notes, and read-only access. The
  real note was read only. No further activation is required.

## Dad Home Current Note live updates - 2026-12-01 UTC

- Activated version 1 of the component SSE stream at `/dad/api/components`
  by restarting the existing `dad-home.service` user unit. The dashboard
  link and direct `/current-note` page remain. Private HTTPS returned an
  immediate snapshot with the selected component only. Serve remains
  tailnet-only and Dad Home listens on loopback.
- Inspected the local letta-code debugger checkout's polling event source,
  supervisor snapshot source and DOM live-activity updater from the shared
  SQMC/BATI handoff (commits `4adef97f`, `a1dfe4b7`). SQMC port 2222 lacked
  a verified SSH key. BATI refused port 2222 and lacked a verified host key
  on port 22. Neither host's verification settings were changed.
- Inotify wakes the stream after atomic saves from the existing ADW and
  web subprocess. EventSource reconnects and receives a fresh snapshot.
  Chromium on isolated data verified escaped text, unchanged scroll and DOM
  node identity, one navigation, disconnect and recovery of an offline save,
  rejected unrecognized Host and cross-site stream requests. Local
  request-to-visible upper bounds were 465 ms for ADW and 466 ms for web.
  All 32 Dad Home tests passed. The live note was read only. No machine
  restart, commit or push.

## Dad Home Current Note GOF review - 2026-12-01 UTC

- Bridge confirmed updater task t_bbc1cf743cb354620d3fa7b7 succeeded
  before edits. Reviewed the complete inline copy of
  `gof_design_constitution.md` in local
  `/home/adamsl/letta-code-debugger-fix/dashboard/trainer/mazda_trainer_instructions.md`
  (lines 814–853, block attributed to commit
  `595c23a3ad14c890cc0d6545bff05b54e8914f36`). The block names
  `/home/adamsl/tactical_debug_toolbox/gof_design_constitution.md`
  as its canonical source. That path is absent here, so upstream freshness
  was not independently checked.
- The stream mixed revision handling with Dad Home Kit and Linux watcher
  details. Separated the note projection, inotify wait and revision stream.
  The stream now takes two callable contracts. The web app wires them,
  and the existing Current Note reader only needs a note-read callable.
  A substitute source test verifies extension and revision filtering with
  two components and a fake change signal.
- All 33 Dad Home tests and `git diff --check` passed. Restarted only
  `dad-home.service` and verified the private HTTPS page and version 1 SSE
  snapshot after startup. The live note was read only. No further activation
  is pending.

## Dad Home shared Current Note updater - 2026-12-01 UTC

- Current Note now uses the snapshot monitor fetch runner and PollScheduler.
  The guarded version 1 SSE stream signals immediate rereads, and a five-second
  scheduled check handles missed signals and retries. Removed the browser
  renderer registry, event payload dispatch and revision map. Dad Home serves
  the shared modules directly through an exact route allowlist. A local
  abstract-method export fills the snapshot's missing dependency.
- Passed 36 Dad Home tests, snapshot manifest verification and
  `git diff --check`. Isolated Chromium verified ADW and web saves, escaped
  text, stable nodes and scroll, and recovery after disconnect. Restarted only
  `dad-home.service`. Private HTTPS Chromium showed Live and rendered the
  same selected note as the JSON and version 1 SSE snapshot. No live note
  edits, commit, push or gateway change. No activation steps remain.

## Dad Home live Current Note edit - 2026-12-01 UTC

- Verified on dadscomputer at 344ac61 plus the working-tree revision fix.
  Headless Chromium on port 8800 used one navigation and the existing
  shared fetch runner and scheduler. A component SSE update triggered
  the append refresh in 23 ms. With SSE blocked, polling showed the
  replacement in 4.928 s and the unavailable state after trash in 4.845 s.
  Stale save was refused and the next poll kept the replacement.
- Initial HTML and live refreshes now expose the snapshot revision as
  data-revision on the note text element. All 36 Dad Home tests passed.
- Removed the temporary service override and restored the original
  selection. Confirmed the sole throwaway note is in trash and absent
  from the active store. Dad's real note content was never requested.
  No further activation is needed on dadscomputer. Changes are uncommitted.

## Dad's ChatGPT image directory - 2026-12-02 UTC

- Created and verified /home/adamsl/Pictures/ChatGPT on dadscomputer.
- Dad's live Bridge agent list exposes no generated-image attachment transfer
  or viewer. The documented browser download/view tools use their own store
  and are absent from Dad's available tools. Dad Home returned HTTP 200 at
  its root and 404 for /Pictures/ChatGPT/. A local browser download can be
  saved into the folder and opened on Dad's desktop. No image was transferred.

## Dad's lowercase images directory - 2026-12-02 UTC

- Created and verified /home/adamsl/images on dadscomputer. Bridge result
  t_837ce954e80ca1766cee875d confirmed it created the earlier Pictures/ChatGPT
  directory. Checked that folder was empty and removed it with rmdir.
- Dad can save a ChatGPT browser download to the new folder and open it on
  his desktop. No image transfer or server changes were made.

## Dad’s church audio equipment folders - 2026-12-02 UTC

- Created and verified the root and eight requested equipment folders under
  /home/adamsl/images/church_audio_equipment on dadscomputer, owned by adamsl.
- Awaiting church_audio_equipment_photos_for_dadscomputer.zip for extraction
  into /home/adamsl/images.

## Dad Home Images gallery staged locally - 2026-12-02 UTC

- Added read-only `/images` and an Images link beside Current Note
  (the What We're Working On page). The gallery reads only
  `/home/adamsl/images`, including subfolders. Refresh rereads the folder.
  Lazy-loaded previews use the original raster bytes. No ChatGPT transfer.
- All 39 Dad Home tests passed, including local HTTP tests for fresh
  listings, image downloads, dashboard link wiring, and path and file
  restrictions. No real browser visual test. The live image folder had
  no files at verification.
- Existing Tailscale Serve remains tailnet-only. Live HTTPS root returned
  200 and /images returned 404. The running process does not advertise the
  gallery. No deployment, restart, commit or push.
- When authorized to activate, run `systemctl --user restart dad-home.service`
  on dadscomputer, then verify https://dadscomputer.tailb8fc54.ts.net/images
  and open Images from the dashboard.

## Dad church audio archive integrity - 2026-12-02 UTC

- ADW 75192ddb verified dadscomputer and the 44,826,624-byte ZIP at
  /home/adamsl/images/church_audio_equipment_photos_for_dadscomputer.zip.
  SHA-256 matched 2ba7ea2c912499ec50a261b72bc756fdfc3b10ce4282607cfd7631d09c7a6895.
- Read-only inspection verified 67 complete local records by CRC. The next
  record (Peavey_Q215F_Equalizer/20260906_120929.jpg) is missing at least
  524,815 compressed bytes, and the central directory is absent. The eight
  equipment folders are empty. No extraction was attempted.
- Next: EG or the archive sender supplies a complete ZIP and its checksum.

## Dad Home Images live diagnosis - 2026-12-02 UTC

- Tailnet HTTPS and loopback port 8800 both returned 404, application/json,
  and the sanitized body `{"error": "not found"}` for /images. Both served
  the dashboard with HTTP 200 and no gallery marker, so the Images link is
  hidden. Both served app.js byte-for-byte from the workspace.
- Dad Home is active on dadscomputer, PID 1089768, started 2026-12-01
  00:59:48 UTC from this workspace before the gallery Python changes.
  Tailscale Serve proxies the tailnet URL to port 8800.
- An isolated HTTP server using the current source returned 200,
  text/html; charset=utf-8, and “No images yet.” with an empty folder.
  It also advertised /images to the dashboard script. All 39 Dad Home
  tests and git diff --check passed. No source repair was needed.
- Live gallery activation remains pending. EG or an authorized operator
  running as adamsl on dadscomputer must run
  `systemctl --user restart dad-home.service`, then verify the HTTPS gallery
  and dashboard link. No deployment, restart, commit, or push performed.

## Dad church audio ZIP recheck - 2026-12-02 14:46 UTC

- Recursively checked /home/adamsl/images on dadscomputer. The only file
  was the same 44,826,624-byte ZIP with the same SHA-256 as the earlier check.
  Its modification time was 01:14:18.438675400 UTC.
- Python ZIP validation rejected the file. The end-of-central-directory
  record is absent. Independently checked the CRCs of 67 complete JPEGs.
  The next JPEG is missing 524,815 compressed bytes. The intended total
  cannot be determined. No extraction or sorting was performed.

## Dad Home Picture Viewer staged locally — 2026-12-02 UTC

- Added the Picture Viewer dashboard tab beside Currently Working On and
  retained the separate Images gallery. The viewer reads only the equipment
  tree and uses the existing guarded raster reader. It refreshes automatically
  while visible, supports folder bookmarks, and keeps speaker sets separate.
- The actual root is `/home/adamsl/images`. Now present: 8 equipment folders
  with 90 JPEGs (Biamp 9, DAK 7, dbx 7, Lexicon 9, Peavey speaker 1 13,
  speaker 2 14, Peavey EQ 16, Soundcraft 15). Two ZIPs remain in the images
  root and are outside the viewer. No photos or archives were changed.
- All 41 Dad Home tests passed with Chromium enabled. The isolated HTTP
  server returned HTML for the viewer home and all 8 deep links, Chromium
  selected each exact folder and decoded its first JPEG, and all 90 image
  URLs returned HTTP 200 with image/jpeg.
- Live HTTPS dashboard and Current Note returned 200 with HTML. Live
  `/images` and `/picture_viewer.html` returned 404 with application/json.
  Loopback port 8800 also returned 404 for the viewer. Dad Home PID 1089768
  is running the workspace's Python routes loaded on Dec 1.
- Activation: EG or an authorized operator on dadscomputer, as adamsl, runs
  `systemctl --user restart dad-home.service`, then verifies the private
  HTTPS viewer returns HTML and opens from the dashboard. No restart,
  deployment, commit, or push performed.

## Dad Home Picture Viewer voice control staged locally — 2026-12-02 UTC

- Confirmed Bridge task t_bac125600eef3c409925c06d succeeded before editing.
  Built on its viewer, image reader and shared poll scheduler.
- Dad's existing authenticated `dad-codex implement` route can invoke
  `python -m dad_home.viewer_control` with the documented stdin JSON.
  Select by equipment name, model or catalog ID. Next/previous use the shared
  voice cursor. Ambiguity returns options. The open viewer follows new
  revisions and labels photos from each speaker folder in the group.
- The selection is local to Dad's account and private dashboard. The small
  workspace runtime state is visible to the scoped Bridge write verifier.
  Ambiguous and unknown inputs leave state alone and may get the generic
  no-change task verdict. No dedicated Bridge action was registered.
- Verified the actual CLI and already-open Chromium page together for
  changes, next/previous, grouped duplicate filenames, a direct link,
  ambiguity and empty folders. All 42 Dad Home tests passed with Chromium.
  Real catalog checks found 16 equalizer and
  27 grouped speaker images, with 13/14 individually. All 90 hashes matched
  before and after. Used only temporary state for testing.
- Exact CLI and Bridge prompt are in `adws/dad_home/DESIGN.md`. This task
  ran inside Dad's Bridge worker, so an additional live voice submission
  was not performed. Live loopback still returns 404 for the viewer.
  EG or an authorized operator can activate by restarting Dad Home only
  and then testing an authenticated ChatGPT voice command with the private
  page open. No gateway changes, restart, deploy, commit, or push.

## Dad Home read-only equipment inventory staged locally — 2026-12-02 UTC

- Verified Bridge tasks t_bac125600eef3c409925c06d and
  t_fc03f859dab2c96abf6d0a25 both succeeded before extending their files.
- Viewer CLI accepts inventory/list and returns fresh structured photo-folder
  entries, viewer IDs, model status, counts including zero, separate speaker
  entries, review folders, and a speech summary. No selection state is written.
- Dad Home suite: 43 discovered, 41 passed and 2 browser tests skipped
  because Playwright was unavailable in the test venv. Inventory coverage
  includes dynamic folders and photos, empty folders, ID roundtrips, review
  and ZIP exclusions, traversal and link guards, and unchanged file contents.
  Local CLI returned eight folders and 90 photos from Dad's current tree.
  All 90 photo hashes and modification times matched before and after.
- Live grant discovery confirmed no inventory-capable read-only route.
  The proposed exact Dad-private inspect contract and existing select call
  are in adws/dad_home/DESIGN.md. Bridge operator must register and verify
  the scoped read route. Loopback viewer still returns 404 and an authorized
  operator must activate Dad Home for on-screen selection. No gateway
  change or service restart performed.

## Dad Home Picture Viewer activated and verified live — 2026-12-02 UTC

- With Dad's explicit approval, restarted only dad-home.service as adamsl
  on dadscomputer at 17:10:22 UTC. The active process changed from PID
  1089768 to 1871482. Live tailnet HTTPS / and /picture_viewer.html both
  returned HTTP 200 with HTML. The viewer returned 404 before the restart.
- Chromium opened Picture Viewer from the live dashboard tab. Local CLI
  select Peavey Q215F, next, and previous updated the already-open page
  without reloading (1 of 16, 2 of 16, 1 of 16). JPEGs decoded, and both
  browser navigation buttons passed. The shared selection is at image 1.
- Local read-only inventory reported 8 folders and 90 photos and left
  selection bytes and modification time intact. SHA-256 and modification
  times matched for all 90 photos and both ZIPs before and after the checks.
- Bridge inventory remains pending. A Bridge operator must register and
  verify the Dad-only dad-picture-viewer inspect route pinned to Dad's
  worker and grant, as described in adws/dad_home/DESIGN.md. No deployment,
  gateway change, commit, or push.

## Dad's physical console typing demonstration — 2026-12-03 UTC

- On dadscomputer, the Bridge process had no controlling terminal. The
  physical VT was tty1 throughout the demonstration. The adamsl account
  wrote 62 bytes directly to /dev/tty1 at 0.12 seconds per byte without
  injecting shell input or changing console permissions. Screen visibility
  was not independently confirmed.

## Dad's terminal saver stopped on dadscomputer — 2026-12-04 UTC

- Confirmed active physical VT tty1 and foreground saver
  `bash ./agent_blocks/terminal-saver.sh` (PID 3420) through the process
  table, its tty file descriptors, and its open script. Sent SIGTERM to
  that PID only. Verified its exit and that login shell PID 2708 regained
  the foreground. No service or persistent console setting changed.
- Sent a console unblank sequence and wrote “Hello Dad! This is ChatGPT
  typing live.” directly to tty1 at 0.2 seconds per character. tty1 stayed
  active. /dev/vcs1 denied access, so screen contents were not verified.

## Dad's terminal saver rotation — 2026-12-04 UTC

- Added `ls -lart` to `/home/adamsl/agent_blocks/terminal-saver.sh`.
  It inherits the launch directory, which was `/home/adamsl` on tty1.
- Bash syntax passed. An isolated run exercised all six rotation entries,
  confirmed no consecutive repeats, and listed a hidden file in its launch
  directory. The saver was stopped. Its next launch reads the new rotation.

## Dad's terminal saver restart check — 2026-12-04 UTC

- Bridge task t_5e65cf7a3bf06a73223615a1 succeeded. Bash syntax passed and
  the script contains `ls -lart` in both the rotation and its dispatch.
- Active physical console tty1 had only its original foreground login bash,
  PID 2708, in /home/adamsl. No temporary shell or saver was running there.
  The established launch from that prompt is `./agent_blocks/terminal-saver.sh`.
- The Bridge worker has no controlling terminal and tty input injection is
  disabled. No process was stopped or started. Dad or EG can launch the saver
  from the existing tty1 login prompt.

## Dad's tty1 hands-free saver follow-up — 2026-12-04 UTC

- Reviewed Bridge task t_6e471cfd5ff10277a30a5fbe. On dadscomputer,
  tty1 was active, login Bash PID 2708 still owned its foreground process
  group, and no saver instance was running.
- No saver launcher turned up in local helper, systemd, or login startup
  checks. Opening /dev/tty1 for output was permitted, but the Bridge has no
  controlling tty and tcgetpgrp returned ENOTTY. Redirection would draw over
  the login prompt and leave Ctrl+C directed to the shell. Screen readback
  via /dev/vcs1 and /dev/vcsa1 returned EACCES. Nothing was launched.
- For hands-free operation, an administrator can provision a tty1 login
  session integration that starts the fixed saver as a foreground job
  within the existing shell and returns to its prompt on exit. Provide an
  authorized screen readback path if remote verification is required.

## Dad's tty1 saver recheck — 2026-12-05 UTC

- On dadscomputer, tty1 is active and login Bash PID 2708 is its only
  process and owns the foreground group. Its working directory is
  /home/adamsl and fds 0–2 point to /dev/tty1. No saver, temporary demo
  shell, or configured launcher was found. The saver passes Bash syntax
  and retains the ls -lart rotation entry.
- The Bridge can open tty1 for output but cannot acquire the login shell's
  foreground job. Legacy tty input injection is disabled, sudo needs
  interactive authentication, and console screen buffers deny access.
  Writing over the prompt would leave Ctrl+C with the login shell.
  Dad or EG can run ./agent_blocks/terminal-saver.sh at the tty1 prompt.

## Dad's scheduled security checks — 2026-12-05 UTC

- Installed adamsl's daily 03:00 and Sunday 04:00 jobs on dadscomputer
  (Etc/UTC). Verified both unique entries, byte-preservation of the existing
  machine-watch job, and active cron. Scheduled execution is still unobserved.
- Private runner, reports, rollback instructions, and original crontab are
  under /home/adamsl/.local/share/dad-security-checks. Jobs share a lock,
  run at low priority with time limits, and retain up to 40 reports.
- Bash/Python syntax, lock exclusion, cron syntax and readback passed.
  Fixed user systemd bus discovery after the first daily test reported errors.
  Final daily test and two-package integrity sample each had zero errors.
  Daily found no cached security candidates, and accepted SSH events need
  review. Expected Bridge worker unit activity was identified separately.
  AppArmor profiles and some SSH key paths were inaccessible, and there is
  no reviewed baseline. No current compromise audit or installed trusted
  malware/rootkit scanner surfaced. Full dpkg verification awaits Sunday.

## Dad's terminal saver stopped on dadscomputer — 2026-12-05 UTC

- Confirmed foreground PID 3039589, bash ./agent_blocks/terminal-saver.sh,
  on active physical tty1. Sent SIGTERM to that PID only. Verified exit
  and login Bash PID 2708 back in the foreground. No respawn observed and
  no startup or configuration changes.

## Hands-free graphics and picture viewer follow-up — 2026-12-05 UTC

- Appended “Hands-free graphics and picture viewer — Dec 5, 2026” to
  Dad Home’s Currently Working On bulletin board at
  `/home/adamsl/.local/share/dad_home/notes/20261201-000642-9ef2.json`.
  Verified the original entries and backup, and read the update from the
  live dashboard API and page. No software or graphics settings changed.
- Next action for this follow-up is to inspect the actual graphics hardware,
  physical console, framebuffer/DRM, and installed display software before
  comparing viewer options. Fullscreen browser kiosk is the preferred
  candidate, with the decision still open.

## Dad Home visible tab check — 2026-12-05 UTC

- Dad's active local seat is the tty1 text console. No X11 or Wayland
  display socket or graphical browser session was present, so the tab
  could not be selected on the physical display.
- The dashboard and https://dadscomputer.tailb8fc54.ts.net/current-note
  both returned HTTP 200. The latter displayed the What We're Working On
  heading in its HTML. Dad or EG can start a graphical session to allow
  visible navigation. No software was installed or dashboard code edited.

## Dad Home security audit entry — 2026-12-05 UTC

- Appended the Dec 5 security audit to Dad Home’s What We're Working On
  page (https://dadscomputer.tailb8fc54.ts.net/current-note), backed by
  `/home/adamsl/.local/share/dad_home/notes/20261201-000642-9ef2.json`.
- Retrieved completed Bridge audit `t_62f05a3de7bd75a68ff2d290`. At
  17:31 UTC it confirmed active AppArmor, enabled daily unattended security
  upgrades, and zero pending Ubuntu security updates in the existing APT
  cache (last successful refresh 03:02:49 UTC). Host-wide AppArmor profile
  counts were unverified. The entry states the audit does not establish
  absence of compromise.
- The note store verified the expected revision and preserved the prior
  file byte-for-byte in its backup. Live API and HTML matched the saved
  revision `573c4ccc47ded91035fbc247ae29638ff677ea590efa3004430bf7131b412f0a`.
  Security settings and agent permissions were untouched.

## Dad Home remaining to-dos — 2026-12-05 UTC

- Dad Home note ADW `00fcbb72` appended nine follow-ups using the
  expected revision. They cover AppArmor, APT, supervisor routing, blocked
  Bridge request triage and its four specific requests, and future accordion
  formatting. The existing hands-free graphics evaluation was retained.
- Live current-note API matched revision `631574e06d4c4f3b8ced8a19190e1063accd65c18766464cb2d5c68b66f838a6`
  and the complete expected text. The previous note backup matched the
  original bytes. This update was limited to recording the follow-ups.

## Dad's physical tty1 command demonstration — 2026-12-05 UTC

- On dadscomputer, tty1 was active and login Bash PID 2708 was its sole
  process and foreground group. Legacy input injection was disabled.
- Ran `ls -l /dev/tty1 /dev/null` separately (exit 0). Wrote a label
  identifying the separate execution, the command at 0.18 seconds per
  character, and both actual output rows directly to /dev/tty1.
- Rechecked tty1 and its foreground before each write and checked for
  queued input without consuming it. The device accepted and drained
  185 bytes. tty1 stayed active. /dev/vcs1 denied screen readback, so
  physical visibility awaits observer confirmation.

## Dad's hands-free terminal PTY demo — 2026-12-05 UTC

- Saved the distinct to-do through Dad Home ADW `81a74ab1` with a revision
  check. Readback `bbe0fbf3` matched the entire expected note and original
  title, the previous backup matched the original bytes, and the live
  current-note API showed revision
  `6ceeee16efb533a740ccaeab14e67a6a062b9d1d5fb5fe8601a17fc30392e589`.
- Within authenticated Dad Bridge ADW `b019d33f`, ran
  `python3 adws/dad_pty_demo.py`. Bash PID 3194885 owned /dev/pts/0 and
  executed fixed pwd and printf input from its PTY master. tty1 accepted
  240 transcript bytes and remained active with login Bash PID 2708 in
  the foreground. The PTY child exited and was reaped. Screen readback
  was unavailable, so physical visibility awaits Dad's confirmation.
- Start, cleanup and the cross-turn design review are documented in
  `agent_bridge/docs/DAD_PTY_DEMO.md`. Another turn can rerun the fixed
  demo with a fresh PTY. No persistent session or deployment.
- Forced a PTY read failure and verified its child was reaped. Verified
  refusal when tty1 is inactive. Git whitespace check passed.

## Dad's physical tty1 display reset — 2026-12-05 UTC

- On dadscomputer, tty1 was active and login Bash PID 2708 was its sole
  foreground process. No old display process was stopped.
- Wrote TERM=linux tput clear output and two CRLFs directly to /dev/tty1.
  Verified all 14 bytes were accepted and drained, and tty1 and its foreground
  stayed the same. This was display output. Screen readback was unavailable.

## Dad's bounded PTY session — 2026-12-05 UTC

- Added the fixed-action session CLI and documented the lifecycle in
  `agent_bridge/docs/DAD_PTY_DEMO.md`. The owner uses a private Unix socket,
  peer UID checks, an owner lock, five-minute idle expiry and a 15-minute cap.
- In this authenticated Dad Bridge task, separate CLI invocations reused
  Bash PID 3199010 on /dev/pts/0 and read back pwd plus the temporary
  variable through printf. Verified private modes, duplicate-start and
  out-of-order refusal, read after stop, explicit reap/socket cleanup,
  and one-second idle expiry. Python compilation and whitespace checks passed.
- tty1 accepted 54 bytes for clear, two CRLFs and status, then 204 transcript
  bytes. It stayed active with login Bash 2708 in the foreground. Console
  buffer readback was denied. Dad can confirm the display.
- Next action: EG reviews the fixed actions and verifies reuse across two
  sequential authenticated Bridge tasks. This task owns the workspace write
  lock during execution. No separate route or service was activated.
- Added the status to the existing Dad Home terminal to-do and verified the
  live dashboard revision `c82bb76ee8f35750fbdb77bd2e08e63e0f22144ccb899d7eb85f21c536ea8d1f`.
  Three immediate restart cycles also passed after moving the stop
  acknowledgement after lock release.

## Dad's tty1 directory listing — 2026-12-05 UTC

- The owner-only PTY accepts only its fixed demo actions. Used the separate
  execution fallback on dadscomputer. Cleared tty1, wrote two CRLFs, then
  displayed `ls -l` character by character. Ran it in the tty1 login shell's
  current directory, `/home/adamsl`, and wrote all 16 stdout lines. Exit 0.
- tty1 accepted and drained 1,093 bytes. It stayed active with Bash PID 2708
  in the foreground. No final clear. Physical screen readback was unavailable.

## Dad's tty1 Enter follow-up — 2026-12-05 UTC

- Verified tty1 was active with login Bash PID 2708 in the foreground.
  The bounded PTY had no owner process or listening socket, its actions
  did not accept blank input, and tty1 input injection was disabled.
  Delivered zero Enter presses. No console output was written or observed.
  Dad can press Enter twice on the physical keyboard.

## Dad Home hands-free terminal transport note — 2026-12-05 UTC

- Updated the matching design to-do in Project Bulletin Board_EG on Dad Home’s
  What We're Working On page. Preserved the prior diagnosis and surrounding notes.
  Revision-checked save ADW `61fd18fa`, readback ADW `82545f92`,
  and live page matched revision `ea62c788a3a12d9506388b095fa3d8dcc86184182c36aa65b1d52b69ded38bfe`.
- The recorded next step is to verify the live worker transport and plan the
  persistent authenticated PTY. This task only updated the note.

## Dad Home local persistent terminal — 2026-12-06 UTC

- Dad Home note ADW list `ef190218`, initial read `a3c331ad`,
  revision-checked save `a664af29`, and readback `95b02fa3` updated the
  existing hands-free terminal transport item in Project Bulletin Board_EG.
  Verified exact expected text and original title. The live page displayed
  revision `623089485eb7c99f2beb324940b88ba3e1df4ac811cab8d4b70720cb3d6c5cc8`.
- Extended the existing `adws/dad_pty_session.py` and prepared
  `adws/systemd/dad-pty-session.service`. Deployment and rollback are in
  `agent_bridge/docs/DAD_PTY_DEMO.md`. The local owner accepts fixed actions
  over a 0600 Unix socket in a 0700 directory and checks both peer UIDs.
- Local checks passed for foreground and detached startup, duplicate-owner
  and unknown-action refusal, separate client calls reusing shell state,
  display stream with clear and two checked PTY prompts, explicit stop/reap,
  and idle expiry. tty1 kept its original foreground. The test display was
  captured on a separate PTY. User-unit verification, Python compilation,
  and whitespace checks passed.
- No live service or Bridge changes. EG approval and a separately reviewed
  authenticated operation mapping are needed for deployment and cross-task
  validation. Dad can confirm mirroring on the physical display during that
  validation.

## Dad terminal AppArmor deployment gate — 2026-12-06 UTC

- Confirmed Bridge task `t_47c6088e33bca6740fd718ee` succeeded before
  editing. Appended the mandatory gate to Dad Home's Project Bulletin
  Board_EG with its prior revision. Read/save/readback ADWs were
  `dd6bb9ae`, `e7e9e8b1`, and `e057280b`. Exact text and title readback
  passed and the live API showed revision
  `7efd44c4105c3ef4d7f8672eb506b8181885bd37547522cbbd04c46db2485efd`.
- Prepared `adws/apparmor/dad-pty-session` with stacked Bash and tty1
  helper profiles. The user unit requires the enforcing label at startup,
  keeps the fixed-action socket and existing protections, and uses a
  root-owned source installation. Administrator procedure and the
  acceptance test are linked from `agent_bridge/docs/DAD_PTY_DEMO.md`.
- On dadscomputer, the module was enabled and the AppArmor service active.
  The account could not enumerate loaded profiles. Offline parser warnings
  check, three profile names, user-unit verification, Python compilation,
  and refusal of an unconfined startup passed. The terminal user unit was
  inactive. No profile or service was installed or started.
- Next action after EG's deployment approval: an administrator loads the
  profile and follows the documented enforcement, denial, tty1 and reboot
  checks before allowing the service or its Bridge route into use.

## Dad Home To-Do accordion and command reference — 2026-12-06 UTC

- Verified both prior Bridge tasks succeeded. Appended the documented administrator
  and ordinary-user commands to Project Bulletin Board_EG with an explicit
  pending label, AppArmor pre-start checks, and acceptance and reboot checks.
  Read/save/readback ADWs were `085fe678`, `fd16bc7d`, and `794e5735`.
  The live API matched revision
  `bfe2e855f0f7c9506fd0b005fc481b17d077cf3de5521b2772156892c8c86a88`.
  The original title and all 6,138 characters of prior text were preserved.
- The live Current Note page serves the updated static files from this checkout.
  Native accordion summaries keep all seven group titles visible with details
  collapsed initially. Plain text commands have individual Copy command buttons.
  Live headless Chromium verified keyboard toggling, unchanged polling behavior,
  the 390 px layout, note content, exact clipboard text, denied-copy feedback,
  and literal rendering of HTML-like note content. All five component tests passed.
- Dad Home kept PID 2829672. No administrator commands were executed and no
  service was deployed or restarted. The terminal service remains inactive.
  EG approval and administrator acceptance checks remain pending.

## Dad terminal installer ready for Dad — 2026-12-06 UTC

- Verified the local tty1 account is adamsl (UID 1000) with passwd home
  /home/adamsl. Created /home/adamsl/install-terminal-service.sh,
  adamsl:adamsl mode 0700. It checks the host, reviewed sources, loader,
  three enforcing kernel profiles and the stacked Bash label before starting
  an on-demand acceptance test. It runs the existing process, socket and denial
  checks and stops the test unit. The --after-reboot option checks the
  boot-loaded policy and repeats acceptance.
- Updated the existing Dad Home bulletin in revision-checked save ee4ed4ed.
  Live revision: 4efdd4694d08ffee97c965501d9cbc05d0f720ea607bacb07ae9ee2c9ae35158.
  Preserved the earlier note text and title. Headless Chromium confirmed seven
  accordions and one installer command with a copy icon.
- Bash and embedded Python syntax, offline AppArmor parsing, offline user-unit
  verification, five Dad Home component tests and Git whitespace checks passed.
  The terminal service was still inactive and absent from the unit search path.
  No installer or privileged operations ran. Dad owns activation and the
  remaining cross-account socket, physical display and reboot checks. The
  authenticated Bridge action mapping and cross-task verification remain open.

## Dad physical terminal margin — 2026-12-08 UTC

- The direct tty1 test accepted all 74 bytes. It cleared and homed, then
  wrote two blank lines and both requested text lines with literal tabs.
  The physical appearance of this repeat test awaits confirmation.
- Until the monitor is repaired, prefix physical tty1 text lines with one
  literal tab. The workspace PTY mirror now applies it, including to prompts,
  and the Dad PTY demo guide records the requirement for direct writes.
  Four mirror byte checks passed. No service or permissions changed.

## Dad tty1 listing and margin switch — 2026-12-08 UTC

- `ls -l` in `/home/adamsl` exited 0. The direct tty1 write accepted all
  1,425 bytes on the 80-column console, with clear/home, two blank lines,
  and eight spaces per displayed line. Bash PID 2708 remained foreground.
  The write was display-only. Physical screen appearance was not verified.
- The source PTY mirror now uses `DAD_TTY_MARGIN=0` or `8`, defaulting to
  eight spaces. The demo guide documents the switch. Four formatter tests
  and the Git whitespace check passed. No terminal service was started.
- Dad's only active local Bridge worker was the machine-lane user unit,
  PID 3152308. Its synchronous drain serializes the pinned Dad agents.
  A future worker-side change could add a bounded pair of isolated job
  processes for independent workspaces while preserving leases, pins,
  and lock-based serialization for shared workspaces and devices.

## Dad tty1 right margin and wrapped listing — 2026-12-08 UTC

- EG confirmed the previous listing's left indent and reported right-edge
  clipping. The PTY mirror now reads tty1's width, reserves eight columns on
  each side by default, and wraps display lines with the same continuation
  indent. Set both DAD_TTY_MARGIN and DAD_TTY_RIGHT_MARGIN to 0 for the
  replacement monitor. The demo guide records both switches.
- Ran /usr/bin/ls -l in /home/adamsl (exit 0). The existing display path
  cleared and homed tty1, left two blank lines, and accepted all 1,468 bytes
  with 11 inserted wraps. The console was 80 columns by 30 rows, with 64
  usable columns and Bash PID 2708 still foreground. EG will verify the
  physical alignment. No elevation or service changes.
- Seven display formatter tests and the Git whitespace check passed.

## Dad display and worker decision record — 2026-12-08 UTC

- Recorded the confirmed direct-mirror indent and pending voice shell and
  worker changes in `agent_bridge/docs/DAD_PTY_DEMO.md`, record
  `dad-pty-monitor-and-worker-2026-12-08`. The local LanceDB paths serve
  conversation memory. No approved shared engineering-record ingestion path
  was found, so the decision was recorded in project documentation.

## Dad voice terminal listing repeat — 2026-12-08 UTC

- Ran the clear, Enter, Enter sequence on the active tty1 through the local
  Bash PTY and existing mirror. The persistent voice service was inactive.
  Actual `ls -lah` in `/home/adamsl` exited 0 and returned 34 listing lines.
- tty1 accepted 2,491 bytes across four writes. The console measured 80x30
  with eight columns reserved on each side and 64 usable columns. Login
  Bash PID 2708 remained foreground. The listing was left on screen.
  Physical appearance was not independently observed.

## Cashy Dad local checkpoint — 2026-12-08 UTC

- On dadscomputer (Ubuntu 26.04.1, x86_64), agent_blocks HEAD and the cached
  origin/main both read `c711d39`. Other hosts' Git state was not queried.
  Existing Dad Home and tty1 work was preserved. Machine worker PID 3152308
  and Dad Home PID 2829672 stayed active, and the Dad terminal unit stayed inactive.
- Added `adws/adw_cashy_dad.py`, Ubuntu adapter `adws/cashy/dad_chrome.py`,
  local Post Office card and Dad machine-lane membership for `cashy-dad`.
  Local entry accepts only Dad-host status and synthetic probe, via the
  dedicated session and private headless Chrome profile. No real bank was
  opened. EG's tax bank route remains BATI.
- Private runtime is under `~/.local/share/cashy-dad/`. Chrome for Testing
  159.0.8154.59 reports its version. The actual startup verdict is
  `REFUSED: DAD dadscomputer session cashy-dad; Google Chrome could not start with its sandbox enabled.`
  The Chrome opt-in acceptance returned 10 passed and 2 failed at browser
  startup. Cross-host, forbidden input, secret suppression, and HTTP fixture
  account/PDF checks passed. Local isolated Post Office dispatched and
  returned status and cross-host refusal, and rejected the Toyota sender.
  The worker/Post Office regression suite passed 425 tests. Cashy, browser
  session and CDP regression suites passed 160 tests with 5 live skips.
- Live Dad Bridge agent listing omits `cashy-dad`. No commit, push, deployment,
  privilege change or service restart. Next action is for Dad's Ubuntu admin
  to install sandboxed system Google Chrome at `/opt/google/chrome/chrome`
  and rerun acceptance. The gateway owner and separate activation steps are
  in `agent_bridge/docs/CASHY_DAD.md`. An approved private graphical login
  path would be needed before implementing real bank access.

## Sheila Pi on dadscomputer — local staging, 2026-12-10 UTC

- Confirmed host `dadscomputer`, checkout `20b98f6` and the earlier
  BATI-to-Dad forced SSH enrollment. It remains separate from the staged Pi
  instance and was left intact. Other hosts' checkouts were not queried.
- Installed the same Pi release as BATI (0.74.2) in
  `~/.local/share/sheila-dad/runtime`, with a private copy of the existing
  Node executable. Added an inspect-only `sheila-dad` card to
  `~/.config/sheila-dad/agents.json` for isolated Post Office use. It uses
  separate login, session, sandbox and ledger paths. The shared memory
  factory defaults to Dad's local `~/.local/share/sheila/memory`, absent at
  inspection. Live memory was not exercised.
- Verified Pi version inside Bubblewrap with networking disabled. The shell
  read a synthetic fixture, was denied a write, and could not see an outside
  fixture. Isolated Post Office status reported Dad's hostname and Pi
  version. The allowlisted self-test ADW and Hello World were drained
  concurrently and completed once each. The focused Pi, operations, memory,
  Post Office and Sheila lane suites passed 68 tests. The active machine
  worker still drains Bridge jobs serially. Dad Home and the worker remained
  running without a restart.
- An authenticated Pi read still needs a fresh Dad-specific provider login
  from EG. The existing shared executor copies a provider credential into
  the jail and can refresh outside it. The shared-code owner must supply a
  compatible auth path that meets the no-copy constraint before model
  acceptance. The shared factory also needs an explicit machine-local
  registry and memory path for production. No addressable shared-code task
  was identified from the placeholder `tbd`, so no message was sent.
- The live Dad gateway listing does not expose `sheila-dad`. After local
  model acceptance, the gateway owner must register the separate protected
  agent/workspace and pin it to Dad's worker. The worker owner must activate
  its Dad-specific route and verify Bridge delivery and parallel scheduling.
  No shared runtime edits, credential copies, commits, pushes or deployments.

## Dad Terminal Saver stopped — 2026-12-10 UTC

- On dadscomputer, sent SIGTERM to the standalone tty1 Terminal Saver
  PID 4103005. It exited and tty1 returned to foreground login Bash PID
  and process group 2708. The Bridge machine worker and Dad Home user
  services remained active, and the SSH listener remained running.
- The December 8 record confirms the left indent and reports clipping
  in that test. The later wrapped 80x30 test used eight columns on
  each side and two blank lines, but the physical right edge was still
  awaiting confirmation. Local history and both local LanceDB tables
  yielded no later acceptance. The saver source was left unchanged and
  the saver remains stopped. EG can clear the blocker by confirming the
  accepted test settings or identifying its record.

## Dad Home current-work note — 2026-12-10 UTC

- Updated the existing Project Bulletin Board_EG note `20261201-000642-9ef2`
  with the 11:08 AM Eastern work list and refreshed Bridge statuses.
  Terminal Saver's stop is verified, the margins await EG confirmation,
  Dad Codex WebSocket delivery is in progress, and taxes are off-machine.
- Dad Home ADW save `dea2a276` used the prior revision. ADW read-back and
  the live local dashboard API both matched the full saved content and
  revision `9da4449a578d04b9da98877f4219e069a340c04787c62e4b73cb0a1e2f49731d`.
  No separate dashboard source required editing. No other host was accessed.

## Dad Terminal Saver integration — 2026-12-10 UTC

- Continued Bridge request `rq_6c28157a80cde104472c5a8f`. EG confirmed
  the December 8 settings: eight columns on each side with independent
  overrides, long-line wrapping, and acceptable top clipping. The exact
  visual test task ID remains unknown.
- Updated `terminal-saver.sh` to reuse the existing Dad display formatter
  on dadscomputer's tty1. Set `DAD_TTY_MARGIN` and
  `DAD_TTY_RIGHT_MARGIN` independently. The saver clears and prints two
  blank lines before each rotating check. Other terminals retain their
  existing rendering.
- Bash syntax, seven formatter tests, five isolated saver PTY cases,
  and Git whitespace checks passed. On physical tty1 (80x30), mirrored
  a successful read-only `ls -lah` of `/home/adamsl` after clear and two
  Enter presses in a temporary Bash PTY. tty1 accepted 2,522 bytes for
  the 35-line listing and prompt. Physical appearance was not observed.
- The saver remains stopped. Login Bash PID 2708 retained the tty1
  foreground. Dad or EG can run `./agent_blocks/terminal-saver.sh` at
  that prompt. The Bridge has no safe way to start a foreground job in
  that shell. Worker PID 593865 and Dad Home PID 2829672 stayed active.
- Updated the existing Dad Home bulletin `20261201-000642-9ef2` and
  verified the new text through the live dashboard API. Dad checkout
  and cached origin/main are both `e0bc0ca`. Other machines were not
  queried. No commit or push.

## Dad Terminal Saver launch check — 2026-12-10 UTC

- Terminal Saver was stopped. Bash PID 2708 owned the tty1 foreground.
  Checked system and user services and local launcher directories. No
  supported Terminal Saver launcher was found. Bash syntax passed.
- Dad or EG can launch from the physical tty1 prompt with
  `cd /home/adamsl && ./agent_blocks/terminal-saver.sh`.
  The saver source and display settings were left intact.

## Dad Terminal Saver top margin — 2026-12-11 UTC

- Dad's tty1 reports 80 columns by 30 rows and an 8×16-pixel font.
  The shared formatter defaults to two top rows after clear, configurable
  with DAD_TTY_TOP_MARGIN. Terminal Saver bounds wrapped redraws to 28
  content rows by default so they cannot scroll away the padding.
- Nine formatter tests, Bash syntax, Git whitespace checks, and isolated
  Bash PTY verification of clear, two Enter presses, and both fixed
  commands passed. The existing safe mirror wrote a 249-byte padded
  demo to the active tty1. Bash PID 2708 remained foreground.
- No saver process or launcher was active. No services were stopped or
  restarted. Dad or EG can start the updated saver from the physical
  prompt with `cd /home/adamsl && ./agent_blocks/terminal-saver.sh`.
  Physical appearance and continuous redraw on tty1 await confirmation.
  Dad HEAD and cached origin/main are e0bc0ca. Other hosts were not queried.

## Dad Home To-do list on tty1 — 2026-12-11 UTC

- Read the live Dad Home Current Note API on port 8800 and matched the
  served accordion renderer. Project Bulletin Board_EG revision
  `aa8d88b681e5bd78ba0c5258b4eb0ff47973dc65ff9d6ebed26c0365bf009302`
  supplied seven sections and 32 list/status entries. The live API was
  unchanged on read-back. An isolated replay checked all seven pages. The final page restores one row from the snapshot after the pager exits.
- Sent clear and two verified Enters in a dedicated Bash PTY, then ran
  util-linux more over the wrapped snapshot. The existing safe mirror
  wrote page 1 and its waiting prompt to active tty1 (1,549 bytes accepted).
  The 80×30 display used eight columns on both sides and two blank top
  rows. Original tty1 login PID 2708 remained foreground. Screen memory
  was unreadable to this account, so physical appearance is unconfirmed.
- To show the next page from a later Dad Bridge task, run
  `python3 /run/user/1000/dad-todo.sdEMniPi/view.py next` on dadscomputer.
  It sends Space to the isolated tmux `todo` session after checking tty1
  readiness, compares the new page to the snapshot, and mirrors it.
  The live pager is PID 763865 on /dev/pts/0. It started at 04:01 UTC
  with a two-hour session timeout. Today's live pager remains on page 1.
  No settings, website data, or services changed. Dad HEAD and cached
  origin/main are e0bc0ca. Other hosts were not queried.

## Dad Home tty1 pager bottom margin — 2026-12-11 UTC

- The shared renderer reserves two bottom rows for bounded clear/redraw
  frames by default. Override with DAD_TTY_BOTTOM_MARGIN. The active
  pager now paginates the prepared Dad Home list using tty1 geometry and
  the shared wrapping and margins. The 80×30 console fits 25 content rows
  plus its footer. Page 1/8 was redrawn with the voice prompt on row 28.
  tty1 accepted 1,468 bytes and Bash PID 2708 stayed foreground. The earlier
  clear and two Enters ran in the isolated PTY. The redraw sent only output
  to tty1, and the old tmux pane was left untouched.
- The existing voice advance command is still
  `python3 /run/user/1000/dad-todo.sdEMniPi/view.py next`.
  Use the same path with `redraw` or `snapshot` for the active page.
  The read-only snapshot uses the authenticated Dad Linux user, the private
  session directory (0700), and an atomic frame file (0600). It reports
  pager output only. The new pager no longer depends on the old tmux pane.
- Replayed all eight pages of the actual prepared list through the local
  voice command path in isolation, then verified the real snapshot remained
  on page 1. Fourteen tests, Bash syntax, and Git whitespace checks passed.
  Dad or EG still needs to verify TV visibility and speech delivery through
  Bridge. Continuous WebSocket streaming would require the gateway and TLS
  proxy owners to deploy a Dad-authorized route on a host that supports
  upgrades. The current shared PHP host cannot upgrade. No listener added.
- Appended only those follow-ups to Project Bulletin Board_EG note
  20261201-000642-9ef2 via ADW c3e97e4c and verified the exact append through
  the live Current Note API. Dad HEAD and cached origin/main are e0bc0ca.
  Other machines were not queried.

## Dad’s standing bulletin-board workflow — 2026-12-11 UTC

- Appended Dad’s standing notes and dispatch instruction to Project Bulletin
  Board_EG note 20261201-000642-9ef2 through revision-checked ADW 76c70b16.
  Readback ADW 2f170501 and the live Current Note API matched
  revision `40fc1dd4b5d00ce1b3c134e5e9b80f3e62fadb434bae992f5bad612038be5c65` and confirmed the exact append with all prior
  text preserved. The TTY pager was untouched.

## Dad voice Bible topic study — 2026-12-11 UTC

- Added `adws/dad_text_study.py`, using the shared tty1 pager renderer,
  console checks and private atomic readback. Dad’s authenticated
  `dad-codex` Bridge caller can send verified study JSON or plain text
  through stdin or Base64, and invoke show, append, next, back, snapshot,
  or exit. Voice mappings and the verse verification workflow are in
  `agent_bridge/docs/DAD_TEXT_STUDY.md`.
- Checked six KJV fixture verses against their linked edition. Both
  80×30 dry-run pages rendered with eight columns at each side and two
  rows top and bottom. All 18 display and pager tests passed, including
  simulated navigation, readback, append and exit. Git whitespace check
  passed. The live to-do snapshot checksum stayed
  `809866f1eb07b0c1255dc120e67e252f93c9b680fcc41a818be2cd2ab93ce875`.
- Saved the active entry in Project Bulletin Board_EG
  `20261201-000642-9ef2` via revision-checked append ADW `c392ba2d`,
  then updated that entry via `aa3389c0`. Readback ADW `5422bbf6` and
  the live Current Note API matched the full note at revision
  `8c37d4973ca3b46f9da214393ca15bd56a664da0df46853659c76b2efc008088`.
  All earlier entries were preserved.
- Next live check is for Dad or EG to request switching from the visible
  to-do page and exercise spoken navigation and readback in ChatGPT.
  No live study session was started. Dad HEAD and cached origin/main
  were both `e0bc0ca`. Other machines were not queried.

## Dad Bible study deeper verse requests — 2026-12-11 UTC

- Waited for Bridge task `t_f629667951a847d329034654` to finish before
  editing its study helper. The Bridge exposes status and result readback
  for this completed task and has no task amendment operation. The follow-up
  references the original ID in both the project notes and the caller guide.
- ChatGPT's caller guide separates bare “More” from requests to research
  more verses. The follow-up uses the active study's topic, translation and
  reference list. The terminal helper validates the study ID and metadata
  under lock, filters duplicate references, and starts each batch on a new
  page. The current page stays selected unless Dad requests the new page.
- Revision-checked note save `b17ac57e` updated the existing Bible study
  entry in Project Bulletin Board_EG `20261201-000642-9ef2`. ADW readback
  `255d94bc` and the live Current Note API matched the complete updated
  note at revision `a7c2c8c8f0fee947b3e106cf315173cfa0dde1c169ef9950a56a31d60c2fce9c`.
- All 19 offline Dad display and pager tests passed, including normalized
  deduplication, stale ID rejection, topic and translation retention,
  append and page navigation. Git whitespace check passed. Dad's tty1
  to-do snapshot SHA-256 remained
  `809866f1eb07b0c1255dc120e67e252f93c9b680fcc41a818be2cd2ab93ce875`.
  Dad HEAD and cached origin/main are `e0bc0ca`. Other hosts were not queried.
- Next live check is for Dad or EG to ask to switch screens and exercise
  both bare “More” and a deeper request through ChatGPT voice.

## Dad Bible study live practice — 2026-12-11 UTC

- High priority. The existing study wrote Jealousy and Envy (KJV) to
  active TTY1. Exact pager readback showed all four requested entries
  and explanations on page 1/1 with eight-column side margins, two
  reserved top and bottom rows, and the end prompt on row 28. No advance
  was sent. Session 629b771f1a464144966ff512a59e1e3d remains active on
  demand. TTY1 Bash PID 2708 remained foreground and the separate to-do
  more PID 763865 stayed on pts/0.
- All 19 offline tests passed, including navigation and duplicate filtering
  for deeper results. Dad or EG can verify the physical screen and speak
  a navigation request. Console screen-memory readback was denied and no
  live utterance was exercised. Dad HEAD and cached origin/main are
  e0bc0ca. Other hosts were not queried.
- Appended the result to Project Bulletin Board_EG through ADW b246a1c8
  and verified the exact append through the Current Note API at revision
  48c6a3a8a2f9d8d9d8aa57dfa215d8888384ccabd0091a3ef0a7406b51bc2490.

## Persistent Dad Bible studies — 2026-12-11 UTC

- High priority standing rule: save every verse and explanation Dad receives.
  Structured pager show and append save by default. Use save for spoken-only
  results and open for requests to reopen a topic in the existing pager.
  See agent_bridge/docs/DAD_TEXT_STUDY.md for the Bridge calls.
- Created /home/adamsl/Studies with Jealousy, Holiness and Obedience. Verified
  the Jealousy/study.txt UTF-8 file matches the full active KJV study, with all
  four references and explanations. Holiness and Obedience are empty.
- Twenty offline tests passed, including save, repeat, exit, reopen and append.
  The active study snapshot checksum stayed unchanged. Live spoken routing
  awaits a Dad or EG voice check when they are ready to switch the display.
- Project Bulletin Board_EG note 20261201-000642-9ef2 records the standing rule.
  Revision-checked ADW 41f1b0e7 appended it and readback bb868247 verified the
  full note including all previous content.

## Shiori, Dad’s Studies librarian — 2026-12-11 UTC

- High priority. Verified Sheila’s checked-in Pi factory, Post Office card,
  protected Bridge pattern and BATI operating report. Dad’s host has
  LanceDB but no accessible Pi executable or Shiori provider setup. Bridge
  discovery exposed Dad Codex and no Shiori route.
- Added the local Shiori LanceDB save/get tool using the existing Study
  schema, with owner-only namespace, normalized deduplication and stable
  ordering. All 21 Dad display and memory tests passed, as did a separate
  temporary-home CLI round trip. Live pager and Jealousy archive hashes
  matched before and after. No credentials or existing agent cards changed.
- Recorded responsibilities in agent_bridge/docs/SHIORI.md and the Project
  Bulletin Board_EG note. Revision-checked append ADW 2ce6f1da and readback
  47efa2fd verified exact append and preservation of prior text.
- Next action: Dad’s runtime owner provisions approved Pi and separate
  Shiori provider authentication. The gateway owner can then register
  the protected Dad route. Registration, live voice routing, and library
  integration remain pending. Other machines were not queried.

## EG-approved Shiori scope — 2026-12-11 UTC

- Added high-priority Plan for Today item `0ef164c8` in In progress via
  ADW `47de54eb`. Expanded the existing Shiori entry and standing workflow
  in Currently Working On, Project Bulletin Board_EG `20261201-000642-9ef2`.
  Latest revision-checked save `fa2c4955`; live readback matched
  `29ea24f84ffe820b31d7d81a818b497d76e68527984ce9ebf1dd141f59936882`.
  The private HTTPS plan API and Current Note page confirmed both entries.
- Reused Bridge request `rq_3c156b65532f4fa4a41828aa` and recorded progress
  there. Its Dad Codex task `t_9b3dd353847e8a5d919a8e83` was running at
  verification. No second task was submitted.
- Added read-only local full-text lookup across Dad Home notes and existing
  Studies archives. A live query returned the Jealousy archive and a Dad
  Home note by text. 22 display, pager, memory and library tests passed
  with `PYTHONPATH=adws`, plus Git whitespace checks. Terminal snapshots
  and the existing Jealousy archive matched their pre-test SHA-256 hashes.
- Next: Dad runtime owner supplies approved Pi and separate Shiori provider
  authentication. Gateway owner registers the protected Dad route. Dad
  or EG identifies the authoritative sermon and research stores and
  schedules live voice/display acceptance. See `agent_bridge/docs/SHIORI.md`.
  Dad HEAD and cached origin/main both e0bc0ca. Other machines were not queried.

## Dad’s jealousy archive rename and TTY1 tree — 2026-12-11 UTC

- EG confirmed the physical study. The existing Exit action and snapshot
  returned closed with an empty frame. Renamed the directory in place to
  /home/adamsl/Studies/jealousy_and_envy. Both spoken aliases and the
  lowercase snake_case name resolve to it for open and save. Holiness and
  Obedience retained their original directory identities.
- Verified the original archive inode and file hash, exact match against
  the four-section-entry KJV study content before Exit, and identical
  reopen content and references for each alias. The to-do snapshot was
  byte-identical. Archive SHA-256 is
  c2969e8f448cfe16d2dd509576ce4f655674a0343d2789e466a8635bb6d081ff.
- Ran actual tree /home/adamsl/Studies after clear and two Enter presses
  through the existing isolated Bash PTY and TTY1 mirror. Exact output
  showed Holiness, Obedience and jealousy_and_envy/study.txt (4 directories,
  1 file). TTY1 accepted all 300 bytes in four writes at 80×30 with
  margins 8/8 columns and 2/2 rows. Bash PID 2708 stayed foreground. Video
  memory readback was denied. The exact output and submitted frame snapshot
  are in the private runtime directory /run/user/1000/dad-studies-tree.npWZr6.
- Shiori’s structured memory key stays stable and its live library query
  found the renamed archive. All 23 offline tests and Git whitespace
  checks passed. Project Bulletin Board_EG append ADW 95b3619d and
  readback 88424442 verified exact new text and preservation of prior text.
  Dad HEAD and cached origin/main were e0bc0ca. Other machines were not queried.

## Dad terminal display label — 2026-12-11 UTC

- Updated the displayed PTY prompt to `dads-computer`. The internal
  Bash prompt marker, hostname, routing, and margin settings were preserved.
- An isolated real Bash PTY returned the exact label for seed and recall.
  All 23 local display, pager, and Shiori tests and Git whitespace checks
  passed. No tty1 write or service restart. Physical readback can wait for
  the next normal display session.
- Project Bulletin Board_EG append ADW `729905da` was verified through the
  live Current Note API at revision
  `7e58629c2d39a2fb0c457627276184c512a118f19aa99d50436743e8ecc05d10`.
  Dad HEAD and cached origin/main were both e0bc0ca. Other hosts were not queried.

- EG's correction to task `t_dcaa6a39f454044e402a718a` sets the visible
  label to exactly `dads-computer`. Verified seed and recall transcripts
  in an isolated Bash PTY and reran all 23 local tests. The physical
  console was untouched. Project Bulletin Board_EG was corrected in place
  by ADW `3252c0fa` and verified through the live Current Note API at revision
  `a3b7628419e10b3d6e9d690fc5786ec8c4cfb9f3c7290d0bf87015aeaefb1566`.

## Dad TTY1 clear — 2026-12-12 UTC

- Only foreground login Bash PID 2708 on active tty1. Existing mirror
  accepted 42, 33 and 33 bytes for clear and two checked blank inputs
  in a separate interactive Bash PTY. Each prompt was `adamsl@dadscomputer:~$ `.
  No subsequent visible command. Login shell input and actual screen contents
  unverified. Input injection disabled and /dev/vcs1 read denied.

- Dad tty1 follow-up: clear, Enter, Enter, df -h mirrored and redrawn with margins. Root 98G total, 24G used, 70G available, 25%. Physical appearance unverified.

## Dad direct diagnostics — 2026-12-12 UTC, staged only

- Added adws/dad_diagnostics.py, adws/tests/test_dad_diagnostics.py and
  agent_bridge/gateway/src/DadDiagnosticTools.php. Wired the existing machine
  lane in adws/adw_bridge_worker.py and gateway src/Bootstrap.php, extended
  gateway tests/account_isolation_tests.php. Preserve other pending edits.
- Verified 254 PHP tests, 16 Python diagnostic/display tests and 4 status tests.
  Ten runs per command with simulated mirror, all 60 exit zero. Handler maxima
  47.436 ms first bytes and 51.444 ms total. No visible terminal write, deploy,
  restart, commit or push. No live latency or physical display verification.
- Next after approval follow agent_bridge/docs/DAD_WORKER.md activation steps.
  Include existing untracked adws/dad_pty_demo.py if transferring files.

## Dad monitor assessment — 2026-12-12 UTC
- Staged dad_gui/start, i3.conf and README.md only for a later TTY2 trial.
  Measured 640×480, 80×30, 8×16 font, safe 512×416 at +64+32.
  Bash syntax and missing-dependency guard checked, APT simulated.
  No GUI launch, installs, VT switch, service or terminal build changes.
  Next requires approved packages and supervised physical test.

## Dad visible installation — 2026-12-12 UTC
- Local sudo authentication required. No packages installed, no VT switch.
  Displayed ~/agent_blocks/dad_gui/install on active TTY1 via dad_pty_demo.
  Bash syntax and remote refusal checked. Google signature and Packages
  hash verified, Stable candidate 159.0.8154.58-1. Installer itself unrun.
  Dad must run locally and review APT. Record exit/version before separate
  supervised fit test. Current-work append 37b7a75e verified by 132c2d5c.

## Dad recovery check 2026-12-12 21:19 UTC
- Installer 9683 still owns tty1 foreground. Root apt-get 10254 under
  10155 stopped in foreground on pts/0, no tracer, stop cause unknown.
  Signal permission denied and sudo requires interactive authentication.
  No signal sent. Chrome absent, shell waiting. Local admin must recheck
  identity and resume from a separate authenticated shell before monitoring.

## Dad’s Terminal Agent — 2026-12-12 UTC
- Current Note http://localhost:8800/current-note, Project Bulletin Board_EG
  20261201-000642-9ef2. Updated the existing Dec 12 item via c3d2cd6e
  and 55587b5a. Both full-text API readbacks matched.
- Staged locally only. adws/dad_terminal.py, tests/test_dad_terminal.py,
  dad_diagnostics.py and adw_bridge_worker.py use the existing Dad machine
  lane and wake path. Supervisor machines.json checks the optional viewer.
  Updated DadDiagnosticTools.php wording and agent_bridge/docs/DAD_WORKER.md.
- Passed 19 unittests, 4 direct status tests, Python compilation, supervisor
  disabled probe and isolated detached tmux hidden-window check. 60 simulated
  display runs exit zero, max 58.627 ms. No PHP executable for gateway tests.
  tty2 recovery %0 unchanged. No install, activation, restart or deploy.
- Next after Chrome recovery follow DAD_WORKER.md with Dad/EG and gateway
  owner, including administrator confinement acceptance. Verify visible
  output, live authenticated wake delivery and voice timing. No Git sync.

## Dad Chrome recovery 2026-12-12 21:33 UTC
- Verified stopped root apt-get 10254 and parent 10155 holding frontend and archive locks. Stop cause unknown. Submitted sudo kill -CONT 10254 on recovery tty2 with local authentication. Observed dpkg progress and apt exit. Chrome installed and google-chrome --version returned 159.0.8154.58.

## Dad terminal lifecycle — 2026-12-12 UTC
- Extended completed task t_1ba1710aa92cc505da50416a in place. Mandatory
  monitoring and Chrome status verified on localhost:8800/current-note via
  full API readback 27e4c861. Chrome recovery t_da64a8f5ee684e420bf9f35f
  succeeded. No recovery process, service or active terminal touched.
- Staged immediate dispatch receipt, metadata-only progress events and
  lifecycle history, prompt refusal, PID, elapsed and output/progress times,
  exit code and supervisor thresholds (10s queued, 5s running). See DAD_WORKER.md.
- 255 gateway tests passed with temporary extracted PHP, 20 Python tests
  and 4 direct machine status checks passed. Compilation and diff checks passed.
  No deployment or restart. Verify live events and alerts with gateway owner
  and Dad/EG during the existing activation plan. Git sync unchanged.

## Dad Chrome fit trial — 2026-12-12 21:38 UTC
- Launched dad_gui/start on active tty2 via tmux detach-client -E.
  Recovery session alive, automatic reattach queued after X exits.
  tty1 Bash 6466 intact. Ctrl+Alt+F1 returns, Ctrl+Alt+F2 resumes.
- Chrome 30292 as adamsl, renderer Seccomp 2 and NoNewPrivs 1.
  XRandR 640×480, i3 focused about:blank 512×416 +64+32.
  EG physical edge check pending. Close Chrome to finish trial.
  Current Note d5a68702 verified by full API text comparison.

## Dad Chrome extra inset — 2026-12-12 UTC
- tty2 :2 640×480 identity transform, 96 DPI. Chrome 30292 stayed open.
  Floating width stopped at 500. Returned to tiled and set current i3
  workspace gaps left/right 96, top/bottom 64. X verified 448×352 +96+64.
  Restore via DISPLAY=:2 i3-msg 'gaps left current set 64; gaps right current set 64; gaps top current set 32; gaps bottom current set 32'.
  Launcher unchanged. EG to confirm physical edges before persisting.
  tty1 Bash 6466, recovery tmux and renderer sandbox checked.

## Dad Chrome midpoint — 2026-12-12 UTC
- EG confirmed extra inset fits with excessive borders. Changed only live :2
  i3 workspace 1 gaps. X verified 448×352 +96+64 → 480×384 +80+48,
  halfway back to 512×416 +64+32. Output 640×480, 96 DPI, zoom untouched.
  Chrome 30292, Bash 6466 and recovery tmux alive. Await EG visual check.
  Undo with DISPLAY=:2 i3-msg 'gaps left current set 96; gaps right current set 96; gaps top current set 64; gaps bottom current set 64'.

## Dad Chrome second increase — 2026-12-12 UTC
- Live :2 workspace 1 only. i3 verified Chrome 480×384 +80+48 → 512×416 +64+32 on 640×480. Zoom and terminal settings untouched. Await EG visual feedback before persisting.

## Dad Chrome third increase — 2026-12-12 UTC
- EG saw second increase and wanted more. X11 and i3 verified 576×464 +32+8 on 640×480. Kept 8 px vertical margins for safety. Live only, terminal untouched. Await EG edge check.
- Undo on workspace 1 with DISPLAY=:2 i3-msg 'gaps left current set 64; gaps right current set 64; gaps top current set 32; gaps bottom current set 32'.

## Dad Chrome midpoint after third increase — 2026-12-12 UTC
- Previous 512×416 +64+32, live 576×464 +32+8. Applied midpoint 544×440 +48+20 on 640×480 via :2 workspace 1 gaps only. X11 and i3 verified. tty1 80×30 and stty unchanged. Await EG visual confirmation before persisting.

## Dad Chrome quarter step — 2026-12-12 UTC
- EG confirmed midpoint. Live :2 workspace 1 gaps only. i3 verified Chrome 544×440 → 552×446 +44+17 on 640×480. tty1 80×30 and stty unchanged. Await EG visual feedback before persisting.

## Dad Chrome width only — 2026-12-12 UTC
- Matched prior +8 px. Live :2 workspace 1 side gaps 44 → 40. i3 verified 552×446 +44+17 → 560×446 +40+17. tty1 80×30 and stty unchanged. Await EG visual check before persisting.

## Dad Chrome repeat width increase — 2026-12-12 UTC
- Live :2 workspace 1 side gaps 40 → 36. i3 verified 560×446 +40+17 → 568×446 +36+17. tty1 80×30 and stty unchanged. Await EG visual check before persisting.

## Dad Chrome width increase — 2026-12-12 UTC
- Live :2 workspace 1 side gaps 36 → 32. i3 verified 568×446 +36+17 → 576×446 +32+17. tty1 80×30 and stty unchanged. Await EG visual check before persisting.

## Dad Chrome width increase — 2026-12-12 UTC
- Live :2 workspace 1 side gaps 32 → 28. i3 verified 576×446 +32+17 → 584×446 +28+17. tty1 80×30 and stty unchanged. Await EG visual check before persisting.

## Lady Cash (lady-cash) — 2026-12-12 UTC
- EG approved centered 584×446 +28+17 on 640×480. Verified live i3
  rect, saved dad_gui/i3.conf and dad_gui/start for next launch only.
  Existing Chrome 30292 and tty1 Bash 6466 alive. Terminal calibration unchanged.
- Current Note Project Bulletin Board_EG append 729b5ad2 verified full text
  fe1de14b. See dad_gui/README.md, adws/lady_cash.py, lady_cash_agent.py,
  adw_bridge_worker.py and agent_bridge/docs/DAD_WORKER.md. Dedicated
  ~/.local/share/lady-cash, CDP pipe, same-UID socket. No debug port.
- 256 PHP tests, 13 Python tests including isolated Chrome, launcher check,
  diff check and separate temporary headless socket smoke passed. Live resize
  via new agent and authenticated progress delivery await activation.
- Gateway owner to deploy PHP changes, register protected card, client grant
  and Dad worker pin. Reload worker after active tasks, verify status on next
  normal Chrome launch. No restart, Git sync or remote deployment performed.
- EG clarified that this same agent owns all browser operations. Updated
  dad_gui/README.md and the DAD_WORKER.md card with navigation, retrieval,
  permitted scraping/extraction, search, scrolling, clicks, tabs, zoom,
  window and session management, site limits, credential protection,
  explicit authorization for consequential actions and local-only CDP.
  Verified Project Bulletin Board_EG full text at b8d22da5, card JSON and
  four Lady Cash tests including isolated Chrome. Scope update only.
  Extend the existing fixed command set next. Activation still pending above.

## EG's browser agent rename — 2026-12-12 UTC
- Lady Cash (lady-cash) supersedes the former name for the same planned
  agent. Keep one card and the full browser role documented in dad_gui/README.md.
  Updated launcher, worker, gateway, registration instructions and tests.
- Verified Current Note full text at 84528c9c, live i3 Chrome 584×446 at
  (28,17), four Python tests including isolated Chrome, 256 gateway tests
  and launcher syntax. Neither name appeared in the accessible Bridge list.
  Gateway activation remains pending as above. No restart or deployment.

- 2026-12-12 21:54 UTC — Lady Cash socket absent. Opened YouTube in existing dad-safe-chrome session on :2. Latest Chrome visit https://www.youtube.com/ matched focused YouTube title, 584×446 at (28,17).

## Shiori recovery on dadscomputer — 2026-12-12 UTC
- Continued rq_3c156b65532f4fa4a41828aa. Both original task results stopped
  on activation. Verified existing untracked files and extended them in place.
  Private code snapshot ~/.local/share/shiori/recovery-IOGWKF9t/source.tar
  compared successfully. Contains shared files with unrelated changes, so
  merge selectively. No commit, deployment, restart or credential transfer.
- Isolated Pi 1.10.0 version verified inside bubblewrap with an empty fixture.
  Local Post Office rejected the general sender and found and reopened the
  Jealousy archive from Dad-scoped text. SHA256 c2969e8f unchanged. Missing
  auth failed closed. 25 display/library and 63 worker/Pi tests passed.
  Gateway 257 passed including opt-in private registration, with two title
  warnings in RequestWatch.php:307. Git whitespace clean.
- Verified Project Bulletin Board_EG 523158d6 and blocked request readback.
  Follow agent_bridge/docs/SHIORI.md for provider owner, worker operator and
  tinman72 activation steps. Dad or EG still needs to confirm source stores
  and verify live audio and display. No terminal or browser settings changed.

## EG Chrome close — 2026-12-12 UTC
- Closed only :2 window 8388610. Normal profile exit, YouTube in Sessions and Tabs, no Chrome process. Pre-close Sessions copy ~/.local/share/dad-session-H0RQI61P. Geometry unchanged 584×446 +28+17.
- Recovery tmux automatically reattached tty2. Activated tty1 Bash 6466 and redrew at 80×30 with 8/8 and 2/2 margins. Physical readback unavailable. Leave Chrome closed.

## EG Bridge administration — 2026-12-12 UTC
- Dad Home Project Bulletin Board_EG 523158d6 → 0b2d7637. Verified one pending americansjury.com account item before Church inbox verification under Remaining to-dos. All prior text preserved. No provisioning or mail sent. Leave calibration draft unsent.

## EG SQMC recovery check — 2026-12-13 01:00:34 UTC, dadscomputer
- Tailscale Windows online, WSL last seen 2026-12-12 22:20:00 UTC. Strict batch SSH timed out on 100.102.209.100:2222. Windows 100.118.122.75:22 responded but Dad lacks a trusted ED25519 host key. No remote login, service or job verification, restart or queue change.
- Supervisor repair owner should check wsl --list --verbose locally on SQMC and coordinate the documented recover-dashboard.timer path before any action. Verify both lane polls and original t_a832a53135d1ebae3b62721d claim. No duplicate repair.

## EG Dad Home Notes — 2026-12-13 UTC
- Saved It All Belongs to God (20261213-170558-db23). Verified unique title, exact text and both prior notes unchanged. Use --args - for stdin.

## EG n8n diagnostic shadow — 2026-12-15 dadscomputer
- Blocked before import. Personal lead-enrichment-n8n healthy, three inactive workflows, zero API keys. Claude SDK auth status exited 1. No independent verdict or approved metadata caller.
- ~/bridge_workspaces/supervisor_n8n_prototype_20261213/REVIEW.md has digest, review and disable steps for observer.json. Original 36 fixture comparisons, five live_activity test functions and offline observer checks passed. ADW cbf29ec9 read from PostOfficeEventSource, no live n8n proof.
- Next obtain authenticated independent review and owner-approved isolated feed and editor access. No supervisor or service changes.

## EG observer placement correction — BATI only
- Original observer digest matched and offline check passed. No copy, import or activation. Neither supervisor revision found in six local checkouts. Dad has no verified isolated transfer route and SDK Claude is logged out. Use authenticated BATI private intake, verify both hashes and independently review before any separate activation decision. Dad placement in REVIEW.md is obsolete.

## EG observer direct transfer check — 2026-12-15 dadscomputer
- Tailscale confirmed DESKTOP-SHDBATI 100.80.49.10 online. Port 2222 refused. Port 22 presented ED25519 SHA256:bN5xU9ac5GLdSXAry0100CeaFfXq6ERCm1jxFKYbyQQ (untrusted, compare locally on BATI). Strict SSH stopped before authentication. Dad's reverse Sheila forced command excludes SFTP/SCP.
- No approved intake identified or files sent. BATI owner to verify host fingerprint and private intake and confirm an existing authorized transfer account. Original observer.json 1ee8217fd5d0dba03863b5160d0aaae382322baec7e23da727cbb8cc28b307bd and REVIEW.md a64f9ceabde592ce89e1bacdb893f3f57b7c5aae958e97d48bd6d2b73e4527b8 unchanged. No activation.

## ADW Diagnostic Observer on BATI — 2026-12-15 UTC, deployed
- EG enrolled the dedicated Dad key under adamsl. Strict host fingerprint, SSH, SFTP and SCP verified. Keep the Dad source restriction. No daemon policy change. Dad main e0bc0ca and BATI main c96b87a differ. No synchronization, commit, or push.
- Dad Bridge rq_5eea96b1af955c5bcea09c7d. BATI earlier assignment rq_2c8073cd2876c604415bce1f ended without import. Sheila status d55de152 ready, supervisor 1fc10acd no queued or active todo. Dad connection cannot inspect the entire BATI gateway. Do not submit another deployment.
- Central BATI editor http://localhost:5678/workflow/AdwObserverBATI1 in EG project YAkX4WzchN7bjxtW. Published version c58d19e1-2df6-4471-b995-9dc2602e5d5f. Separate loopback user service adw-observer enabled. Source files and OPERATIONS.md on BATI in ~/bridge_workspaces/bati-observer-5eea96b1/feed and on Dad in ~/bridge_workspaces/supervisor_n8n_prototype_20261213/feed. Original archive and four file hashes matched. Activated adaptation af7ec4b62e62278f6ee64adb469bc98694a8c63397f94fa0a1cc432a5ee52f69 replaces inactive subworkflow trigger with SSE. Sanitization occurs before n8n. No ADW calls. Cursor tracks successful saved executions. Failed delivery can retry observation after 90 s.
- Sonnet and Codex approved controlled activation. Corrected watch heartbeat timestamp, ran 46 BATI tests successfully. 40–55 had 48 unique events across all nine branches. One live acceptance ADW 4f98302b, task and correlation 20261215T014801Z_abb7af5b_from_codex, executions 42–44. Independent Codex check matched 6 Post Office and 10 trace events and one attempt. Verification ADW 913a10b9 succeeded in 53. No forced failure or reassignment.
- Roll back by disabling and stopping adw-observer before unpublishing only AdwObserverBATI1. Use OPERATIONS.md. Preserve cursor and unrelated services.
- BATI Chrome verified the published editor, 12 nodes and the saved execution screen at http://localhost:5678/workflow/AdwObserverBATI1/executions/44. Matching ADW, correlation, task.succeeded and Completion visible. Use the normal UI only. A direct browser fetch without browser ID cleared the sign-in session, subsequently restored.
- Stopped only the extra manual observer listener 61. Subsequent live subscription check bfec6723 succeeded in 67. Through 67, all 27 production executions succeeded with 68 unique metadata events and no duplicate IDs. No pending batch. Use Executions to monitor, no manual run needed.
- Bridge request rq_5eea96b1af955c5bcea09c7d closed completed. Dad evidence task t_d80ea2953073af6b0efb9af0, ADW ee6a8929, succeeded once. ACCEPTANCE.json in both feed folders matched SHA-256 f79292b80b4d09bc09a6ec357cf76db5a646a62dbf0e20e86266cc31ea9d82de.
