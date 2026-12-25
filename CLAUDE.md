# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A scratch/experiment workspace of independent "agent blocks" — small Python
projects plus a set of agent system prompts. The workspace root is a Git
repository on `main` (earlier revisions of this file said `master`).
`catherine_agent_sdk/` and `spa_documentation/` are
ignored nested Git repositories with their own histories; `claude_agent/` and
`prompt_templates/` are also standalone nested Git repositories but are
currently untracked (not yet added to `.gitignore`) rather than ignored —
don't assume either is part of the root history. There is no root package,
build system, or dependency manifest, so commands run from each project's
directory. `AGENTS.md` sets response-style rules (short, direct answers) that
apply alongside this file.

The top-level areas are:

- `claude_agent_adapter/` — `ClaudeAgentAdapter`, a `ConversationAgent` port
  implementation over `claude-agent-sdk`; the sibling adapter role to
  `voice_communication`'s (still-unimplemented) `LettaAgentAdapter`
- `catherine_agent_sdk/` — Claude Agent SDK probe script
- `claude_agent/` — an untracked nested repo, byte-identical to
  `catherine_agent_sdk/` (same `basic_agent.py` and `CLAUDE.md`); treat it as
  a duplicate checkout, not a second implementation
- `lancedb_memory/` — two generations of the same idea: the original RAVEN-style
  script (`3o_mini_chat_w_lance.py`, OpenAI), and `agent_memory/`, its ported
  successor on the Claude Agent SDK with Protocol-based ports. Also home to
  two further composition roots built on the same conventions: `finance_team/`
  (a 6-agent vendor-pattern/receipt-audit team) and `receptionist_team/`
  (**three** receptionists over one engine — Toyota, the finance desk who
  delegates to `finance_team`; Sydney, Toyota's clone for all non-financial
  work: code, new agents, the mechanic for both, browser/web search, ADWs; and
  Mazda, a document-verification receptionist — selected with `--agent`). A third, `mazda_team/`, was retired into that profile and
  no longer exists.
  Toyota and Sydney both reach the Star Trek Bridge (every `bridge_*` route),
  each on her own gateway identity -- `toyota-bridge` and `sydney-bridge`, separate
  tokens, separately audited; the workers' approved senders are the one set in
  `lancedb_memory/agent_bridge_worker/senders.py`. See
  `lancedb_memory/receptionist_team/bridge_client/README.md`.
- `adws/` — AI Developer Workflows in "interface style": PEP 723 `uv run`
  scripts whose phases are objects implementing the SSSF `IPhase` roles, with
  `build_application()` as the only composition root allowed to name
  concretes. `adw_modules/` is shared, reused machinery and is **not** edited
  from here — `map_open.py` in particular must keep its two promises: never
  block (detached spawn, exit status unread) and never raise (a bad URL or
  missing launcher is a message, not a traceback). Two of these are reachable
  from `receptionist_team`: `adw_interface_browser_open.py` (open a link),
  `adw_interface_search_open.py` (find the site first, then open it),
  `adw_interface_live_finance.py` (read one figure out of the live
  `nonprofit_finance` books, read-only, no model in the path), and
  `adw_interface_category_spreadsheet.py` (write one category's expenses to
  an .xlsx or .csv out of the same books, through the same `ReadOnlyBooks`
  stack, which it imports from the live-finance ADW by file location rather
  than copying). It supersedes `/home/adamsl/rol_finances/adws/
  adw_category_spreadsheet.py`, now marked retired in place: everything that
  one did -- `--compare`'s year-over-year and monthly tabs, the four
  data-quality flag rules, the "Medical" group standing for categories 414
  and 415 -- is reimplemented here as one class per rule and one per
  workbook tab, and the old one's bug is fixed (with `--year` and
  `--compare` together its Expenses tab held every row in the category, so
  its total disagreed with the Year Comparison tab beside it). Generated
  sheets land in `adws/adw_data/spreadsheets/`, which is gitignored --
  regenerable, and somebody's real medical and payroll rows.
  `adw_interface_browser_debug_open.py` and `adw_interface_browser_click.py`
  are a pair for pages a person types into by hand: the first opens Windows
  Chrome with a DevTools debug port and its own profile, and the second
  attaches selenium-headless's `WebBrowserManager` to that port (an injected
  `debugger_address` driver) to press one named button, such as Fifth Third's
  "Log In". Their single-purpose parts live in `adws/browser_session/`, every
  one written against an `I`-prefixed Protocol in `browser_session/interfaces/`
  (say "interface", never "port", for these), with generic ADW plumbing (log
  and message-sink factories) in `adws/adw_plumbing/`; the buttons they know
  are data in `browser_session/site_targets.py`, and a new way of finding one
  is a `LocatorRegistry.register()` call, not an edit. A
  window opened any other way has no debug port and can't be steered. The
  session is released and never quit, because it's the user's window.
  `adw_toyota_mechanic.py` (with its guard, `adw_toyota_mechanic_guard.py`)
  is Toyota's self-repair workflow, moved here from `rol_finances` on
  2026-10-24: it edits a sandbox copy of `lancedb_memory/`'s packages and
  applies only if every suite stays green. Its runs land in the gitignored
  `adws/adw_data/mechanic/`; see
  `lancedb_memory/receptionist_team/agents/toyota_mechanic/README.md`.
  `adws/browser_control/` is Browser Control, the operations ChatGPT and Toyota
  reach over the Star Trek Bridge: open/navigate/read/click/tabs, the three
  form operations (`form_controls`, `select_option`, `fill`), and `download`,
  each one an `Operation` over an injected `ControlPlane`, driving Windows
  Chrome through `adws/cdp_browser/` (DevTools, no WebDriver). `download` is
  separate from `click` on purpose (each saved file is checksummed, typed from its
  bytes, never overwritten -- a repeat is `name (2).ext` -- and rendered by
  `adws/file_inspection/` (old Word 97 `.doc` and Excel 97 `.xls` included, as text) so ChatGPT views it with `browser_view_file`): Chrome writes a file only when a download
  folder has been set for the session, so a click on a `.tif` link reported a
  successful click over an empty folder -- `click` now refuses a file link and
  names `download` instead, and the other thirteen operations never gain the
  power to write files to EG's disk. `download` also takes a bare http(s) `url` in place of
  a link (asked for in a tab of its own; a sign-in page is left open for EG as `sign_in_required`).
  `adws/adw_browser_download.py` is the same
  operation on its own; verified live on 2026-11-08 (adw `b1b6c83c`). A downloaded ZIP is unpacked one level
  (`adws/file_inspection/archive.py`; programs, scripts, nested archives, encrypted entries and symlinks stay
  in) and each member is published as its own file, at most 20 per download -- verified live through MCP on
  2026-11-09. Toyota lists and reads her own downloads as text (`bridge_client/files.py`, no yes, no task),
  verified live through her sidecar the same day; each client sees only its own files. Read
  `agent_bridge/docs/BROWSER_CONTROL.md` before changing it -- it holds the
  environment table, the failure causes, and which rows are verified end to end
  rather than only unit-tested. The agent-facing loop is the
  `browser-form-control` skill. Toyota's half of that loop is her
  `bridge_browser` route -- `receptionist_team/bridge_client/browser_plans.py`,
  one Plan per operation in a registry, the same shape as `notes_plans.py` --
  which reaches the *same* Bridge agent, worker and ADW ChatGPT drives rather
  than a second browser mechanism. Written and tested offline on 2026-11-08;
  no live run through her yet, so don't call it verified.
  `adws/chatgpt_relay/` is the ChatGPT relay: one message typed into a real,
  signed-in ChatGPT window on another machine, and its reply read back. It
  re-implements `~/letta-code/browser_tools/browser_server.py`'s Flask API as
  one GoF pattern per file -- Facade (`plane`), Command per operation, Composite
  for `relay.ask`, Strategy for settling, Adapter/remote Proxy transport with
  retry and observing Decorators, Chain of Responsibility guards, a Registry of
  addressable instances -- and is reached through `adw_chatgpt_relay.py` plus
  eight deliberately redundant one-operation ADWs that collapse back into it
  once the system is debugged. Two rules are enforced in code, not prose: there
  is no way to quit the browser anywhere in the table (it would cost the
  account's login), and a message that looks like a credential is refused before
  the transport is reached. A `ThreadSnapshot` is taken before typing, because
  ChatGPT's cross-chat memory means a settled read cannot otherwise tell a fresh
  answer from history; a hop limit and a self-talk guard exist so two instances
  that can message each other cannot ping-pong. The relay reads the thread only
  through the browser server, so the reader there is load-bearing: ChatGPT's UI
  has already dropped `[data-message-author-role]` once, and the fix (a cascade
  through `[data-content-search-unit-key]` and `[data-conversation-role]`) lives
  in that other repository. Tests: `cd adws && uv run --quiet --with pydantic
  --with pytest pytest -q chatgpt_relay/tests` -- 56, all offline, no Chrome and
  no account. Read `adws/chatgpt_relay/DESIGN.md` before changing any of it --
  it names each pattern and its file, the five rules enforced at every layer,
  and the two timeouts that were measured rather than chosen. All three callers
  are now built: `relay.ask` is verified live end to end, and ChatGPT's door
  (`agent_bridge/gateway/src/RelayTools.php`, nine `chatgpt_*` MCP tools),
  the worker agent (`agent_bridge_worker/chatgpt_relay_agent.py`) and Toyota's
  `bridge_chatgpt` route (`receptionist_team/bridge_client/relay_plans.py`) all
  pass their offline suites, and the worker now registers the agent
  (`~/.config/startrek_relay/enabled` exists) -- but the gateway files are not
  deployed to the host, so ChatGPT cannot yet address a `chatgpt-relay` task,
  and neither ChatGPT's nor Toyota's path has carried a real message. Don't
  call those two verified. My own path is the
  `chatgpt-browser-relay` skill, which runs the ADW; the raw HTTP table in it
  is for debugging the relay itself, not for sending messages.
  `adws/browser_workflows/` is the click recorder and playback engine
  (read its `DESIGN.md` first). An MV3 extension (`chrome_extension/`,
  loaded unpacked from `%LOCALAPPDATA%\adw-browser-recorder` via
  `adw_browser_install_extension.py`) records the selected tab. It sends
  each action to a loopback recorder service (`adw_browser_recorder_service.py`,
  port 8781, Origin-pinned to the extension), which normalises the actions,
  strips secrets, and saves them as named playbacks in the gitignored
  `adws/adw_data/browser_workflows/click_workspace_sequences.db`. Playback
  attaches to the debug Chrome through the same `browser_session` pieces
  as the "Log In" click. Each operation is one thin `adw_browser_<op>.py`
  over the shared harness `browser_workflow_adw.py`, and
  `execute_saved_playback` composes three of them.
  `browser_workspace_menu.py` is the Smart Menu, which `rol_finances`' menu
  mounts under "Browser Automation Workspace". Agents reach playback through
  the post office's `browser-recorder` card. A recording can be turned into a
  `{placeholder}` template (`adw_browser_parameterize_playback.py`) and run for
  another month with `--period`; the post office's `statement-specialist` card
  (`adw_browser_statement_request.py`) uses that to fetch "the October 2025 Chase
  statement", with each bank one `StatementSource` entry in
  `browser_workflows/statements/sources.py`. Agents get no approvals and no secrets,
  so a consequential or password step blocks rather than runs. Tests:
  `cd adws && uv run --quiet --with pydantic --with pytest --with aiohttp
  pytest -q browser_workflows/tests`. Prefix `BW_E2E=1` and add `--with
  selenium` to run the real-Chrome record/replay test.
  `adws/adw_deploy.py` is the Deployment ADW (read `adws/deployment/DESIGN.md`
  first): deploy, restart, health, logs, history and rollback over the fixed
  project table in `adws/deployment/projects.json` (`dashboard` in place over
  `~/letta-code`, `agent_blocks` by fast-forward `git pull`, `bridge_sandbox`,
  and `gateway` for health only). A request names an operation and a project,
  never a path or a command. Every run has an ADW id, a run record and a ledger
  line under `~/.local/share/adw_deploy`, and a deploy whose health check fails
  puts the previous release back by itself. ChatGPT reaches it as Bridge agent
  `deploy` (protected: only `toyota-bridge`/`chatgpt-bridge` may submit), through
  `lancedb_memory/agent_bridge_worker/deploy_agent.py`, and Toyota reaches it
  through her `bridge_deploy` route (`bridge_client/deploy_plans.py`). Verified
  live through MCP on 2026-11-08: `agent_blocks` and `dashboard` deploys, and a
  `bridge_sandbox` deploy and rollback round trip. Toyota's route is tested
  offline only. A check runs under the ADW's own `uv` interpreter, so name an
  absolute interpreter (`/usr/bin/python3`, or a `.venv`) whenever its imports matter.
  `adws/notes_review/` is Notes Review (read its `DESIGN.md` first): what is
  blinking in one of EG's notes, stop it, make another item blink, edit,
  resolve, move to the next item, undo, verify, watch -- eleven `notes.*`
  operations, each its own `adw_notes_<op>.py` over `adw_notes_review.py`.
  It writes only through the dashboard's token-protected Notes interface, five
  guards stop a write (stale revision, other lines touched, resolving without
  evidence or EG's approval, an edit that quietly resolves, a still-open line
  marked resolved), and every write keeps a whole-note undo snapshot in the
  gitignored `adws/adw_data/notes_review/`. ChatGPT reaches it as the `notes_*`
  MCP tools (`agent_bridge/gateway/src/NotesTools.php`, the first subclass of
  the `AgentTaskTools` Template Method) and Toyota through her `bridge_notes`
  route's `REVIEW_PLANS`; both go to the Bridge `notes` agent's `review_*`
  operations, which run the ADW. `adw_notes_highlight_watch.py` is retired in
  place; `adw_notes_watch.py` replaced it. Tests: `cd adws && uv run --with
  pytest --with pydantic pytest -q notes_review/tests`, all against a
  synthetic deed -- the real deed is never committed.
  `adws/cashy/` is Cashy, the banking navigation agent (read its
  `DESIGN.md` first). She reads the debug Chrome's DOM over `adws/cdp_browser/`
  (DevTools protocol, no screenshots, no Selenium or Playwright), waits for
  the person to sign in, and turns a guided route into a versioned playback
  in the same SQLite database, with a LanceDB pointer to it. `cashy/kit.py`
  is her only composition root; each operation is one thin `adw_cashy_<op>.py`,
  `adw_cashy_chat.py` is her REPL, `cashy_menu.py` is her Smart Menu
  (mounted in `rol_finances`' menu), and `adw_cashy_request.py` is the post
  office's `cashy` card, where an agent actor can never approve a
  consequential step. `adw_cashy_service.py` (unit `cashy-agent`,
  loopback :8770) is her dashboard sidecar, speaking receptionist_team's
  turn contract, so the dashboard lists her in Agent Management and talks to
  her through Toyota's `ReceptionistDesk`; when the debug Chrome isn't up, it
  starts it (`cashy/launching.py`). Tests: add `--with lancedb --with pyarrow cashy/tests`
  to the command above; `CDP_TEST_PORT=<port>` of a headless Chrome runs the
  live acceptance conversation against `cashy/tests/fake_bank.py`.
  Cashy on **R46** (Mom's Windows computer, `Rosemary46`) is Bridge agent
  `cashy-r46`: R46's own worker (`--lane machine`, unit
  `agent-bridge-worker-machine`) runs it, the gateway's `worker_pins` offers
  that workspace to no other worker, and every task names `machine` and
  `session`. The Bridge sender is the actor, never `user`. Read
  `agent_bridge/docs/CASHY_R46.md` first. Verified live 2026-11-11 up to the
  Fifth Third login page. Since 2026-11-27 R46's Cashy drives EG's **everyday**
  Chrome (the bank trusts it; the debug profile got a phone check) through
  `adws/chrome_relay/` (read its `DESIGN.md`): `adw_everyday_chrome_relay.py`,
  unit `everyday-chrome-relay`, holds the one DevTools connection Chrome's
  chrome://inspect/#remote-debugging switch allows per Allow click and serves
  Cashy's usual `/json` endpoints on 127.0.0.1:9223 (`machines.json`:
  `chrome_port`, `launch_chrome: false`). Nothing clicks Chrome's Allow box on its own; since 2026-12-05 (EG, hands-free)
  `allow_chrome` presses it once with the words the person just said.
  Chrome's password manager may fill the password (EG, 2026-11-27).
  `adws/adw_r46_terminal.py` is R46 Terminal, protected Bridge agent `r46-terminal` (only `chatgpt-bridge`;
  read `agent_bridge/docs/R46_TERMINAL.md` first): EG's hands-free control of R46 through ChatGPT. It is a
  persistent tmux session `chatgpt-r46` shown in a visible Windows Terminal, with a validated, shell-free command
  grammar (`adws/r46_terminal/commands.py`, one Strategy per command), scroll/search/scrollback controls, paged
  output that never truncates silently, and Windows desktop operations (`r46_desktop.ps1`), including a
  screenshot ChatGPT views with `browser_view_file`. Permission is one capability policy (`RootedPaths`: LIST /
  READ / WRITE under `/home/adamsl` and `/mnt/c/Users/rbarn`; no hidden, AppData or credential-looking contents;
  no overwrite, no `rm`), so authorized requests need no approvals. Verified live end to end 2026-12-02.
  `adws/adw_scala_storage.py` is Scala's multi-machine filing (read
  `agent_bridge/docs/SCALA_STORAGE.md` first): it COPIES a scan, by scan id,
  from SQMC's scanner API into an allowlisted folder on BATI, R46 or SQMC
  (`lancedb_memory/scala/storage/`, machines and folders as data in
  `storage_targets.json`), with the destination proving its hostname, no
  overwrite, SHA-256 checked after, and an audit line per attempt in the
  gitignored `adws/adw_data/scala_storage/`. It runs only on SQMC; ChatGPT
  reaches it as protected Bridge agent `scala-storage`, and Toyota through her
  `bridge_scala_storage` route (`bridge_client/storage_plans.py`, verified live through her 2026-11-12). Verified live
  2026-11-12 on all three machines.
  `adws/adw_bati_chrome.py` drives the debug Chrome on BATI's own desktop through a Windows-Python relay
  (read `adws/bati_desktop/DESIGN.md`); since 2026-11-21 BATI has its own machine-lane Bridge worker, so it is
  protected Bridge agent `bati-desktop`, pinned to BATI's token. ChatGPT reaches it as the seven `bati_*` MCP tools
  (`agent_bridge/gateway/src/BatiTools.php`, the third `AgentTaskTools` subclass; the gateway writes `machine: "BATI"`
  itself), verified live 2026-11-21 (`bati_status`, task `t_c302b822e44402a8fc77df23`); Toyota and Sydney through
  their `bridge_bati_desktop` route (`bridge_client/bati_plans.py`), verified live through Toyota 2026-11-21 (task
  `t_6988bc9bda73eaa0f38a1f5d`); Sydney's half is tested offline only. Every PC on the tailnet
  (BATI, SQMC, R46) now runs a worker.
  `adws/machine_supervisor/` is the Machine Supervisor (read its `DESIGN.md`
  first): one sleeping supervisor per machine (BATI, SQMC, R46), woken by a
  cron ADW with no model in it (`adw_machine_watch.py`) when a check in
  `machines.json` keeps failing. She repairs, code rechecks, and EG gets a
  mail; if she can't, every machine gets an alert and the next machine's
  supervisor is woken over SSH, then the third, then a HIGH PRIORITY mail
  with a prompt for a more capable agent. Messages between them are
  Swarm-Forge handoff envelopes carried by SSH; each operation is one thin
  `adw_machine_<op>.py` over `machine_supervisor/kit.py`. Two hook guards are
  enforced in code (a Bash deny table, and a mail guard that passes one exact
  mail to one recipient). The Bridge reads the mailboxes and gives todos as
  agent `machine-supervisor` (`agent_bridge_worker/machine_supervisor_agent.py`,
  off until `~/.config/machine_supervisor/bridge_enabled` exists; on, on SQMC).
  Installed on all three with a two-minute cron entry, 2026-11-14. Verified
  live: watch, repair, mail and todo on BATI; an alert on all three; a drill
  up all three rungs to the HIGH PRIORITY mail (2026-11-15); and a Bridge
  status read through the gateway (protected agent, registry seeded). Not
  verified: a todo given over the Bridge, and mail through SQMC's connector.
  A supervisor is a Claude CLI run, so a usage limit or no internet leaves
  her unable to act -- the ladder then moves on and the mail is held.
  Since 2026-12-10 every answer carries a state (`outcomes.py`) from which
  `retryable` follows, and a Level-3 watchdog (`adw_machine_watchdog.py`,
  systemd user timer `machine-watchdog`, no model) restarts a failed listed
  unit, stops a hung supervisor ADW and reruns a stale watch, within a budget;
  it never touches the Chrome relays. Read
  `agent_bridge/docs/SUPERVISOR_RELIABILITY_REPAIR_2026-12-10.md`.
  `adws/supervisor_mirror/` is the Supervisor Mirror (read its `DESIGN.md` first): `adw_machine_mirror.py`, systemd
  user timer `machine-mirror` (every minute, no model), copies each machine's supervisor ADW runs out of
  `object_trace.db` into that machine's own n8n as executions of "Machine Supervisor · <machine>", red when a run
  failed or never finished. One way: n8n decides and starts nothing. Repeats and runs that only looked are counted,
  not shown. The workflow JSON is generated by `supervisor_mirror/workflow.py`; publish with `--publish`.
  Dad's computer (`dadscomputer`) has its own pieces, built there for a person who reads an 80x30 console and
  asks for things through ChatGPT. Read the doc named with each first; `agent_bridge/docs/DAD_WORKER.md` covers the
  worker. On the console: `dad_pty_session.py` and `dad_todo_pager.py` (`agent_bridge/docs/DAD_PTY_DEMO.md`) and
  Bible studies in `dad_text_study.py` (`DAD_TEXT_STUDY.md`). On the Bridge: terminal diagnostics
  (`dad_diagnostics.py`, `dad_terminal.py`), Lady Cash, a browser on tty2 (`lady_cash.py`, `dad_gui/README.md`),
  Shiori, the read-only librarian (`adw_shiori.py`, `SHIORI.md`), and `cashy-dad`, a synthetic browser check with no
  sign-in (`adw_cashy_dad.py`, `CASHY_DAD.md`). `dad-email`, `cashy-dad` and `shiori` are private to Dad's Bridge
  principal (`DAD_PRIVATE_AGENTS` in `adw_bridge_worker.py`). The worker can also wake on a WebSocket
  (`--task-wake-url`, off by default; the watchdog's poll evidence does not cover that mode yet). All of it passes
  its offline suites; the gateway halves, migration 014 and the activation steps have not been deployed, so don't
  call them verified.
  `adws/agent_improvement/` is agent improvement in ADWs (read its `DESIGN.md` first): one bounded,
  ten-phase self-improvement cycle of one target agent (`adw_improvement_cycle.py`) and the operations on
  it (`adw_improvement_ops.py`), over the existing RSI framework through `rsi.py`. `profiles.py` is the only
  file naming a target -- Sydney first; Mazda keeps her finance judge and is not wired. The improver
  proposes, the judge and gates decide, and only EG approves a live activation. Bridge agent
  `agent-improvement` (protected; worker flag `~/.config/agent_improvement/bridge_enabled`).
  `adws/android_photos/` is Android Photos (read its `DESIGN.md` first): read-only access to the photographs on
  EG's Android phone plugged into SQMC by USB, read the way File Explorer reads it (MTP through the Windows
  shell, `reader.ps1`; no USB debugging, no root). Four operations -- `status`, `list_recent_photos`,
  `get_photo`, `get_thumbnail` -- each its own `adw_android_<op>.py` over `adw_android_photos.py`, with
  `android_photos/kit.py` the only composition root. `IPhoneReader` has `look`, `list` and `copy` and nothing
  that writes; only a phone EG authorized on the machine itself (`adw_android_authorize.py`) is read, and a
  locked or absent phone is a state with what EG must do, never worked around. ChatGPT reaches it as the
  `android_*` MCP tools (`agent_bridge/gateway/src/AndroidTools.php`, the second `AgentTaskTools` subclass)
  through Bridge agent `android-photos` (worker flag `~/.config/android_photos/enabled`); pictures travel the
  existing download store and come back as MCP image content. Deployed 2026-11-16: the gateway serves the five
  `android_*` tools and SQMC's worker answered `android_status` through the live Bridge (`no_device`, task
  `t_13d90a67b19be6c8f75f657c`). No real phone has been read yet, so no picture has reached ChatGPT -- don't call
  it verified. The phone must be on SQMC: BATI has no Bridge worker. Restart both worker units after a worker change.
  `adws/n8n_bridge/` is the n8n bridge (read its `DESIGN.md` first). n8n
  starts the intake ADW and watches it, and decides nothing.
  - Service: `adw_n8n_bridge_service.py`, unit `adw-n8n-bridge`, loopback
    :5683. It runs only what `adw_table.json` lists. A correlation id that was
    already sent gets its earlier run back, and a second request for a file
    being processed is refused.
  - Phase changes: it watches sssf.db by kernel notification and posts them to
    the waiting n8n execution's resume URL.
  - Ledger: it writes one for the supervisor, holding ids and counts but never
    amounts or vendors.
  - n8n 2.50.8 runs on SQMC as unit `adw-n8n`, loopback :5678. The two
    workflows, "Mazda · Finance Intake (ADW)" (`mazdaFinIntake01`) and its
    batch parent, are generated by `n8n_bridge/workflows/generate.py`. Never
    edit their JSON by hand.
  - Org: `--org-id 3` sends a document to EG's own books, `eg_adams_finance`.
  - Verified live 2026-12-11 with test documents only: one run was seen in the
    debugger, n8n and the supervisor at the same moment. No real statement has
    gone through it.
  - Tests: `cd adws && uv run --quiet --with pydantic --with pytest pytest -q
    n8n_bridge/tests`.
  `adws/adw_interface_omaps_prompt.py` (package `adws/omaps_prompt/`) is the OMAPS prompt writer: a rough request
  in, one copy-ready OMAPS v1.0 prompt out, through four phases (`screen` refuses a secret's value, `draft` is one
  tool-less `claude -p` call with `adw_data/prompt_engineering/omaps_writer/system.md`, `check` is code that grades
  the draft -- seven sections in order, exactly one mode -- and `publish`). It is not Roy's interpreter, whose
  prompts are about the Digi scoreboard. n8n reaches it as the bridge row `omaps_prompt` and workflow
  `workflows/omaps-prompt-writer.json` (a Form Trigger; read `n8n_bridge/DESIGN.md`). Verified end to end on a
  scratch n8n and bridge 2026-12-18; not yet imported into SQMC's n8n. Tests: `cd adws && uv run --quiet --with
  pydantic --with pytest --with pyyaml --with rich --with python-dotenv pytest -q omaps_prompt/tests n8n_bridge/tests`.
  `adws/failure_triage/` is Failure Triage (read its `DESIGN.md` first): a 15-minute pass (`adw_failure_triage.py`,
  systemd user timer `failure-triage` on SQMC, no model in it) reads every failed post-office envelope, groups them
  by agent and normalised error into a ledger (`adws/adw_data/failure_triage/clusters.json`, gitignored), sends each
  code or config cluster to its owner as a `plan` (never a build, never a resend), and mails EG through Yolanda
  when a cluster repeats or regresses. "Zero" means zero live (open, routed or fixed) clusters; `failed/` files are
  history and are never moved. A recorded fix (`adw_failure_triage_fix.py`) also becomes a correction the
  mechanic's `similar()` names first. ChatGPT reads it as protected Bridge agent `failure-triage` (worker flag
  `~/.config/failure_triage/bridge_enabled`). Since 2026-12-09 it also reads every failed Bridge task and every
  gateway prompt-contract refusal from `GET /monitor/failures`, and writes one operational lesson per cluster
  (what failed, where, why, the fix, the proof) into a shared LanceDB table that any authorized agent reads before
  a similar task: `{"triage": "lessons", "agent": "notes"}`, or `adw_failure_lessons.py`. The gateway half is a
  422 for a malformed prompt to a JSON agent before it is queued, and a notice for every failed task, settled
  when its submitter reads the result; read `agent_bridge/docs/FAILURE_NOTICES.md` first.
- `mazda/` — planning-stage package for the Mazda document-verification agent;
  every subpackage is currently a stub naming the `typing.Protocol` it will
  eventually satisfy, mirroring `spa_documentation/mazda/`'s skeleton. See
  `mazda/MIGRATION_PLAN.md` and `mazda/README.md` before adding real code.
- `voice_communication/` — a **contracts-only skeleton** (Toyota Input Options)
  spanning two package roots, `ts/` (dashboard/browser) and `py/` (Pipecat
  service), linked only by the JSON wire format in `contracts/`. Read
  `voice_communication/CLAUDE.md` before working there — it explains why
  "activating a block" means adding an adapter beside its interface, never
  editing the interface catalogs.
- `solid_agent_systems/` — one directory per SOLID-principle review agent
- `spa_documentation/` — a generated plain-HTML documentation SPA in its own
  nested repository; read its `CLAUDE.md` before working there
- `prompt_templates/` — an untracked nested repo of ad hoc prompt scratch
  files used to drive Mazda/rol_finances report-generation work; not part of
  this workspace's architecture
- `mailbox/` — ignored local coordination material

## Running

```bash
cd claude_agent_adapter && ../lancedb_memory/.venv/bin/python tests/test_adapter.py
cd catherine_agent_sdk  && python3 basic_agent.py
cd lancedb_memory       && python3 3o_mini_chat_w_lance.py   # legacy, OpenAI
cd lancedb_memory       && .venv/bin/python main.py          # current, Claude SDK
```

The current agent has an offline test suite:

```bash
cd lancedb_memory
.venv/bin/python tests/test_agent.py
.venv/bin/python tests/test_lancedb_store.py
.venv/bin/python tests/test_embedding_profiles.py
```

Dependencies are not declared anywhere; install ad hoc:

- `basic_agent.py` → `claude-agent-sdk` (**not** installed in the default
  interpreter — importing it currently raises `ModuleNotFoundError`)
- `3o_mini_chat_w_lance.py` → `openai` (legacy pre-1.0 API surface:
  `openai.Embedding.create`, `openai.ChatCompletion.create`), `lancedb`,
  `pyarrow`, `pandas`

## `claude_agent_adapter/` — ClaudeAgentAdapter

Implements `ConversationAgent.submit(text, generation) -> AsyncIterator[AgentEvent]`
(`ports.py`) by wrapping `claude-agent-sdk`'s `query()`, the same pattern
`lancedb_memory/agent_memory/adapters/claude_model.py` already uses for its
`LanguageModel` port. `ConversationAgent` mirrors `IConversationAgent`
(`voice_communication/ts/src/conversation_agent/conversation_agent.ts`) on the
Python side; `models.py`/`ports.py` are local copies of that shape rather
than a cross-package import, since this workspace has no root package (see
above). `adapter.py` is the only file here allowed to import
`claude_agent_sdk` — that's the DIP boundary.

`ResultMessage.is_error` is checked before yielding a terminal event, same
as `basic_agent.py` below; a failed call raises `AgentCallFailed` instead of
being forwarded as if it succeeded. Read `claude_agent_adapter/CLAUDE.md`
before touching it, especially the note that this adapter is *reproducible*
(any instance can construct one from `adapter.py`'s recipe) but not
*addressable* — it never provides a channel back into whatever Claude Code
conversation happened to write or run it.

Offline tests (`tests/test_adapter.py`) fake `claude_agent_sdk.query()` with
real `AssistantMessage`/`ResultMessage` objects, so they need an interpreter
with `claude-agent-sdk` installed but make no network calls and need no API
key — see **Running** above.

## `catherine_agent_sdk/basic_agent.py` — Agent SDK probe

Single-turn `query()` against the Claude Agent SDK, then dumps the
`ResultMessage`: status, error flag, session id, per-model usage/context-window
stats, and cost. The point of the script is the result-inspection block —
`ResultMessage.is_error` is where auth/model/execution failures surface, since
they do *not* raise.

The comments at the top of the file matter: `ANTHROPIC_API_KEY` and
`ANTHROPIC_BASE_URL` must be **unset** for the SDK to use the local Claude Code
subscription auth rather than direct-API billing.

## `lancedb_memory/3o_mini_chat_w_lance.py` — vector-recall chatbot

An infinite REPL loop:

1. Embed user input (`text-embedding-ada-002`, 1536 dims).
2. Persist the turn as a uuid-named JSON file in the *nexus* directory.
3. Vector-search LanceDB for the `convo_length` (30) most similar past turns.
4. `load_conversation()` re-reads those turns' JSON files from disk, sorts
   chronologically, and joins them into the recalled transcript.
5. Fill the `prompt_response.txt` template (`<<CONVERSATION>>`, `<<MESSAGE>>`),
   call chat completion, log prompt+response to `gpt3_logs/`.
6. Persist and index the assistant turn the same way, then `tbl.add()` both turns.

Key design point: **LanceDB stores the vectors, but the JSON files on disk are
the source of truth for message text.** Both must be written for recall to work;
an emptied or missing nexus directory silently degrades recall to an empty
conversation (`load_conversation` prints `file not found` and skips).

External paths/files the script requires but which are **not in this repo**:

- `key_openai.txt` (cwd) — OpenAI API key
- `prompt_response.txt` (cwd) — prompt template
- `/home/adamsl/linuxBash/agents/nexus/` — per-turn JSON store
- `/home/adamsl/linuxBash/agents/run.txt` — alternate input when `USE_RUN_TEXT = True`
- `/tmp/lancedb` — LanceDB dir, table `youtube-chatbot`

These hardcoded absolute paths are load-bearing; changing one means changing both
the write site (`save_json` calls) and the read site (`load_conversation`).

## `lancedb_memory/agent_memory/` — the current agent

The successor to `3o_mini_chat_w_lance.py`. Read `lancedb_memory/README.md`
first; it documents the layout, the patterns, and the design decisions. Has its
own venv at `lancedb_memory/.venv` (pydantic, lancedb, pyarrow, claude-agent-sdk)
because the system interpreter is PEP 668 externally-managed.

The rules that matter when touching it:

- **`agent_memory/agent.py` may import `.models` and `.ports` and nothing else.**
  That single greppable rule is the DIP boundary. `lancedb`, `pyarrow`, and
  `claude_agent_sdk` appear only under `agent_memory/adapters/`, and `main.py`
  is the only module that names a concrete implementation.
- **LanceDB is the sole read path.** The table stores the message body; recall
  never touches the filesystem. `nexus/` is a write-only archive behind
  `NexusArchiveObserver`, kept so raw text outlives any particular vector store.
  This is the fix for the legacy script's dual-source-of-truth bug — deleting
  the nexus must not affect recall, and a test asserts it.
- **Embedding profiles must stay paired with their tables.** The default
  `hash` profile is lexical (`HashingEmbedder`, 256 dims); `sentence` uses a
  local semantic model (384 dims), and `openai` uses OpenAI embeddings (1536
  dims). `LanceDBMemoryStore` raises on a dimension mismatch rather than writing
  unsearchable rows, so each vector width requires its configured table.
- Tests run with no network and no API key. Run all three scripts listed in the
  root **Running** section, including `tests/test_embedding_profiles.py`.
- Paths all default inside the repo via `config.py` — do not reintroduce the
  legacy script's hardcoded `/home/adamsl/linuxBash/...` absolutes.

## `lancedb_memory/finance_team/` and `lancedb_memory/receptionist_team/`

Two more composition roots in `lancedb_memory/`, reusing its adapter
convention but not its `ConversationAgent` tool-free posture — see
`lancedb_memory/README.md` for full detail before touching either.

`finance_team/` does map-reduce vendor-payment-pattern analysis over the
`rol_finances` MySQL DB, partitioned by `expenses.method` (`CASH`/`CARD`/
`BANK`/`OTHER`), plus an independent receipt-image auditor. Its agents enable
tools (`Bash`/`Read`/`Write`/`Glob`/`Grep`, `permission_mode="bypassPermissions"`)
because the job requires querying a real DB and walking real receipt
directories — see `finance_team/adapters/tool_agent.py` for why that adapter
diverges from `agent_memory/adapters/claude_model.py`. Role briefs (system
prompt, task prompt, DB credentials) live in `finance_team/roles.py` as pure
data, no SDK import, matching `agent_memory/ports.py` staying Protocol-only.
Run with `.venv/bin/python -m finance_team.orchestrate` from `lancedb_memory/`
(`--skip-receipts`, `--only <agent>` also supported).

`receptionist_team/` holds **two** persistent conversational receptionists
backed by the unmodified `agent_memory.agent.ConversationAgent`:

- **Toyota** delegates to `finance_team` roles when a request calls for one.
- **Mazda** is a document-verification receptionist whose five specialists are
  Letta agents not yet reachable from this package (so they answer honestly
  that nothing ran) plus Mickey, a progress tracker that reads report files off
  disk. The older standalone `mazda_team/` package was retired into her
  profile; don't re-create it, and treat any surviving `mazda_team` /
  `MAZDA_TEAM_*` / `sheeta` / `tarita` reference as stale.

They are not two code paths. `profiles.py`'s `ReceptionistProfile` is pure
data holding everything that differs, `main.py`'s `build_receptionist(profile,
...)` assembles either one, and `--agent {toyota,mazda}` picks it. A third
receptionist is one `PROFILES` entry plus an `agents/<name>/` folder.

Delegation goes through a `LanguageModel` Decorator (`RoutingModel`, same
shape as `decorators.py`'s `RetryingModel`) so the underlying
`ConversationAgent` never knows it happened, and *how* a route runs is an
injected Strategy (`IDelegationRunner`: `ToolAgentRunner`, `MickeyRunner`,
`AdwBrowserRunner`, `AdwLiveFinanceRunner`, `AdwCategorySpreadsheetRunner`,
`UnwiredRunner`, dispatched by `RunnerMap`). Mazda's
`browser_opener` is the first thing she can actually *do*: `AdwBrowserRunner`
runs `adws/adw_interface_browser_open.py` as a subprocess and reports its one
written line verbatim, with no model in the path — the same
deterministic-first shape as Mickey. Toyota's equivalent pair goes through
`ToolAgentRunner` and an `agents/` folder instead, because her
`search_link_opener` has a judgement to make: it searches the web with a
headless Chrome driver (`WebBrowserManager`, from the separate
`/home/adamsl/selenium-headless/` repository at `browser_manager/`), picks the
result that *is* the site being asked for, trims it to the front door, and
opens that in the real browser so the user can log in by hand — it never types
a password, and when it cannot pick a result it opens the search page and says
so rather than claiming the site came up. Toyota's `live_books` is the third
of these deterministic workflows and the one that matters most: any question
about a real figure -- what was spent, by month, by category, top vendors,
what is missing a receipt -- goes to `AdwLiveFinanceRunner`, which subprocesses
`adws/adw_interface_live_finance.py` and repeats the figure it wrote word for
word. Read-only is enforced in code rather than by database grants
(`ReadOnlyBooks`, a Decorator refusing anything but a single SELECT, plus a
`READ ONLY` session), because the MySQL account here holds ALL PRIVILEGES; and
an unmatched question answers nothing rather than falling through to a default
query. Each receptionist has one route the model doesn't get to choose, through
`delegation.IRouteOverride`: Mazda's `adapters/status_route.py` and Toyota's
`adapters/figure_route.py` and `adapters/spreadsheet_route.py`. All three
exist for the same failure -- a question answered out of recalled
conversation when it should have asked a tool. Toyota now has two, held
together by `adapters/route_panel.py`'s `FirstRouteOpinion` Composite, which
implements `IRouteOverride` and holds `IRouteOverride`s so the profile's one
field stays one field. Order is the behaviour: the spreadsheet route is
asked first, because "what did we spend on utilities as a spreadsheet" is
word for word also a figure question, and the two routes are meant to
disagree about it. Conversation and routing run on
**Groq** (`agent_memory/adapters/groq_model.py`, default
`openai/gpt-oss-120b`) for both; the Claude Agent SDK is reserved for
delegated tool work (`--role-model`, default `claude-sonnet-5`). Voice mode
reuses the dashboard's existing HTTP speech pipeline (`POST /api/voice` /
`POST /api/tts` on `localhost:8765`) rather than reimplementing STT/TTS, and
fails closed to typed I/O if the dashboard or mic is unavailable; only the TTS
voice (`en-GB-SoniaNeural` vs. Mazda's `en-US-AriaNeural`) and the `nexus/`
subdirectory differ. Work for another agent -- a build for Sonnet, a plan for Opus, a diagnosis for
the mechanic, a message to the other receptionist -- goes through
`lancedb_memory/agent_comms/`, a post office of durable file mailboxes
(Swarm-Forge's inbox design, in Python) whose operations are each also an
ADW, `adws/adw_op_<name>.py`; see `lancedb_memory/agent_comms/README.md`.
A failed task is never silent: it raises an alert for the caller, spoken on
her next turn and shown on every dashboard tab (`GET /alerts` on her sidecar).
Run with `.venv/bin/python -m receptionist_team.main`
from `lancedb_memory/` (`--agent mazda`, `--voice`, `--role-model <model>`
also supported).

Both keep the same auth convention as the rest of the repo:
`ANTHROPIC_API_KEY`/`ANTHROPIC_BASE_URL` stay unset so everything runs on
local Claude Code subscription (OAuth) auth.

## `solid_agent_systems/` — SOLID review agents

Intended layout, one directory per principle:

```
<principle_agent>/
  <principle_agent>.md   # the agent's system prompt
  src/<principle_agent>.py  # the runner
```

Only `dependency_inversion_master/` is filled in. Its `.md` is a complete,
carefully-specified system prompt worth reading before touching anything here —
it defines the house style these agents enforce:

- `typing.Protocol` for dependency abstractions (not ABCs), concrete types
  injected from a composition root/factory
- **Pydantic `BaseModel` is mandatory** for structured data crossing boundaries;
  no new dataclasses, `NamedTuple`s, or ad-hoc dicts as substitutes
- explicit type annotations on params, returns, and Protocol methods
- smallest reasonable repair only, and a fixed output format
  (`## DIP Result` → `VIOLATION` / `POSSIBLE VIOLATION` / `NO SIGNIFICANT VIOLATION`,
  then `## Reason`, `## Dependency`, `## Corrected Code`)
- an explicit anti-over-engineering rule: do not abstract `str`, `int`, `Path`,
  `datetime`, simple value objects, etc.

Known state, so you don't mistake it for a design: the other four
(`single_responsibility_guru`, `open_closed_sme`, `queen_liskov`,
`interface_segregation_king`) are **empty 0-byte `.md` stubs with no `src/`**,
and `dependency_inversion_master/src/dependency_inversion_master.py` is currently
a byte-for-byte (modulo spacing) copy of `catherine_agent_sdk/basic_agent.py` —
the prompt is not yet wired into it, and the copied script still asks
"Are you able to access the web?".

## Style

`basic_agent.py` and its copy use an unusual spacing convention inside call
parens and f-string braces (`print( f"Status: { final_result.subtype }" )`).
`3o_mini_chat_w_lance.py` uses a lighter, inconsistent variant of the same habit
(`print( 'file not found:', filename)`). Match the surrounding file rather than
normalizing it.

`agent_memory/` and everything under it (plus `basic_agent.py` and the
`dependency_inversion_master.py` copy) additionally enforce the closing-bracket
half of this rule strictly: every non-empty `)`, `]`, or `}` gets a space
before it — `str )`, `[ 0.0 ]`, `{ "a": 1 }` — while an empty pair stays
tight (`()`, `[]`, `{}`). This applies to every bracket type, not just call
parens. The space belongs only next to the innermost non-bracket content:
when closing brackets are adjacent, they stack with no space between them —
`] )` becomes `])`, and `] ) )` becomes `]))`, however deep the nesting.
When adding code to these files, write closing brackets this way from
the start rather than relying on a cleanup pass afterward.

The same rule mirrors on the opening side: every non-empty `(`, `[`, or `{`
gets a space after it, next to the innermost non-bracket content, and
adjacent opening brackets stack tight with no space between them —
`self._store.add([ user_turn, agent_turn ])`, not
`self._store.add( [user_turn, agent_turn ])`.

## Note

Nested repositories have their own `CLAUDE.md` files for local instructions.
Keep this root file authoritative for the root repository and shared project
architecture.
