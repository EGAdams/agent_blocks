# Dashboard request clutter and print handoff — 2026-11-29

Follow-through update: `rq_9d219f53d2032e2ca7ac3a83` was subsequently closed
as **cancelled / superseded by the verified deployment** after the user requested
follow-through. Its record was idle with 11 failed historical attempts and 76
succeeded tasks; a completed-close attempt was refused. This administrative
closure preserves the deployed feature and all history. Re-read confirms
`timer=closed`; alert `al_a3a5269c659a65607ff90833` is resolved and no related
alert remains active. No new task, print, mail or code change. Evidence:
[closure](evidence/dashboard_usability_20261129/working-on-request-closure.json).
Counts below describe the earlier dashboard repair checkpoint.

Deployed on SQMC. This repaired dashboard defects; it did not complete every
business request displayed by the dashboard.

## Verified repairs

- Removed the floating request list that covered the workspace and stopped at
  12 named entries. A compact notice now lives in navigation and opens What
  We're Working On. Every open request is available there, with expandable
  blockers, latest progress, deliverables and task history. Ages over a day
  display days/hours. Nothing is automatically acknowledged or cancelled.
- Fixed Notes PDF printing's incompatible handoff. The dashboard sent
  `kind=document_file` and a raw path; the real printer accepts `kind=document`
  and a catalog `document_id`. Adapted the existing staged repair from
  supervisor commit 62bf110a; private, unique temporary files now make staging
  atomic under concurrent requests. Missing attachments refuse submission.
- Fixed false complete-coverage reporting in GatewayAwareLedgerReader. A peek
  at the general queue cannot inventory worker-pinned lanes. Live supervisor
  state now accurately reports `coverage_complete=false` and names that gap.

The contributing weaknesses were a second partial request view layered over
the active workspace, incompatible application boundaries for PDF printing,
and treating a partial queue observation as complete. The existing injected
controller/read-only projection and Adapter/Decorator boundaries were reused.
No parallel application, Bridge, execution sandbox or new approval flow was added.

## Tests and deployment evidence

- JS: **3105 passed, 2 existing skipped, 0 failed**, `bun test js/tests`.
- Python: **450 passed** across printer handoff/attachments, supervisor,
  access policy, HTTP routing/static files and remediation dispatch/integration.
- New pre-fix regressions failed for the real PrintRequest/catalog handoff,
  missing attachment falsely accepted, the absent staging operation, the
  workspace-covering request notice, and false complete queue coverage.
- Browser: production localhost dashboard HTTP200, startup complete, no
  uncaught JS errors, notice opens the full ledger, details expand, Notes
  HTTP200, Notes and Terminal navigation work. Final check counted all **25**
  remaining requests, and verified no horizontal overflow at 390px.
- Authorized BATI HTTPS probes: Dashboard **200**, Notes API **200**.
- Existing dashboard deployment ADW **f90f5aca** restarted the service and
  verified page200 + service active. The separate existing adw-supervisor
  service was restarted and its persisted coverage state inspected.
- Dashboard health: **23/23 server checks up**, **7/7 SSH checks up** at triage.
- `/api/receptionist-alerts`: **zero alerts, zero source errors**. The historical
  claim that 12 urgent cards still required acknowledgement was obsolete.
- Existing remediation client authenticated successfully to gateway `/health`
  and `/agents` (both200). No model execution was inferred from this.

Browser test limits: the first MCP browser lost imports with
`ERR_NETWORK_CHANGED`. Local Chrome also had one click timeout and one startup
timeout during subsequent attempts. A clean final run completed all checks;
the intermediate timeout cause was not established. A successful final smoke
check does not prove intermittent startup delays can never recur.

Evidence: [browser result](evidence/dashboard_usability_20261129/browser-acceptance.json),
[verification](evidence/dashboard_usability_20261129/verification.json),
[deployment](evidence/dashboard_usability_20261129/deployment.json),
[desktop](evidence/dashboard_usability_20261129/requests-desktop.png),
[phone layout](evidence/dashboard_usability_20261129/requests-mobile.png),
[initial request audit](evidence/dashboard_usability_20261129/request-triage.json).

## Request reconciliation and remaining work

The obsolete Dad OAuth verification request `rq_222587eaca27582dcd1ecf69`
was completed using production acceptance `rq_62a1a872a9c9065e5bab8e27`
and its successful health/Codex/Notes tasks. No physical iPhone or actual
ChatGPT thread UI check was claimed.

Six request records received current evidence and corrected blockers. There
are **25 open: 23 blocked and 2 idle**. Updated records retain all original
tasks/history. The deployed Working On feature and restored-dashboard records
have their obsolete blockers cleared; they remain idle because historical
failed child tasks prevent a legitimate `completed` close under the existing
gateway rule. They were not relabelled successful or cancelled to remove them.

| Pasted item | Current finding / next requirement |
|---|---|
| Final deed and final affidavit printing | Existing record says both are drafts with unresolved content. No final-document claim or print made. |
| Revised one-page affidavit | Exact attachment/outbox/physical printing acceptance not exercised in this repair. |
| ADW Terminal supervision coverage | False complete coverage fixed; authenticated full queue inventory including pinned lanes remains unimplemented. |
| Dashboard errors / 12 urgent cards | Live UI works; current alert source has no cards/errors. Obsolete blocker cleared. |
| Supervisor follow-through | Existing follow-up/mail timers active; real stalled-print continuation acceptance remains unverified. Old blanket deployment blocker replaced. |
| Notes two-page PDF printing | Software handoff fixed/deployed/tested against real printer contracts. Intended version and physical output still need checking. |
| What We're Working On | Live, all requests accessible, desktop/mobile Chrome verified. Old deployment blocker cleared. |
| BATI November 20 Plan | Historical carry-over and desktop completion evidence not independently re-verified here. |
| November 21 BATI / scan goal | Current old record and scanner/filing evidence need reconciliation; no scan or filing was submitted here. |
| Automatic diagnostic emails | Existing escalation-mail timer active, prior live delivery evidence in SUPERVISOR_AUDIT. This is not a fresh SMTP/delivery/failure-recovery acceptance. No test email sent. |
| Hands-free operations on three machines | Adapter/training/deployment acceptance remains unfinished; this dashboard repair did not activate pilots or change permissions. |
| Execute agent / optional Opus | Existing real Bridge runner/client works at the authentication boundary; dispatch/status integration tests pass. Actual current-alert model execution is unverified. Optional Opus remains explicitly unconfigured/disabled. Record updated. |

Other Dad, Sheila, Scala, network-recovery and pilot requests are preserved in
the linked audit. Their appearance in a request ledger is not evidence of a
new dashboard exception. They have not been silently completed.

## Backup and rollback

Pre-repair source backup:
`/home/adamsl/backups/dashboard-usability-20261130T014629Z/`.
It includes the pre-existing WIP versions of touched files, not Git HEAD.
To undo only this repair, restore matching originals, remove the new
`working-requests-render.js`, `working-requests.css` and new test files, then
restart dashboard-server and adw-supervisor. Preserve all other WIP, access
controls, private configuration and owner-service boundary rules. Request
progress/history and the evidence-backed OAuth close are audit records, not
configuration snapshots to overwrite. Acceptance passed, so no rollback applied.

No commits/pushes, OAuth grant changes, credential copies, physical prints,
new repair-agent dispatches, or cross-machine sharing messages.
