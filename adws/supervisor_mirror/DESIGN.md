# Supervisor Mirror

Every Machine Supervisor ADW run on a machine, copied into that machine's own n8n, so a run that went wrong can be
opened and read there. EG, 2026-12-16: "make sure that the supervisor agents are working and that they all have n8n
mirroring their ADW workflows so that we can debug them when something goes wrong."

One way, code only, no model. n8n starts nothing, decides nothing and calls nothing: an execution is a picture of a
run that had already ended. Running one again repeats the picture, never the repair.

## Where to look

| Machine | n8n | Workflow |
|---|---|---|
| BATI | http://127.0.0.1:5678 on BATI | Machine Supervisor · BATI |
| SQMC | http://127.0.0.1:5678 on SQMC | Machine Supervisor · SQMC |
| R46 | http://127.0.0.1:5678 on R46 | Machine Supervisor · R46 |
| Dad's computer | http://100.100.229.107:5678 (tailnet) | Machine Supervisor · DAD |

Open **Executions**. Red is a run that failed ("ADW Failed") or whose process vanished ("ADW Never Finished"); the
message names the machine, the ADW, its adw_id and its own reason. The path through the canvas is the story: the
lane, and for a repair each rung of the ladder that was climbed. The lane's node holds the whole record, with `look`,
the places to read more on that machine.

## How a run gets there

    supervisor ADW --> object_trace.db --> machine-mirror.timer (1 min) --> POST 127.0.0.1 --> n8n execution
      (adw.start/finish)   read-only        adw_machine_mirror.py              webhook

The trace is the source because every supervisor ADW already writes it. The mirror never touches the supervisor, so a
broken n8n cannot hurt a repair.

- **Own execution:** every failure; every run with no ending whose process is gone; every success that did something;
  the success that ends a failure (`recovered_after`).
- **Counted, not shown:** the same failure again within the hour (the next one carries `repeats` and their adw ids),
  and runs that only looked. SQMC makes about 5,500 runs a day, nearly all of them "nothing to do". These come
  together as one **Routine Runs** execution every 30 minutes, which is also the proof that the mirror is alive.
- **Nothing is lost:** the place in the trace moves only after n8n answered 200 and is saved after every post. An
  n8n that is down costs a delay. At most 40 executions start in one pass.
- The first pass on a machine goes back one hour and does not replay history.

n8n gets no money amounts, no account numbers, and no words from `talk`, `handoff`, `todo`, `mailbox` or `receive`
unless the run failed. The webhook answers only the machine itself (`allow` in `instances.json`).

## Files

| File | Role |
|---|---|
| `mirror.py` | one pass, against the interfaces only |
| `lanes.py` | which ADW belongs to which lane, and what is routine; a new ADW is one entry |
| `present.py` | a traced run made bounded and safe to show |
| `workflow.py` | generates `workflows/<machine>.json`; never edit the JSON by hand |
| `publisher.py` | nothing executing, backup, import, publish, restart, look |
| `instances.json` | each machine's n8n |
| `kit.py` | the only composition root |
| `systemd/r46-adw-n8n.service` | R46's n8n unit (BATI and SQMC already had one) |

## Commands

    adw_machine_mirror.py              one pass
    adw_machine_mirror.py --status     and the failures still open
    adw_machine_mirror.py --check      what the watch asks: exit 1 when it has stopped
    adw_machine_mirror.py --publish    after a change to workflow.py (run that first); restarts this n8n
    adw_machine_mirror.py --install    the timer

State is `mirror_state.json` and the log is `mirror.log`, both in `~/.local/share/machine_supervisor/`. The
`n8n-mirror` check in `machines.json` wakes the supervisor when the mirror has been stopped for about 40 minutes.

Tests: `cd adws && uv run --quiet --with pydantic --with pytest pytest -q supervisor_mirror/tests machine_supervisor/tests`

## Limits

- The mirror's own runs are not mirrored; they are in `mirror.log`.
- A run is shown after it ends, so a long repair appears when it is over. A run in progress is in the Object Debugger.
- An ADW stopped before it records itself (an import error, a bad argument) leaves no trace. For those, `cron.log`
  and `background.log` are still the place, and the `adw-log` check watches the second.
