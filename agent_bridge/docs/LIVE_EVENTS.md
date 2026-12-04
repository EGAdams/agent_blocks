# Live task events

The gateway tells SQMC about every task the moment its state changes. SQMC wakes the workers that may run it, and
the Object Debugger shows the change. Nobody waits for the next 60-second check.

```mermaid
flowchart LR
  C[ChatGPT or an agent] -- submits a task --> GW[Gateway]
  GW == one open HTTPS stream ==> L[Bridge Live on SQMC]
  L -- wake file --> S[SQMC's workers]
  L -- SSH, wake file --> O[BATI, R46, Dad's computer]
  L -- trace store --> D[Object Debugger, over its WebSocket]
  S & O -- claim the task --> GW
```

| Part | Where |
| --- | --- |
| Stream | `gateway/src/TaskStream.php`, `GET /monitor/stream?after=<seq>`, monitor token only |
| Relay | `adws/adw_bridge_live.py`, unit `agent-bridge-live.service`, code in `lancedb_memory/agent_bridge_worker/live/` |
| Wake file | `~/.cache/agent_bridge/wake/task` on each machine; `listen_for_wakes` in `adws/adw_bridge_worker.py` |

## Rules

- **The ledger is the truth.** An event says that a task changed, never what to do. The gateway still hands each task
  out once, so a lost or repeated wake does no harm.
- **Nothing is missed.** Every event has a ledger number. Bridge Live keeps the last one it handled and asks for what
  came after it.
- **The stream speaks every 20 seconds.** After 60 seconds of silence, Bridge Live reconnects, waiting longer after
  each failure, up to two minutes.
- **The 60-second check stays.** It is also how each worker reports that it is alive.
- **Two streams at most.** The gateway is on a shared host with few processes, so workers do not each hold one open.
  A third one ends the oldest, because the web server never says when a client has hung up.
- **It is a one-way HTTPS stream, not a WebSocket.** Shared PHP hosting cannot hold WebSockets.
- **SQMC starts every connection.** Dad's computer has no key to SQMC, and this does not change that.
- The events carry no prompt, reason or result.
