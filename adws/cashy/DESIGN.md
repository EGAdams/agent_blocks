# Cashy -- design

Cashy is a banking navigation agent. She reads a bank page's DOM, never a
picture of it, and the person signs in themselves (she presses Log In only
on a form Chrome has already filled). Whatever she learns
becomes a versioned browser playback that she, the Smart Menu, Toyota and
Sydney all run the same way.

## Where things are true

| store | holds | never holds |
|---|---|---|
| SQLite `adw_data/browser_workflows/click_workspace_sequences.db` | the executable steps (the `browser_workflows` playbacks), their runs, Cashy's workflow **versions** (`cashy_workflows`), sessions, downloads, account→bank hints | field values, cookies, query strings, full account numbers |
| LanceDB `adw_data/cashy/lancedb` | one sentence per learned procedure plus a pointer (`bank, goal, playback, version`) | a step, a page, an amount |
| `adw_data/cashy/events.jsonl` | what happened, turn by turn (state changes, activities) | page text |
| nothing | passwords, MFA codes, security answers, cookies, balances | -- |

LanceDB remembers *that* something was learned, and SQLite holds *how* to
run it. A memory whose version is gone just resolves to nothing; it is
never replayed from the memory itself.

## The pieces

```mermaid
classDiagram
    class CashyAgent { <<Mediator>> turn(text, actor, session) perform(intents) }
    class IIntentInterpreter { <<interface>> }
    class ISessionStateMachine { <<interface>> }
    class ISessionState { <<interface / GoF State>> handle(intent, turn) }
    class IActionRegistry { <<interface>> }
    class ICashyAction { <<interface / GoF Command>> run(intent, turn) }
    class Turn { session services lines browser() read_page() ask() move() }
    class IBrowserConnection { <<interface>> attach(target, hosts) }
    class ICashyBrowser { <<interface>> }
    class IDomReader { <<interface>> }
    class IOptionRanker { <<interface>> }
    class IRiskPolicy { <<interface / Decorator chain>> }
    class IExplorer { <<interface>> Mode A }
    class IPlaybackRunner { <<interface>> Mode B }
    class IWorkflowResolver { <<interface / Chain>> }
    class IWorkflowLearner { <<interface>> }
    class IWorkflowRegistry { <<interface / Repository>> }
    class IProcedureMemory { <<interface / Repository>> }
    class ICashyObserver { <<interface / Observer>> }

    CashyAgent --> IIntentInterpreter
    CashyAgent --> Turn
    Turn --> ISessionStateMachine
    ISessionStateMachine --> ISessionState
    ISessionState --> IActionRegistry
    IActionRegistry --> ICashyAction
    ICashyAction --> Turn
    Turn --> IBrowserConnection
    IBrowserConnection --> ICashyBrowser
    Turn --> IDomReader
    ICashyAction --> IOptionRanker
    ICashyAction --> IRiskPolicy
    ICashyAction --> IWorkflowResolver
    ICashyAction --> IExplorer
    ICashyAction --> IPlaybackRunner
    ICashyAction --> IWorkflowLearner
    IWorkflowLearner --> IWorkflowRegistry
    IWorkflowLearner --> IProcedureMemory
    Turn --> ICashyObserver
```

Every interface lives in `interfaces/` and every concrete class is named
only in `kit.py` (`CashyKit`, the composition root). The modules are:

| package | single purpose |
|---|---|
| `conversation/` | a sentence becomes `Intent`s. Each phrase family is one `IIntentRule` (Strategy) and the first rule that matches wins. No model is involved. |
| `session/` | the five resting `ISessionState`s and `TableStateMachine`, which raises on an illegal move |
| `actions/` | one `ICashyAction` (Command) per intent kind, held in `MapActionRegistry` |
| `page/` | `DomPageReader` (numbered options from the DOM), `TokenOptionRanker`, `HeadingArrivalCheck`, and the risk policy chain |
| `navigation/` | `GuardedOptionClicker` (risk, then approval, then a trusted CDP click), `GuidedExplorer` (Mode A), `OperationPlaybackRunner` (Mode B, through `execute_saved_playback`), `CalendarStatementLocator` |
| `learning/` | `TrailWorkflowLearner` (trail → playback → template → version → memory), the `FirstResolver` chain (learned version, then the hand-made statement catalog), and the LanceDB memory |
| `documents/` | the download watcher, verifier (size, PDF magic number, sha256) and ledger |
| `finance/` | the person's transfer records, read from `transfer_pay_activity.txt`, used as hints only |
| `storage/` | SQLite repositories and `MaskingSanitizer` (applied before any session is saved) |
| `observing/` | JSONL and console observers, and `CaseFileReporter`, which writes the Mechanic's case files |
| `banks/` | `BankProfile`s as data. Adding a bank means adding one entry. |
| `connection.py` | `PinnedTabConnection`: stays on the tab Cashy opened, and only on that bank's hosts |
| `operations.py` | the same work as `browser_workflows` `Operation`s, one thin `adws/adw_cashy_*.py` each |
| `launching.py` | `LaunchingConnection`, a Decorator that starts the debug Chrome (through `adw_interface_browser_debug_open.py`, its own profile) only when nothing answers on its port |
| `presenting/menu.py` | the "Cashy — Banking Automation Workspace" Smart Menu |
| `presenting/desk.py`, `presenting/sidecar.py`, `presenting/handoff.py` | her dashboard desk: the receptionist sidecar contract on loopback :8770 |

## States: resting vs. doing

The mission lists thirteen states. Cashy separates the states a session
**rests** in between messages from the **activities** a turn passes through
on the way. The first are GoF State objects that persist with the session.
The second are events reported to observers, so they are watchable, and
nothing rests in them.

| mission state | here |
|---|---|
| IDLE, AWAITING_USER_LOGIN, AWAITING_USER_INPUT, PAUSED | resting states of the same names |
| (signed in, nothing pending) | `ready` |
| CONNECTING, NAVIGATING, INSPECTING_DOM, EXECUTING_ADW, EXPLORING, DOWNLOADING, LEARNING, COMPLETED, FAILED | `Activity` events |

The *task* (goal, period, account, mode, status) is separate from the
session state: `CashySession.task`.

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> awaiting_user_login: open a bank
    awaiting_user_login --> ready: "I'm logged in" and the page agrees
    awaiting_user_login --> awaiting_user_login: still a sign-in form
    ready --> awaiting_user_input: a question (month? which one? approve?)
    awaiting_user_input --> ready: answered
    ready --> awaiting_user_login: signed out
    idle --> paused
    awaiting_user_login --> paused
    ready --> paused: stop here
    awaiting_user_input --> paused
    paused --> ready: resume (back where it was)
    paused --> awaiting_user_login: resume (back where it was)
    ready --> idle: done with this bank
```

`AwaitingLoginState` refuses clicks and navigation until the page shows the
bank's signed-in words. A question remembers the request it completes
(`Question.resume`), so an answer picks up where the request stopped.

## A statement download

```mermaid
sequenceDiagram
    actor P as person
    participant A as CashyAgent
    participant R as IWorkflowResolver
    participant B as IPlaybackRunner (Mode B)
    participant E as IExplorer (Mode A)
    participant D as watcher/verifier/ledger
    participant L as IWorkflowLearner
    P->>A: "download my September 2025 statement"
    A->>D: already downloaded? (bank, account, period)
    A->>R: a verified route to statement_download?
    alt known
        R-->>A: playback vN
        A->>B: run vN for 2025-09 (execute_saved_playback --period)
        B-->>A: ok / failed
        Note over A: on failure: a case file for the Mechanic, then Mode A
    else unknown
        A->>E: explore to "statements" (rank links, risk check, click, re-read)
        A->>A: CalendarStatementLocator finds the September 2025 link
        A->>A: trusted CDP click (downloads go to the folder, no dialog)
    end
    A->>D: wait, verify (PDF, size, sha256), record (masked account)
    A-->>P: saved to …; not imported into the books
    P->>A: "remember how you did that"
    A->>L: trail → playback → {month_name} template → candidate vN+1 → LanceDB pointer
    Note over L: a later successful run marks vN+1 verified; vN is kept
```

Bank of America uses the account details link from the overview. Cashy opens
Statements & Documents, selects the year, and checks the account and date on
the statement card. Cashy opens the card to reveal its download controls, then
verifies the PDF in its own staging folder.

## Safety, and where each rule is enforced

- **No pictures.** `CdpWorkflowBrowser.screenshot()` always returns False,
  and no module imports Playwright or Selenium. A page with nothing
  actionable in its HTML gets `CANNOT_READ`, which asks the person for help.
  One exception, kept only as evidence and never read back (EG, 2026-12-01):
  right after a confirmed sign-in, `Turn.remember_sign_in()` has
  `ISignInScreenshots` (`documents/sign_in_screenshots.py`) save one
  whole-page JPEG through `capture_image`, so there is a record of what the
  account showed if the bank's site is ever gone. It goes to
  `adw_data/cashy/sign_in_screenshots/`. Its path is kept on the session
  (`sign_in_screenshot`) and handed back with a recent-transactions read.
  A picture that can't be taken never fails a sign-in. Before taking it,
  `INoticeDismisser` (`page/notices.py`) closes a bank's notice box, like
  Fifth Third's "Attention: Well, that didn't go as planned", which covered
  the first picture. It closes a box only when the box has no field and
  every button in it is OK, Close, Dismiss, Got it or an x; a box offering
  "Stay signed in" or asking for a code is left alone. The box's heading
  goes in the event line, and a box that stays open isn't reported closed.
- **The person signs in.** No action types into a field. `AwaitingLoginState`
  waits, and the reader detects a sign-in form by its password `input` type
  without ever reading a value. There is one exception (EG, 2026-12-01).
  When Chrome's password manager has already filled the form, `click_login`
  presses its one Log In button with a real mouse press, then hands over to
  `logged_in`, which checks the page and takes the picture.
  `sign_in_autofilled()` answers only yes or no: one drawn password field
  matching `:-webkit-autofill`. A value the person typed doesn't count, and
  no value is read. If the bank doesn't show the accounts within 30 seconds
  (a code or a phone check), the sign-in goes back to the person.
- **Consequential steps.** `GuardedOptionClicker` asks the `IRiskPolicy`
  chain (`NamedDestinationRiskPolicy` → `ReadOnlyAwareRiskPolicy` →
  `KeywordConsequenceClassifier`). If the step is consequential, Cashy asks,
  and only `actor == "user"` can say yes. An agent gets "Only the person at
  the keyboard can approve that." "Pay & transfer" as a navigation link is
  allowed, but "Send money" and "Make a payment" never are.
- **Transfer activity is read-only.** A matching payee from the person's own
  records is a hint, confirmed by asking. The reply says nothing was
  changed and that Cashy won't start a transfer.
- **Downloading isn't importing.** No Cashy module writes to the finance
  database.
- **Sanitized storage.** `MaskingSanitizer` strips query strings, masks money amounts and
  digit runs in paths and text to `•1234`, and drops field values. Hosts and
  ports are left alone so a learned start URL still works.
- **Loopback only.** `cdp_browser`'s `LoopbackOnly` refuses a non-local
  DevTools endpoint.
- **Page text is data.** Page text is only matched against words. It is
  never sent to a model as instructions, and no model is in the navigation
  path at all.
- **Versions are never overwritten.** A repair registers vN+1 as a
  candidate, and vN stays until vN+1 verifies.
- **The bank's own domain.** `OpenBankAction` says "the login page is
  ready" only once the tab's host is one of the profile's `hosts` or a
  subdomain of one (`bank_actions.on_hosts`), waiting up to 20 s for a
  redirect. A look-alike such as `evil53.com` fails the call.

## Over the Bridge, on one named machine (R46)

ChatGPT and Toyota reach Cashy on R46 as Bridge agent `cashy-r46`
(`lancedb_memory/agent_bridge_worker/cashy_agent.py`), on the R46 worker's
`machine` lane. Each task runs one `adw_cashy_<op>.py`, with `--actor` set to
the Bridge sender, never `user`, so a Bridge caller can open and read a page
but can never approve a consequential step. The gateway offers the
workspace only to R46's worker (`worker_pins`), and the worker refuses a task
that names another machine. Calls, polling and the after-login procedure are
in `agent_bridge/docs/CASHY_R46.md`.

## The dashboard

Cashy talks to the dashboard the way Toyota and Sydney do. `adw_cashy_service.py`
(unit `cashy-agent`, `deploy/cashy-agent.service`) serves receptionist_team's
sidecar contract on **127.0.0.1:8770 only**: `GET /health`, `GET /alerts`,
`POST /turn` (NDJSON `TurnRecord`s, imported from
`receptionist_team.service_models` so there is one definition),
`POST /compact`, `POST /alerts/ack`. The dashboard's `cashy_service.py` puts her
on the same `SidecarBridge`, lists her in Agent Management as `agent-cashy`, and
her Input Options page is the same `ReceptionistDesk` Toyota's box is, on
`/api/cashy-turn`. The dashboard person is `actor="user"`, so they can approve;
the post office's `cashy` card cannot. Her session is `default`, the one
`adw_cashy_chat.py` uses, so the terminal and the dashboard continue the same
conversation. "Put Toyota on" returns a hand-off record (the list is
`receptionist_team`'s `HANDOFF_AGENTS`, which now includes `cashy` so Toyota and
Sydney can open her window too). She must run on the machine whose Chrome she
drives.

## Running

```bash
cd /home/adamsl/agent_blocks
uv run adws/adw_interface_browser_debug_open.py "cashy" --url https://www.google.com/   # Windows debug Chrome, port 9222 (http/https only)
uv run --quiet adws/adw_cashy_chat.py                                        # talk to her
uv run --quiet adws/cashy_menu.py                                            # the Smart Menu
uv run --quiet adws/adw_cashy_request.py "status" --actor toyota --verdict   # what the post office runs
```

Tests (the live ones need a headless Chrome with a DevTools port):

```bash
cd adws && CDP_TEST_PORT=9333 uv run --quiet --with pydantic --with pytest --with aiohttp \
    --with lancedb --with pyarrow pytest -q cashy/tests cdp_browser/tests browser_workflows/tests
```

`tests/fake_bank.py` is a local bank site with a sign-in page, statements,
"Pay & transfer", transfer activity and payment buttons. The acceptance
conversation in `test_cashy_live.py` runs against it.

Bank of America's Statements accordion only finishes opening in a foreground tab (its animation runs on frames):
`navigation/bofa_statements.py` brings the tab forward before touching it and treats the panel body being
displayed, not `aria-expanded`, as "open" (execution 35, 2026-12-14).
