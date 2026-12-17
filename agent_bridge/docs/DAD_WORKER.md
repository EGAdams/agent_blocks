# Dad's computer on the Bridge

Dad's Ubuntu server (`dadscomputer`) runs its own Bridge worker on the **machine lane**. The
`dad-computer` agent handles status and optional direct terminal diagnostics.

## Dad’s Terminal Agent · dad-terminal (staged, off on the worker by default)

The named MCP action `dad_terminal_diagnostic` takes exactly one field, for example
`{"command":"df -h"}`. Choices are `df -h`, `free -h`, `uptime`, `lsblk`,
`systemctl --failed` and `ip -br addr`. It uses the existing authenticated queue,
worker pin and inspect/read_only policy. Anyone granted that scope on dad-computer
can also submit the JSON prompt directly, so review those grants before enabling.
The equivalent submit_agent_task envelope is

    {"agent":"dad-computer","workspace":"dad-computer","operation":"inspect","approval_mode":"read_only","prompt":"{\"computer\":\"diagnostic\",\"machine\":\"DAD\",\"command\":\"df -h\"}"}

The persistent worker executes fixed absolute argv as its normal user, with a clean
environment, no shell and no terminal input. Combined stdout/stderr is capped at
8192 bytes with a three-second command deadline. Oversized, timed-out, suspicious
or credential-bearing output detected by the filters is withheld on both paths.
Ordinary network addresses, unit names and mount paths are diagnostic data.
Review access accordingly. Filters cannot recognize every possible secret in a label.

For hands-free use, map a spoken request for one listed command to the named
tool. Speak a brief summary and report any timeout, authentication request or
unavailable display. Never request a password, retry as root or forward
unrecognized commands to Codex automatically. The protected dad-computer
machine lane runs dad-terminal directly, including on WebSocket wakes when
configured below. No extra task poller is needed.

The dedicated viewer accepts display data only over a private Unix socket.
It reuses dad_pty_session peer checks, runtime directory and prompt. The
demo Bash service remains separate. The viewer redraws only its own pane when
selected on active tty2 in recovery. Clear and two blank prompts represent
clear, Enter, Enter without injecting keystrokes. The display uses eight columns
on each side and two rows above and below by default. Long results are clipped
to the frame. The Bridge receives the full filtered result within the byte limit.
exit_status is the process return code (negative for signal). verified applies
to command success only. Null tty_bytes means unconfirmed write. Even a byte count
does not prove physical display. first_output_ms measures handler entry to first
child bytes, null for none. total_ms includes buffering, checks and attempted
mirror. Neither includes queueing, gateway polling or network time. A busy machine
lane can delay a diagnostic behind Codex. The action acknowledges dispatch immediately with task_id and queue state.
Use get_agent_task_status for events and get_agent_task_result for the final
record. Never resubmit to fetch output.

Lifecycle monitoring is mandatory before activation. The queue records dispatch
time. The worker publishes running, stopped, waiting for input, completed and
failed events with PID, elapsed_ms from worker entry, Unix last_progress_at and
last_output_at timestamps, and exit_status when available. The lifecycle list
retains transitions if progress delivery fails. Pipe readiness drives updates.
While the child runs, check stop and resume signals at most 100 ms apart.
On a recognized prompt, withhold output and end the command. Never read,
display, store or transmit password input. The supervisor checks diagnostics
at each queue watch refresh with defaults of 10 seconds queued or 5 seconds
since claim. A command timeout at three seconds follows the failure alert path.
Verify dispatch, progress and supervisor delivery on the deployed gateway.

### Activation by operators after approval

1. Wait for Dad or EG to release the display after Chrome recovery. Complete
   the standing administrator AppArmor and post-reboot acceptance checks in
   DAD_PTY_DEMO.md before exposure. Review coverage for the new viewer separately.
   Include adws/dad_{terminal,diagnostics,pty_demo,pty_session}.py, the machine
   worker and supervisor machines.json. From the repository root as Dad,
   start a separate detached window once. Never reuse the recovery shell.

       tmux new-window -d -t recovery: -n dad-terminal "$PWD/lancedb_memory/.venv/bin/python" "$PWD/adws/dad_terminal.py" view
       mkdir -p ~/.config/dad-terminal
       touch ~/.config/dad-terminal/enabled
       lancedb_memory/.venv/bin/python adws/dad_terminal.py health

   Select dad-terminal with the tmux window chooser when ready. The supervisor
   probes the viewer after opt-in. A hidden window is healthy and receives no
   output. A missing or stalled listener fails the probe. The existing unit
   check covers the worker. Neither check proves end-to-end delivery.
2. When the machine lane is idle, run `systemctl --user edit agent-bridge-worker-machine.service`
   and add the following drop-in, then run `systemctl --user daemon-reload` and
   `systemctl --user restart agent-bridge-worker-machine.service`.

       [Service]
       Environment=DAD_TTY_DIAGNOSTICS=1

3. On the gateway install src/DadDiagnosticTools.php and the require and family
   registration from src/Bootstrap.php alongside AgentTaskTools.php. Merge only
   these hunks if other changes are pending. Keep dad-computer protected and
   pinned to Dad, with the intended client granted dad-computer agent and
   workspace, inspect and read_only. No migration, public port or new worker.
4. Refresh the Star Trek Bridge connector tools in ChatGPT (reconnect if cached).
   Verify authenticated MCP tools/list includes dad_terminal_diagnostic and the
   six choices. When the display is free and EG approves, use tools/call with
   `{"name":"dad_terminal_diagnostic","arguments":{"command":"df -h"}}`.
   Compare output and exit_status with the physical screen and measure client
   elapsed time separately. To disable, remove just the environment line and
   reload/restart the idle worker, then remove the gateway family registration.
   Remove ~/.config/dad-terminal/enabled and close only the viewer with Ctrl-C
   in its own window. Leave recovery running.

### Offline checks from repository root

    export PYTHONPATH=adws:lancedb_memory
    lancedb_memory/.venv/bin/python -m unittest adws/tests/test_dad_{terminal,diagnostics,pty_display}.py
    lancedb_memory/.venv/bin/python adws/tests/test_dad_diagnostics.py
    (cd agent_bridge/gateway && php tests/run_tests.php)

The benchmark runs ten iterations per command, rendering in memory at 80 columns.
On Dad on 2026-12-12 all 60 exited zero. Maxima were 47.436 ms to first
bytes and 51.444 ms total. Live end-to-end latency remains unmeasured.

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

## Lady Cash

Use the existing lady-cash agent for all browser work. See dad_gui/README.md for its role, authorization rules and current command limits.

Deploy LadyCashTools.php, Bootstrap.php and AlertWatch.php together.
The gateway owner must add this card to the private gateway configuration.

    {"name":"lady-cash","display_name":"Lady Cash","description":"Lady Cash (lady-cash) owns all browser operations on Dad’s computer, including website navigation, page retrieval, search, scraping and extraction of permitted accessible content, scrolling, clicking, tabs, zoom, window controls and browser session management. Respect site access controls. Keep credentials, cookies and tokens out of prompts, logs and results. Require explicit authorization for each consequential action. Keep CDP local to the private Chrome pipe. Currently limited to fixed commands.","operations":["implement"],"workspaces":["lady-cash"],"write_workspaces":["lady-cash"]}

Protect the agent and pin it only to Dad's machine worker. Grant only the
intended chatgpt-bridge client the matching agent, workspace and implement
operation with workspace_write. Keep dad-computer read-only. Reload the
machine worker after active tasks finish. Use the next normal dad_gui/start
session. Never retrofit debugging onto a running browser.

Verify lady_cash_control with {"command":"status"} and follow its task ID
through progress and completion. Expect rect [584,446,28,17]. Commands run
directly on the authenticated machine worker without Codex. The Bridge
queue still applies. Check 10s queued and 5s running alerts. See
dad_gui/README.md for commands. Remove the grant to disable remote control.
