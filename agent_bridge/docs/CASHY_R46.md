# Cashy on R46 over the Bridge

ChatGPT (or Toyota) drives **Cashy on R46** — Mom's Windows computer, hostname `Rosemary46`, WSL user
`adamsl` — through the Star Trek Bridge. Cashy runs on R46 and controls R46's own visible Chrome over
loopback DevTools. Since 2026-11-27 that is the **everyday Chrome** through the relay on `127.0.0.1:9223`
(see *The everyday Chrome* below), not the debug Chrome on 9222. Nothing on R46 listens to the network. The worker reaches the gateway
outbound, the same way the home worker does, and SQMC never connects to R46.

Verified live on 2026-11-11: Bridge → R46 worker → Cashy → Chrome. The Fifth Third login tab
(`secure.53.com/olb/login`) is visible on R46's desktop, and later tasks reuse the same session and tab.

## The path

```
ChatGPT ──MCP──> gateway (HostGator) ── task for agent/workspace cashy-r46
                     │  worker_pins: cashy-r46 is offered only to R46's worker token
                     ▼
R46 WSL: agent-bridge-worker-machine.service  (adw_bridge_worker.py --lane machine, worker wsl-rosemary46-machine)
                     │  CashyMachineAgent (lancedb_memory/agent_bridge_worker/cashy_agent.py)
                     ▼
uv run adws/adw_cashy_<op>.py --session=… --actor=<Bridge sender> --port=9223
                     ▼
everyday-chrome-relay.service  (adws/adw_everyday_chrome_relay.py, 127.0.0.1:9223, one upstream connection)
                     ▼
R46 Windows Chrome (the everyday Chrome, EG's own trusted profile, visible)
```

## The everyday Chrome (2026-11-27)

Fifth Third asked the debug Chrome's separate profile for phone verification nobody can receive; R46's
everyday Chrome is a device the bank already trusts, and signing in there needed no phone. So `machines.json`
gives R46 `"chrome_port": 9223, "launch_chrome": false`: Cashy drives the relay (`adws/chrome_relay/`, read
its `DESIGN.md`), and she never starts the debug Chrome as a fallback.

- The everyday Chrome must have **chrome://inspect/#remote-debugging** turned on (EG did, once).
- Chrome shows an **Allow** box for each new DevTools connection. The relay holds one connection, so EG
  clicks Allow once per Chrome start, the first time somebody asks Cashy for something. Until he does, Cashy's
  call fails quickly with "click Allow in Chrome on this computer, then ask again". Nothing clicks Allow on
  its own: it is Chrome's consent prompt. It is pressed for a person only on their say-so (see "Hands-free
  approval" below).
- While connected, Chrome shows "controlled by automated test software"; Fifth Third did not object.
- If Chrome isn't open, the relay answers 503 and Cashy says so.

There are two checks on the target machine:

1. **Gateway.** `worker_pins` in `~/agent_bridge_data/bridge.php` maps R46's worker token id to
   `cashy-r46`. Other workers are never offered that workspace, and if one tries to claim it the gateway
   returns 409 `pinned_elsewhere`.
2. **Worker.** `machine` is required in every task. A task that names another machine is refused, and the
   refusal names both machines and says "nothing was opened here". `machines.json` maps a hostname to its
   alias and agent.

If R46 is off, the task stays `queued`. No other machine will take it. Cancel it, or wait.

## Calls (MCP `submit_agent_task`)

`agent` and `workspace` are both `cashy-r46`. `prompt` is JSON. The fields `machine` and `session` are
required in every call.

| operation | Bridge `operation` | prompt |
|---|---|---|
| status | `inspect` | `{"cashy":"status","machine":"R46","session":"r46-bridge"}` |
| list_options | `inspect` | `{"cashy":"list_options","machine":"R46","session":"r46-bridge"}` |
| read_page | `inspect` | `{"cashy":"read_page","machine":"R46","session":"r46-bridge"}` |
| open_bank | `implement` | `{"cashy":"open_bank","machine":"R46","session":"r46-bridge","bank":"fifth_third"}`; presses Log In if Chrome filled the form |
| open_bank (FNBO) | `implement` | `{"cashy":"open_bank","machine":"R46","session":"r46-fnbo","bank":"fnbo"}`; its own session, so the Fifth Third tab is left alone |
| logged_in | `implement` | `{"cashy":"logged_in","machine":"R46","session":"r46-bridge"}`; only after EG says he is signed in |
| pause / resume / stop | `implement` | `{"cashy":"pause","machine":"R46","session":"r46-bridge"}` |

The full call:

```json
{"name":"submit_agent_task","arguments":{"agent":"cashy-r46","workspace":"cashy-r46","operation":"inspect",
 "prompt":"{\"cashy\":\"status\",\"machine\":\"R46\",\"session\":\"r46-bridge\"}"}}
```

**Polling.** Poll `get_agent_task_status {task_id}` until `state` is final, then call
`get_agent_task_result {task_id}`. Waiting 10–15 s between polls is enough. When idle, the R46 worker
polls the gateway every 60 s; after a task it polls every 10 s for a while. So the first task after a quiet
spell can take up to a minute to be claimed.

**Result.** `summary` starts with `[R46 rosemary46 session r46-bridge: <state>]`. `details` contains:

- `machine`: `{hostname, alias, agent}`
- `session`
- `actor`: the real Bridge sender
- `state`, `bank`, `tab` (the DevTools target id)
- `url`: sanitized, with no query string
- `title`: with digit runs masked to their last 4
- `task`, `question`, `events`

## Rules (enforced in code)

- **The actor is the real sender** (`chatgpt-bridge`, `toyota-bridge`), never `user`. Cashy lets only
  `user` approve a consequential step. So a Bridge caller can open and read a bank page, but it can never
  approve a transfer or a payment. The prompt cannot carry an `actor` field: any field outside
  `cashy, machine, session, bank` is refused.
- **No credentials.** Nothing types, reads or asks for a password or code. EG signs in by hand, or lets
  Chrome's own password manager fill the password (EG approved that, 2026-11-27); Cashy never sees it.
- **The bank's own domain.** `open_bank` reports "the login page is ready" only once the tab is on one of the
  profile's hosts or a subdomain of one. `evil53.com` does not count. If the tab doesn't get there within
  20 s, the call fails. Fifth Third goes `www.53.com` → `secure.53.com/olb/login-redirect.html` →
  `secure.53.com/olb/login`.
  FNBO sends `www.banking.fnbo.com` to the `www.fnbo.com` homepage, where the sign-in panel opens from
  its **Log In** button. EG presses that himself; Cashy doesn't.
- **One session, one tab.** Repeating `open_bank` on the same bank navigates the session's existing tab;
  it doesn't open another. Cashy never closes the browser, and the relay has no way to.
- **Nothing is copied off R46.** That covers browser profiles, cookies and bank sessions. The debug Chrome
  uses its own profile on R46, and the everyday Chrome is driven where it is.

## After EG says "I'm logged in"

1. `logged_in` (`implement`). Cashy checks the page rather than taking the claim on trust. The result
   should be `state: ready`.
2. `list_options` (`inspect`): what the signed-in page offers.
3. Then wait for EG's next instruction. Bridge callers still can't approve a transfer or payment.

## Setup on R46 (already done)

- Unit `~/.config/systemd/user/agent-bridge-worker-machine.service` (source:
  `agent_bridge/systemd/`), enabled. Token: `~/.config/agent_bridge/worker_token`. Under systemd, the
  worker re-registers WSL interop and adds `/mnt/c/Windows/System32` to `PATH` so it can start Windows
  Chrome.
- `lancedb_memory/.venv` (pydantic) runs the worker. `uv` (`~/.local/bin`) runs the Cashy ADWs.
- Unit `~/.config/systemd/user/everyday-chrome-relay.service` (source: `agent_bridge/systemd/`), enabled:
  `uv run adws/adw_everyday_chrome_relay.py --port 9223`. It reads Chrome's port from
  `C:\Users\rbarn\AppData\Local\Google\Chrome\User Data\DevToolsActivePort` on every connect and logs
  connections, tab ids and method names only. `curl -s 127.0.0.1:9223/json/version` shows `Relay-Connected`.
- Health: `systemctl --user status agent-bridge-worker-machine` and
  `journalctl --user -u agent-bridge-worker-machine -f`.
- Gateway: `WorkerPins.php`, plus `worker_pins` in `bridge.php`, plus the `cashy-r46` agent seeded by
  `php bin/migrate.php ~/agent_bridge_data/bridge.php`. Rollback copies are in
  `~/agent_bridge_backups/pre_pins_20261111_191544` and `bridge.php.pre_cashy_r46_*`.

## Tests

- `cd lancedb_memory && .venv/bin/python -m pytest -q agent_bridge_worker/tests`. `test_cashy_agent.py`
  covers routing, wrong or unknown machine, required fields, session continuity, actor never `user`, no
  field injection, Cashy unavailable, title masking, argv, the pinned lane, and that the relay machine never
  asks for `launch_chrome`.
- `cd adws && uv run --quiet --with aiohttp --with pytest pytest -q chrome_relay/tests`: the relay against a
  fake Chrome (one upstream connection, sessions kept apart, ids restored, Origin/Host refused, 503, a slow
  Allow answered quickly).
- `cd adws && uv run --quiet --with pydantic --with pytest --with aiohttp --with lancedb --with pyarrow
  pytest -q cdp_browser/tests/test_cdp_unit.py cashy/tests`. These cover the domain check and the
  "no execution context yet" retry.
- Gateway: `php tests/run_tests.php` and `php tests/pin_tests.php` on a host with PHP.

## Account navigation (2026-12-01)

Bridge agent `cashy-r46`, prompt always names `machine` and `session`:

| operation | mode | extra fields |
|---|---|---|
| `foreground` | implement | none: raises the bank's Chrome window |
| `click_login` | implement | none: presses a visible Log In button; nothing is typed |
| `allow_chrome` | implement | `said`: the words the person just said (see "Hands-free approval") |
| `list_accounts` | inspect | none: names and last four digits |
| `select_account` | implement | `account`: name and/or last four (`"Essential Checking 5938"`; `5938` alone is ambiguous) |
| `recent_transactions` | inspect | `account`, `count` (default 10, at most 25), `page` |

Rows come back in `details.result` only: never in the summary, ADW logs, run records or events.
The tile click is the only click `select_account` makes, and only on a uniquely matched account tile.
Fifth Third shows a day balance per date, not a running balance per row (`balance` is null).
`BankProfile.accounts_url` is opened when no Accounts menu entry is on offer. Verified live 2026-12-01 through the Bridge.

## When Windows or Chrome is out of reach (2026-12-05)

**Interop.** Every WSL distro on R46 shares one binfmt_misc table. On 2026-12-05 the `WSLInterop` entry vanished,
about when the second distro (`Ubuntu`) was last written (07:15; inferred cause, not reproduced). Running an `.exe`
directly then fails, and the old message blamed `accept4 failed 110`, although the sockets were healthy.

- `browser_control/windows_exec.py` names `/init` at each launch while the entry is missing, so Bridge desktop,
  R46 Terminal and the ADWs below need no root and no WSL restart. Anything else running an `.exe` directly still
  fails until the entry is back (needs root):
  `sudo sh -c 'echo :WSLInterop:M::MZ::/init:PF > /proc/sys/fs/binfmt_misc/register'`
- `uv run adws/adw_r46_interop.py` reports the state (read-only).
- The machine watch on R46 now checks `wsl-interop` and the `everyday-chrome-relay` unit.

**The Allow box.** When a DevTools connection is left waiting, the relay brings Chrome forward
(`chrome_relay/attention.py`, once per attempt). The relay never clicks Allow. The relay gives up after 90 s; asking again
shows the box again.

**The login page without DevTools.** `uv run adws/adw_r46_bank_desktop.py --bank fifth_third` opens the profile's
own login URL in the everyday Chrome (or focuses the window already titled with the bank) and verifies it is in
front. When `open_bank` can't reach Chrome, the worker runs it; the task still reports **failed**, because Cashy
can't read the page until Allow is clicked.

**Real time.** Unchanged: the gateway's shared host can't hold WebSockets. Wakes come over Bridge Live's HTTPS
stream (`LIVE_EVENTS.md`), and the workers' fallback check remains.

Tests: `cd adws && uv run --with pytest --with pydantic --with aiohttp pytest -q r46_repair/tests browser_control/tests
chrome_relay/tests`.

**Hands-free approval (EG, 2026-12-05).** EG asked for an agent to press Allow, because the family is moving to a
system without a keyboard. A Bridge caller sends `cashy-r46` `{"cashy": "allow_chrome", "said": "<the person's words>",
...}` (implement) only after the person has just said yes; the worker runs `adw_r46_chrome_allow.py`, which cancels
old boxes, raises a fresh one and presses Allow on that one only, recording the words and the sender. Nothing runs it
automatically, and the relay still only brings the box forward. The Bridge cannot prove the words were spoken: the
caller is trusted for that.

**Log In that DevTools can't press.** On 2026-12-05 `click_login` left the autofilled form saying "Please enter a
user ID": Chrome released the values only to a real mouse click. Now, when Cashy pressed a filled form and it is
still showing, the worker runs `adw_r46_bank_press_login.py` (Fifth Third only) at most twice, then `logged_in`.
`open_bank` does the same (EG, 2026-12-05: nobody should have to ask for the press): a form Chrome has filled is
submitted as soon as the login page is open, even when the request says the user signs in. Nothing is typed.
A code or phone check stays the person's. Toyota's `bridge_cashy` route offers both (tested offline; not yet deployed to SQMC).
