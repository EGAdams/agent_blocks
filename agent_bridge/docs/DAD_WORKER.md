# Dad's computer on the Bridge

Dad's Ubuntu server (`dadscomputer`) runs its own Bridge worker on the **machine lane**. It serves one agent,
`dad-computer`, which answers one thing: how the computer is doing. Read only, with no model, sudo or writes.

## The call (MCP `submit_agent_task`)

    {"agent":"dad-computer","workspace":"dad-computer","operation":"inspect",
     "prompt":"{\"computer\":\"status\",\"machine\":\"DAD\"}"}

The result is one run of `adws/adw_machine_mailbox.py status` on Dad's computer: the supervisor's checks right now, todos
queued and mail held. Any other operation, field or machine name is refused. If that computer is off, the task stays queued.

## Setup (2026-11-28)

- **Unit:** `~/.config/systemd/user/agent-bridge-worker-machine.service`, copied unchanged from `agent_bridge/systemd/`.
  It is enabled, and `Linger=yes`, so it starts at boot without a login.
- **Token:** `~/.config/agent_bridge/worker_token` (0600), issued as `wsl-dadscomputer-machine`
  (id `k_1a5a1a35d3b9530782e631c1`; the `wsl-` prefix is the worker's naming, Dad's computer is native Linux).
- **Gateway `bridge.php`:** the `dad-computer` card, listed in `protected_agents`, and `worker_pins` for that token
  id alone. Backup: `~/agent_bridge_backups/pre_dad_worker_20261128_085159`.
- **Code:** `computer_status_agent.py`, `adapters/computer_status_process.py` and `machines.json` in
  `lancedb_memory/agent_bridge_worker/`.
- **Watch:** DAD's supervisor checks the unit.
- **Health:** `journalctl --user -u agent-bridge-worker-machine -f` on Dad's computer.

## Verified

- Task `t_b13451c027711dd30e896dc9` was submitted through MCP and run by that computer's worker (adw `ddaad937`, status adw
  `920cb130`): `succeeded`, "DAD: 6/6 checks passing", 0 tokens.
- **Reboot, 2026-11-28 18:20Z:** the worker started with the boot, before any login at the screen, and answered
  `t_2159f0e74ee704e89d3538ac` (6/6 checks). `dad-codex` was not retested after the reboot.

## Codex

One agent, `dad-codex`: operation `implement` (workspace_write), free-text prompt. **It has no sandbox and no jail**
(EG's decision, 2026-11-28): it can do whatever the user account on Dad's computer can, including the network, SSH keys
and the worker token. It has no sudo, because that needs a password. It starts in `~/agent_blocks` and signs in from `~/.codex-bridge`.

What still applies: only the authenticated Bridge senders may submit (`protected_agents`), only Dad's computer's
worker token is offered the task (`worker_pins`), and an answer carrying a login value is withheld.

## Switching it off, and rollback

On Dad's computer: `systemctl --user disable --now agent-bridge-worker-machine`. On the gateway: revoke the token
(`php bin/issue_token.php --revoke k_1a5a1a35d3b9530782e631c1 ~/agent_bridge_data/bridge.php`), restore
`bridge.php` from the backup (mode 600) and run `bin/migrate.php`.

## WebSocket wake delivery

The workspace implementation is opt-in through `BRIDGE_TASK_WAKE_URL` or
`--task-wake-url` on the existing `--watch --lane machine` command. The
connection drains the entire Dad pin set, including any saver work queued to
that lane. The existing worker token authenticates both the connection and
the HTTP claim endpoint. The socket sends only `ready`, `task_available`,
and `beat`. A ready or task event starts a serial drain. A beat updates
liveness. Disconnects back off from 250 ms to 30 s, and every successful
reconnection drains any tasks queued while away.

The PHP gateway subscribes to the existing Unix datagram signal before
sending `ready` and filters queued transitions to the token's pinned
workspaces. The existing monitor relay has its own listener slots. Claims
through `POST /worker/tasks/claim-next` select a task and acquire its lease
in one SQLite transaction. A retried request can recover its active lease, and a replay after settlement leaves the queue alone.
An expired unconfirmed claim goes back on the queue without spending an
execution attempt. A confirmed write lease retains the existing single-attempt
rule, because a crashed Codex process may have made external changes.
The gateway checks lease deadlines even if the queue stays idle. The
PHP stream rotates after ten minutes, so reconnection also recovers a
committed task if a submit process died before it could signal.

### Activation requires a separate deployment

1. The Bridge gateway owner, with access to the `tinman72` gateway account
   described in [DEPLOY.md](DEPLOY.md), applies migration
   `014_worker_claim_pending.sql` before replacing the PHP sources.
   Keep the existing database and pin configuration. Check the Dad worker
   bearer can open `GET /worker/task-wakes` through the configured proxy
   without response buffering, and that other worker bearers get 403.
2. On an approved WebSocket-capable host, the gateway or proxy operator runs
   the relay on loopback. It forwards the bearer to the fixed HTTPS
   gateway, so the host and TLS terminator must be trusted with that bearer.
   Install `aiohttp` (3.12 or newer) and `pydantic` in the relay environment.
   Forward `/worker/task-available` from a TLS endpoint to the relay with
   WebSocket upgrades and the Authorization header enabled. Do not log
   Authorization headers. Keep the existing PHP and SQMC monitor routes.

   ```bash
   PYTHONPATH=lancedb_memory python -m agent_bridge_worker.live.websocket_relay \
     --gateway https://bridge.americansjewelry.com/api/agent-bridge/v1 --port 8098
   ```

3. Dad's worker operator adds `aiohttp` to the existing worker virtual
   environment, sets `BRIDGE_TASK_WAKE_URL=wss://<approved-host>/worker/task-available`
   on Dad's machine-lane unit only, then restarts that unit when authorized.
   Verify that an idle synthetic task is claimed in under one second and
   supervisor contact continues during an idle period. To roll back the
   worker, remove the variable and restart it once. Leave migration 014
   in place so the database retains its history.

Local acceptance uses an isolated PHP gateway, relay and worker watcher.
Run from `lancedb_memory/` with PHP CLI and PDO SQLite installed.

```bash
BRIDGE_TEST_PHP="$(command -v php)" python -m pytest -q -s \
  agent_bridge_worker/tests/test_websocket_wake.py
```
