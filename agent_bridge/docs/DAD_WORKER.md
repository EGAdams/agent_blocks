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
