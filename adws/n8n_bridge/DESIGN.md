# n8n bridge — n8n starts ADWs, watches them, and decides nothing

n8n shows a Mazda run as a graph: one node per ADW phase, lit as the ADW
finishes it. The ADW stays the only place work is done. n8n holds no
business logic and makes no database or file calls, and none of its nodes
writes anything (a test asserts this: `tests/test_workflows.py`).

```
 n8n execution                    bridge (:5683, loopback)              ADW
 ─────────────                    ────────────────────────              ───
 Correlation ─POST /runs───────▶  start once per correlation id ──────▶ adw_interface_finance_intake.py
                                  (same id again = same run)             --adw-id <new>  --result-out
 01 normalize (Wait) ◀─POST ───── phase settled in sssf.db  ◀── inotify ─ MonitoredSssfPhase rows
 02 classify  (Wait) ◀─POST ───── …                                      
 …                                                                       
 Run Result   (Wait) ◀─POST ───── result.json read: outcome + counts ◀── IntakeRunResult
 ADW Accepted? → Done | ADW Failed (the n8n execution fails)
                                  runs_ledger.json ───────────────────▶ supervisor (a ledger like the post office's)
```

## Where each thing is seen

| Place | What it shows | Joined by |
|---|---|---|
| ADW Object Debugger / sequence diagrams | the run's phases and events in `adws/adw_data/sssf.db` | `adw_id` |
| n8n executions | the same phases as Wait nodes, the outcome, a failed execution when the ADW failed | `correlation_id`, `n8n_execution_id` |
| supervisor | one task per run in `~/.local/share/adw_n8n_bridge/runs_ledger.json`: running, succeeded or failed, phase, last progress | `correlation_id`, `adw_id` |

`GET /runs/<correlation_id>` on the bridge returns all three ids together.

## n8n execution steps in the Object Debugger

The shared SQMC debugger also shows the n8n execution itself. Search the run
list for `n8n:bati:19`, or expand any card labeled with its machine and n8n
execution number. Its sequence uses the same node names as n8n, including
checks, waits, decisions and the final node. An ADW ID appears in the step's
result when the n8n node received one.

The exporter reads the owning machine's n8n lifecycle journal for live node
starts and finishes. The read-only execution database supplies saved status,
outcomes and history after log rotation. Only allowlisted workflow IDs,
node names, times, statuses and validated ADW IDs enter the shared trace
store. SQMC reads BATI over the existing host-key-checked SSH connection.
The exporter never runs a workflow.

SQMC runs `n8n-object-trace@BATI.service` and `n8n-object-trace@SQMC.service`
from `lancedb_memory/object_trace/systemd/`. Each instance reads
`N8N_TRACE_ARGUMENTS` from `~/.config/n8n-object-trace/<machine>.env` with
the workflows enabled on that source. BATI supplies Cashy and the RSI demo.
SQMC supplies the RSI demo and Mazda intake and batch. The reader recovers
up to 100 recent saved executions per source within the trace store's
14-day retention window.

## Rules, and where they are enforced

1. **Run once.** A correlation id starts at most one ADW run, ever
   (`SqliteRunStore`, keyed by correlation id). A retried n8n node, a
   re-run execution or a repeated webhook gets the existing run back
   (HTTP 200, `duplicate: true`), and its events are sent again from the
   start to the new execution's resume URL. The ADW does not run again.
   A different correlation id for a document that is *still being worked*
   is refused with 409 (same content hash, `RunConflict`). After that run
   ends, the finance journal inside the ADW refuses already-done work
   (`replayed: true`), so a document is not written twice by any path.
2. **No values in n8n or the ledger.** Events carry phase names, statuses,
   times, the outcome and counts. They never carry a merchant, an amount
   or a field from the document (`ResultFileSummary`, tested by
   `test_the_ledger_carries_ids_and_counts_never_the_money`). Errors are worded without
   values: "ended failed with 2 problem(s); see run <adw_id>".
   **One row is the exception, on purpose:** `omaps_prompt` exists to hand
   a written prompt back, so its result event carries `drafted_prompt`,
   `mode`, `task_name` and `open_questions`. The ledger still never does
   (`test_the_prompt_reaches_n8n_but_never_the_ledger`), and the bridge's
   own run record holds the prompt, which is the user's own request rewritten.
3. **Real time, not polling.** The bridge sleeps on a kernel notification
   on `sssf.db`/`sssf.db-wal` (the dashboard's `FileTopics`, inotify) and on
   ADW exit; the 15-second heartbeat exists only to rewrite the ledger so
   the supervisor can tell a live bridge from a dead one.
4. **Failures are visible on both sides.** An ADW that ends `failed` or
   `halted`, exits non-zero, or dies without a result ends the n8n
   execution in `ADW Failed` (Stop and Error) and is a `failed` ledger task.
   If n8n stops listening, the run is still recorded and the ledger task
   carries `delivery_error`.
5. **Only n8n can be told.** A resume URL must be on the configured n8n
   origin and under `/webhook-waiting/`; anything else is refused before a
   run starts (`N8nResumeNotifier.allowed`).
6. **Only table rows run.** A request names an ADW from `adw_table.json` and
   parameters that row declares, with types and choices checked; `scan`
   must name a file inside the bridge's inbox. No path, script or command
   comes from the request.
7. **Loopback only.** The bridge binds 127.0.0.1 and refuses any request
   carrying an `Origin` header (a browser).

## Patterns

- **Facade** — `AdwBridge`: start, get, recent, tick.
- **Composition root** — `kit.build_bridge`; nothing else names a concrete.
- **Interfaces** (`interfaces.py`): `IRunStore`, `IAdwLauncher`,
  `IPhaseReader`, `IResultReader`, `IResumeNotifier`, `IChangeSignal`,
  `IRunLedger`, `IClock`. Tests replace each (`tests/fakes.py`).
- **Table-driven** — a new ADW is a row in `adw_table.json` plus a generated
  workflow (`workflows/generate.py`), not new code.

## n8n details that matter

- `$execution.resumeUrl` carries the execution's resume token, which is
  minted when the execution's data is created, so the URL taken before the
  first Wait is valid for every Wait in that execution.
- A Wait resumed by webhook answers 409 while the execution is still
  running; the bridge retries with backoff (0.5 s doubling to 10 s, 65
  tries) and sends events strictly in order, each to its own
  `webhookSuffix`.
- A Wait whose time limit passes continues with its input instead of
  failing. `ADW Accepted?` therefore tests `body.accepted`, which only the
  result event carries, so a timeout ends in `ADW Failed`.
- The n8n webhook origin must match `ADW_N8N_BASE` on the bridge. SQMC
  uses `http://127.0.0.1:5678/`; BATI uses its n8n default,
  `http://localhost:5678/`.

## Workflows

`workflows/mazda-finance-intake.json` (id `mazdaFinIntake01`): Webhook
`POST /webhook/mazda-finance-intake`, Execute Workflow Trigger (a parent
passes `parent_correlation_id`), and a Manual Trigger for a test document.
`workflows/mazda-finance-intake-batch.json` (id `mazdaFinBatch001`): a parent
that gives a batch one correlation id and runs the intake once per document
as a child. Regenerate the workflows with `python3 adws/n8n_bridge/workflows/generate.py`;
a test fails if the files and the generator disagree.

`workflows/recursive-self-improvement-demo.json` (id `rsiManualDemo001`)
runs only from **Manual Trigger** and is installed on BATI and SQMC.
On BATI, open the [RSI demo](http://localhost:5678/workflow/rsiManualDemo001)
from the same browser session as Cashy and click **Execute workflow**.
The first generation judges a synthetic Sydney worker, tests a prompt patch
against training, regression and held-out tasks, and applies the real promotion
gates. The second generation uses the activated revision and stops at
`no_deficiency`. Open **Improvement Report** to see the cycle IDs, revision IDs,
failed training checks and gate decisions. The demo uses an in-memory prompt
and a separate RSI database under each bridge run's directory.

`workflows/omaps-prompt-writer.json` (id `omapsPromptWriter01`) is the OMAPS
prompt writer: a **Form Trigger** (path `/form/omaps-prompt-writer`; the node's
`webhookId` is that path, because n8n ignores `path` when a `webhookId` is set)
takes a rough request and an optional mode, the bridge starts
`adws/adw_interface_omaps_prompt.py` (phases `screen`, `draft`, `check`,
`publish`), and the last node, **Prompt Ready**, holds one copy-ready OMAPS
prompt to paste to the on-machine agent. Nothing is sent to any agent. The form
answers at once ("Writing your prompt..."); the prompt is read from the
execution, not from the form page. The table's `block` param kind carries the
multi-line request (joined to its flag as `--text=...`, so a leading `-` is safe).
The Form URL is open to whoever holds it: keep it off the Funnel.
Verified 2026-12-18 on a scratch n8n and bridge (spare ports, real model call);
not installed on SQMC.

## Running

```
cd ~/agent_blocks && lancedb_memory/.venv/bin/python adws/adw_n8n_bridge_service.py   # unit adw-n8n-bridge
cd adws && uv run --quiet --with pydantic --with pytest pytest -q n8n_bridge/tests
```

Units: `systemd/adw-n8n.service` (n8n 2.50.8 under `~/.local/share/n8n`,
loopback :5678) and `systemd/adw-n8n-bridge.service`. The bridge unit uses
`KillMode=process`, so restarting it leaves running ADWs alone, and on start
it picks their runs up again from its store.

BATI installs `systemd/adw-n8n.service.d/canvas-mouse.conf` under
`~/.config/systemd/user/`. It applies local mouse defaults to n8n's bundled
editor (2.50.6). Left-drag empty canvas to pan, scroll to zoom around the
pointer, and Shift-drag to box-select. Hard-refresh open editor tabs after
installing the drop-in and restarting n8n. Check the patch against the new
editor bundle when upgrading. A version mismatch is logged and n8n still
starts.

## What has been verified live (DESKTOP-2OBSQMC, 2026-12-11, test documents only)

Each run was started through n8n's webhook
(`POST 127.0.0.1:5678/webhook/mazda-finance-intake`). No real statement was used.

| Correlation id | ADW | n8n | What it shows |
|---|---|---|---|
| `demo-letter-20261211b` | `f20414b0` | 2 success | All ten phases ran; the outcome was `not_financial`; nothing was stored. sssf.db holds the same ten phases. |
| same id, sent again | `f20414b0` | 3 success | The bridge gave the same run back (`attempts` 2, events replayed). No second run directory was made. |
| `demo-corrupt-20261211d` | `20e6d0c4` | 5 error | The ADW ended `failed`. n8n's error names the run. The supervisor raised an alert. |
| `demo-corrupt-20261211e` (sent at the same moment as d) | none | 6 error | The bridge refused it: the same file was already being processed. No run was created. |
| `demo-observe-20261211c` | `9a19c457` | 9 success | **Seen live in all three places at once.** 18:57:10–18:57:14 UTC: the debugger's `/api/adw-debugger/run` showed `running` in `classify`, n8n execution 9 was `waiting`, and the supervisor showed `running`/`ok`. Its next cycle showed `succeeded`. |

How to repeat it: start a run just before a supervisor cycle. The supervisor
polls every 20 s and a test letter takes about 10 s, so a run started at any
other moment can finish between two cycles. Sample these four views every
second: the bridge's `/runs/<cid>`, the debugger API, n8n's
`execution_entity`, and the supervisor state file.

Not verified yet:
- the batch (parent) workflow;
- a financial document stored through this path;
- n8n's UI view, which needs EG's owner account. Execution status was read
  from n8n's database instead.

## Dashboard · Watch It Start

`workflows/dashboard-startup.json` (id `dashboardStartup01`) runs `adws/adw_interface_dashboard_startup.py`, one
phase per step. First the machine under it (answers, WSL runs commands, not out of memory, Tailscale active; over SSH
per `dashboard_startup/hosts.json` when it is another machine), then the startup milestones: unit active, page served, the boot threads' banners, `/api/agents`, Agent Blocks
(:8931), `/api/servers`, the report audit, no traceback, and the page loading from the watcher. The first failure is
the `cause`, the one sentence the red `Dashboard Problem` node shows. It only looks. It starts from
`POST /webhook/dashboard-startup` or **Manual Trigger**; the latter reports on the start already running. A missed
milestone fails the execution, and that phase's Wait node shows `status: fail`. Seconds-after-start are in the run's
`result.json`, and mean something only when the watch began with the start.

BATI has it installed to watch SQMC (2026-12-25). Install on the dashboard's machine (SQMC): pull, `systemctl --user restart adw-n8n-bridge`, import and publish the
workflow, then copy `dashboard_startup/systemd/50-startup-eyes.conf` into
`~/.config/systemd/user/dashboard-server.service.d/` and `daemon-reload`.

Verified 2026-12-25 on BATI with a scratch n8n and bridge: the whole chain ran and ended red, correctly, since BATI
serves no dashboard of its own. The ADW passed all phases against a stand-in server. Not yet run against the real
dashboard; in particular the banner check assumes its output reaches `/tmp/dashboard_8765.log` unbuffered.
