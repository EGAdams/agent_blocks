# Cashy on Dad’s computer

The local agent, workspace and session are all `cashy-dad`. The ADW accepts
`DAD` or `dadscomputer` as the request machine and checks the real hostname
before invoking Chrome. The Post Office card accepts only `dad-chatgpt-bridge`
and offers only `inspect`. EG’s tax browser work stays on BATI.

## Local checks

Run from `/home/adamsl/agent_blocks` using the private runtime:

```bash
printf '%s\n' '{"cashy":"status","machine":"DAD","session":"cashy-dad"}' |
  ~/.local/share/cashy-dad/venv/bin/python adws/adw_cashy_dad.py
printf '%s\n' '{"cashy":"probe","machine":"DAD","session":"cashy-dad"}' |
  ~/.local/share/cashy-dad/venv/bin/python adws/adw_cashy_dad.py
CASHY_DAD_E2E=1 ~/.local/share/cashy-dad/venv/bin/python -m pytest -q adws/cashy/tests/test_dad_chrome.py
```

`status` checks Google Chrome’s executable and version. `probe` starts
sandboxed Chrome, opens a fixed synthetic page and verifies its DOM through
Cashy’s existing CDP connection. The acceptance test runs the existing
Cashy account and statement actions against a loopback-only pretend bank.
The test simulates the user’s authentication transition using the fixture,
without submitting a form.

Each run uses a fresh profile under `/home/adamsl/.local/share/cashy-dad`,
with a random loopback DevTools port and a separate temporary database.
Chrome starts with a clean home, sync disabled and name resolution restricted.
The probe reports fixed verdicts and closes Chrome and removes its profile.
It accepts no URL, banking action, credential or MFA inputs.

On Dad’s Ubuntu, Chrome for Testing 159.0.8154.59 reports its version from
`~/.local/share/cashy-dad/chrome/chrome-linux64/chrome`; missing Ubuntu
libraries were unpacked under `~/.local/share/cashy-dad/chrome-libs`.
Ubuntu AppArmor blocks the private binary from creating its sandbox.
Dad’s Ubuntu administrator can install supported Google Chrome at
`/opt/google/chrome/chrome` with the distribution’s Chrome AppArmor policy,
then rerun the local checks. The adapter prefers that system Chrome.
Use the sandboxed path for acceptance.

Live login remains unavailable. Dad’s tty1 and Dad Home provide no private
graphical Chrome login surface. EG and Dad would need to provide an approved
user-operated Chrome session before enabling any real bank operations.
Keep DevTools local and authentication in the user’s hands.

## Registration

The working tree registers the local Post Office card in
`lancedb_memory/agent_comms/agents.json` and Dad’s machine-lane membership in
`lancedb_memory/agent_bridge_worker/machines.json`. A temporary local Post
Office can dispatch the ADW. The live Dad Bridge agent list does not contain
`cashy-dad`.

For separate activation after EG’s approval:

1. The Dad worker operator reruns the sandboxed checks above and restarts the
   Dad machine worker during an idle window to load the machine-lane mapping.
2. The Bridge gateway administrator (`tinman72` on the Bridge host) backs up
   `~/agent_bridge_data/bridge.php` and its database. Add an inspect-only
   `cashy-dad` agent with workspace `cashy-dad` and no write workspaces.
   Add it to `protected_agents`, append just that agent/workspace to Dad’s
   existing `dad-chatgpt-bridge` client scope, and append its workspace to
   Dad’s existing worker pin. Leave other scopes and pins intact.
3. Lint the config and seed it with the existing gateway `bin/migrate.php`.
   Confirm Dad’s agent list and submit synthetic status and probe requests
   only. Verify a different client or worker cannot use the lane.

No gateway changes or service restart were made for this work.
