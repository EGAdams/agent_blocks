> **Completed follow-up:** The repair is deployed, Dad’s scope is active and service blockers are resolved. Read [the final report](DAD_ENROLLMENT_COMPLETE_2026-11-29.md). The staged-only findings below are historical.

# Dad OAuth isolation — tested and staged, not deployed

Enrollment is **blocked by access to an owner service outside the gateway**.
From Dad's existing Ubuntu account, SQMC's dashboard and `/api/notes` both
answer without authentication. The notes endpoint returned nonempty JSON,
HTTP 200, without a redirect. No response content was saved or disclosed.
Gateway authorization cannot stop an unsandboxed local process making that
connection directly.

The gateway repair is implemented and staged. **Neither the live source nor
Dad's OAuth scope has been activated.** The user's deployment condition—that
isolation pass first—has not been met. A question about restricting access on
the owner side is pending. No extra sandbox or execution approval was added.

## Gateway repair

The existing REST/MCP facade still shares one task workflow. The new
`IRecordVisibility` Strategy supplies account ownership decisions to alert
tools, appended notices, request tools and REST. `Bootstrap` composes it with
the existing repository adapters and worker-pin policy. No parallel gateway
or new execution mechanism was introduced.

- A `client_scopes` binding grants access to the principal's own requests and
  relevant task/request alerts. It no longer grants shared owner visibility.
- Shared owner reads require explicit `alert_viewers` IDs. The staged
  configuration migrates all **six existing bound IDs** into that list,
  preserving their previous shared access. Dad's grant is excluded. Restricted
  bound clients cannot inherit shared visibility from matching labels or `*`.
- Alert snapshots, acknowledgements, appended notices and recently resolved
  alerts enforce ownership. Restricted snapshots omit worker contact data and
  foreign requests. Unknown alert ownership is withheld.
- Dad's pinned worker token no longer gets global alert/request snapshots;
  it receives only alerts for tasks in its pinned workspaces. This matters
  because the unsandboxed account can read that token.
- Existing task status/result/event/cancellation ownership checks are retained
  and regression-tested, including completed result bodies and log messages.
- REST and MCP agent discovery omit agents, operations and workspaces outside
  the client's task scope.
- Printer/scanner tools check task scope before returning cached records,
  even when separate device permissions contain a broad label or wildcard.
- Request evidence cannot use another account's linked task, print-status
  result or handoff result. Restricted requests cannot read the global print
  outbox indirectly through deliverables, alerts or status messages.

## MCP audit

The regression fixture enables every current family and inventories all
**86 tools**. It directly calls the **75 forbidden tools** as the restricted
client, including shared-memory search and browser, ChatGPT relay, notes/PDF
uploads, scanner, printer, Android and BATI families. Every call is denied
server-side, returns no structured private data and queues no task. The other
11 tools cover scoped submission, own task reads, filtered discovery, alerts
and supervised requests. Tests exercise their ownership checks separately.

The existing family checks also enforce ownership of scan pages/text,
downloaded files/photos and uploads. These checks are in handlers/repositories,
not just `tools/list`. Both real OAuth grants with identical client names and
ordinary API-token principals are covered.

## Verification evidence

- Original suite: **214 passed, 0 failed**.
- New tests against the original source: **215 passed, 8 failed**. Seven
  failures reproduce incorrect behavior; the other detects the missing new
  shared-visibility API.
- Final local suite: **223 passed, 0 failed**.
- Final staged suite on the gateway's PHP **8.3.37**: **223 passed, 0 failed**.
  PHP syntax validation passed for every source file. Staged source hashes
  match the final local source files.
- Validation against a private SQLite backup of the live database reused
  Dad's existing grant ID, `g_b0d8d25dd02a5cb3e65aba89`. A synthetic access token
  existed only in that disposable database copy to test the actual OAuth/MCP
  authentication path. No production token was issued or disclosed.
- The effective task policy allows exactly
  `dad-computer / dad-computer / inspect` and
  `dad-codex / dad-codex / implement`; **8,110 other combinations denied**.
- All six existing principals retain shared owner visibility in the candidate.
  Production OAuth grant rows match the preflight database copy. The live
  source hashes and live configuration bytes are unchanged; config mode 0600.
- Deployment ADW health checks **bcf627b0** and **d27fa363** passed:
  HTTP 200 and `ok=true`. The existing owner connector successfully listed
  **23 agents**. These are checks of the unchanged live gateway, not a claim
  that a deployment happened.

Run the regression suite with:

```bash
php agent_bridge/gateway/tests/run_tests.php
```

Durable sanitized evidence is in [evidence/dad_scope_20261129](evidence/dad_scope_20261129):
[final test output](evidence/dad_scope_20261129/gateway-tests.txt),
[regressions against old source](evidence/dad_scope_20261129/gateway-before-tests.txt),
[host verification and hashes](evidence/dad_scope_20261129/gateway-staged-verification.json),
[account audit](evidence/dad_scope_20261129/dad-account-audit.json),
[network confirmation](evidence/dad_scope_20261129/dad-network-confirmation.json), and
[machine/Codex probe](evidence/dad_scope_20261129/dad-execution-probe.txt).

## Dad account audit and execution

Read-only checks ran as the existing `adamsl` account on `dadscomputer`.
Credential contents were never printed, copied to the repository or sent to a
model. Checks inventoried known credential locations and file metadata; this
is not an assertion that arbitrary historical files contain no secrets.

- Private SSH key present, mode 0600. Explicit public-key-only SSH checks to
  the gateway, SQMC, BATI and R46 all returned **Permission denied**. No agent
  forwarding socket or SSH config was present in the audit process.
- Both existing Codex auth files and the worker-token file are present, mode
  0600. No standard AWS, Azure, GCloud, Git credential or netrc file was found
  in the checked locations. Worker environment inspection recorded variable
  names only. No credentials were rotated or moved.
- No active NFS/CIFS/SSHFS/9p/virtiofs shared mounts were found. Password-free
  sudo was denied. Docker and LXD sockets were not writable; the account is a
  member of `sudo` and `lxd`, so those remain capabilities to review if their
  configuration changes.
- TCP connections to the gateway and the other machines' SSH ports succeed.
  SQMC's dashboard port is also reachable. **The dashboard and notes API permit
  unauthenticated access**; this is the confirmed blocker, despite the SSH
  authentication failures.
- Existing machine health ADW **172542f7** returned **DAD: 6/6 checks passing**.
- The existing post-office `send_and_capture` ADW executed `dad-codex` with
  performer **`codex:danger-full-access`**. Task
  `20261129T154154Z_538e7f55_from_chatgpt-bridge` completed successfully. It
  created and read back the exact harmless marker in
  `~/.cache/agent_bridge/dad_enrollment_probe_20261129.txt`. The probe did not
  read credentials, contact other machines or alter repository source.

Dad's execution runtime, account permissions and unsandboxed development
capabilities are unchanged. The health and Codex probes used the existing ADW
path directly on Dad's machine; **live Dad OAuth execution remains unverified
until the enrollment gate can be passed**.

## Staging, rollback and next action

The original backup is retained unchanged:
`/home1/tinman72/agent_bridge_backups/dad_scope_20261129T151153Z/`.
Its new `gateway-isolation/` subdirectory holds:

- `original-gateway/` and `original-source-hashes.json`: source backup;
- `gateway/`: tested candidate source and tests;
- `bridge.ready.php`: standalone scope candidate plus explicit owner migration;
- `validation.sqlite`: private disposable database copy, never the live DB;
- `verify.php`, `tests.log`, `verification.json`: validation and evidence.

The containing directories are private. No live deployment occurred, so no
rollback was required. No services were restarted, grants changed, sandboxes
added, commits made or pushes performed.

Next: resolve the pending owner-side access decision. Restrict Dad's access to
owner-only services at the service/network boundary while retaining ordinary
internet and development access. Check alternate hostnames and routes, then
repeat the negative access probes. Do not activate the scope merely because
gateway unit tests pass.

After that gate passes: recheck live source/config hashes for concurrent edits;
deploy the tested source and explicit owner migration with the existing
backup available; activate the same staged grant binding; validate real owner
and Dad OAuth calls, machine health and Codex execution. Restore source/config
on failed deployment validation. Do not restore a stale database over live
OAuth activity or issue/revoke grants as part of rollback.
