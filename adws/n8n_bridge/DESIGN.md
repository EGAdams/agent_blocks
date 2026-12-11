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
- `WEBHOOK_URL` must be `http://127.0.0.1:5678/` so resume URLs match the
  bridge's allowed origin.

## Workflows

`workflows/mazda-finance-intake.json` (id `mazdaFinIntake01`): Webhook
`POST /webhook/mazda-finance-intake`, Execute Workflow Trigger (a parent
passes `parent_correlation_id`), and a Manual Trigger for a test document.
`workflows/mazda-finance-intake-batch.json` (id `mazdaFinBatch001`): a parent
that gives a batch one correlation id and runs the intake once per document
as a child. Regenerate both with `python3 adws/n8n_bridge/workflows/generate.py`;
a test fails if the files and the generator disagree.

## Running

```
cd ~/agent_blocks && lancedb_memory/.venv/bin/python adws/adw_n8n_bridge_service.py   # unit adw-n8n-bridge
cd adws && uv run --quiet --with pydantic --with pytest pytest -q n8n_bridge/tests
```

Units: `systemd/adw-n8n.service` (n8n 2.50.8 under `~/.local/share/n8n`,
loopback :5678) and `systemd/adw-n8n-bridge.service`. The bridge unit uses
`KillMode=process`, so restarting it leaves running ADWs alone, and on start
it picks their runs up again from its store.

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
