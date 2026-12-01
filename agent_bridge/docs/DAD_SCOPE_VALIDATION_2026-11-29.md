# Dad's client scope validation — 2026-11-29

Follow-up: [gateway isolation repair and Dad account audit](DAD_OAUTH_ISOLATION_2026-11-29.md).
The repair is tested and staged; owner-service network access still blocks activation.

The requested configuration entry was backed up and staged on the gateway,
but **not activated**, because private-resource isolation failed validation.
The live configuration remains byte-for-byte identical to the backup.

Authorized target: `tinman72@americansjewelry.com:2222`, configuration
`/home1/tinman72/agent_bridge_data/bridge.php`. No changes were made on Dad's computer.

Remote backup and evidence directory:
`/home1/tinman72/agent_bridge_backups/dad_scope_20261129T151153Z/`.
It contains the original `bridge.php`, the proposed `bridge.candidate.php`,
the `validate.php` verification script and sanitized `verification.json`.
Directory mode is 0700; configuration files are 0600.

## Checks actually performed

- Established existing SSH access with BatchMode; no credentials were printed.
- Backed up the live file and checked its bytes against the original.
- Added exactly the requested grant entry in the staged copy. PHP 8.3.37
  accepted both the candidate and original with `php -l`.
- Compared evaluated configuration arrays: removing the new entry from the
  candidate yields exactly the original configuration, including all existing
  permissions. The target OAuth grant exists and is active. Database access
  used SQLite read-only mode and `PRAGMA query_only`; no OAuth grants, tokens,
  registry entries or database migrations were changed.
- Used the deployed `Bootstrap`, `ClientScopes`, `PolicyAuthorizer` and live
  `SqliteAgentRegistry` to evaluate the candidate. Exactly two task combinations
  were allowed: `dad-computer / dad-computer / inspect / read_only`, and
  `dad-codex / dad-codex / implement / workspace_write`. All 8,110 other tested
  combinations were denied, including other registered agents and workspaces,
  unsupported operations, unknown targets and filesystem paths.
- The deployed `ClientTasks::status` returned 404 for a task owned by another
  client, using Dad's principal ID; task contents were not returned or printed.
- **Failed:** deployed `AlertViewers::allows` returns false for Dad's principal
  under the original configuration, but true with the proposed entry. It
  automatically trusts every key in `client_scopes`. `AlertTools`,
  `AlertNotice`, and `RequestTools` use this same authorization. In particular,
  `RequestTools::call` passes that decision as `$all` to request listing/status;
  `RequestWatch::listing` uses an unrestricted owner filter when `$all` is true.
  The candidate therefore grants shared alert access and access to other
  clients' request records. This was established from deployed code and the
  deployed authorization decision; no private records were retrieved.
- Existing documentation, `DAD_WORKER.md`, states that `dad-codex` has no sandbox
  and can access the local user account's files, network and SSH keys. This
  session did not exercise that access or change it. Gateway task limits alone
  cannot establish that those credentials cannot reach other machines.
- Existing Deployment ADW gateway health check passed before and after staging:
  ADWs `e11ee75e` and `380a521e`, each verified HTTP 200 with `"ok":true`.
- Final `cmp` confirms the live configuration equals the backup, with mode 0600.

## Result and next action

`VALIDATION_FAILED_NOT_ACTIVATED`. No live write occurred, so restoring the
backup was unnecessary. Existing configuration permissions and OAuth grants
were preserved. No sandboxes, service restarts, task submissions, commits or
pushes were performed.

Before activating Dad's binding, separate the gateway's shared alert/request
permissions from client task scopes while retaining existing clients' rights.
Any claim about cross-machine access through the unsandboxed Codex process
also requires checking the local account's existing network credentials and
permissions. Those changes were outside this configuration-only operation.
