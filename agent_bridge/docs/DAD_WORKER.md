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
- **Not verified:** a real reboot. Boot start rests on the unit being enabled with linger on.

## Codex (added 2026-11-28, NOT WORKING YET)

Agents `dad-codex` (inspect, explain; reads that computer's `~/agent_blocks`) and `dad-codex-writer` (implement;
writes `~/bridge_workspaces/dad_sandbox` only), commit cdc15d3, gateway backup `pre_dad_codex_20261128_091044`.

Tasks reach Codex, but it cannot run any command: Ubuntu's `bwrap-userns-restrict` AppArmor profile denies the inner
sandbox its namespace. Read `t_6556c9bd1a487f7ad93236e6` came back `succeeded` having checked nothing; write
`t_395acf07cfef8019ddd69966` failed. Legacy Landlock does not help (Codex 0.172 still requires bubblewrap).
`agent_bridge/allow_codex_sandbox.sh` (sudo, `apply`/`undo`) is the proposed fix, **untested** and EG's decision.

## Switching it off, and rollback

On Dad's computer: `systemctl --user disable --now agent-bridge-worker-machine`. On the gateway: revoke the token
(`php bin/issue_token.php --revoke k_1a5a1a35d3b9530782e631c1 ~/agent_bridge_data/bridge.php`), restore
`bridge.php` from the backup (mode 600) and run `bin/migrate.php`.
