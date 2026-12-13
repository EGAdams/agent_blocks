# Operational runbook (approval required)

This runbook is a release gate, not permission to operate. Development and
verification remain offline with fixtures. Do not copy live data, credentials,
archives, or settings; do not change services; do not wipe anything.

1. Inventory BATI/WSL binds, Docker storage, volumes, images, service groups,
   E: archives, finance/auth paths, and the current single writer. Record
   independently measured peak usage, not the preliminary 13/18/30/68 figures.
2. Confirm Dad's Ubuntu version, free space, filesystem/mount behavior, and
   SSH host fingerprint. Key authorization is currently missing and must be
   established by an operator through the approved channel; this suite will
   not create or copy keys.
3. Stage and verify encrypted backup manifests and a disposable restore
   rehearsal. A backup without a successful restore rehearsal is not a gate.
4. Obtain explicit operator approval for transfer and outage. Transfer only
   the approved service group's fixture-listed artifacts. Fence BATI as the
   single writer before any service starts on Dad.
5. Move one service group at a time: infrastructure, agent-bridge, finance,
   then observability. Validate health, mounts, logs, auth boundaries, and
   read/write ownership after each group. Finance/auth data gets separate
   approval and must never appear in n8n, ledgers, or Object Debugger output.
6. Obtain explicit cutover approval. Keep rollback evidence and the old writer
   fenced until acceptance is recorded. On failed validation, stop, preserve
   evidence, restore the rehearsed backup, and use the rollback gate.
7. Rebuild BATI, repeat inventory/capacity/backup gates, transfer back one
   group at a time, validate, then obtain a separate return-cutover approval.

The inactive monitor at `n8n_workflows/docker-migration.json` reports each
phase's status, gate state, and evidence count. Its manual trigger starts with
no evidence or approvals and reports blocked phases. The fixture tests supply
approved gates and evidence counts to verify parity with the Python coordinator.
The monitor does not grant approvals, write files, or run shell commands.
