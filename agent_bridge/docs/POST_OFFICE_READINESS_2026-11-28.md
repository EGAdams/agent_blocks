# Post Office and supervisor readiness, 2026-11-28 (from R46)

## Update 16:20Z: round trips work, drill passed
EG chose "SQMC collects" and approved the drill. Commit 88eb808 (117 supervisor tests); SQMC by deploy ADW
`04de0932` (health passed); Dad's computer fast-forwarded with local edits kept; no key added anywhere.
This section replaces the A, B and E rows and remaining items 1, 2 and 6 below. The rest stands.

| Test | Result |
|---|---|
| A SQMC -> Dad -> SQMC | **VERIFIED.** `nov28-sqmc-dad-a-161900`, todo `20261128T161806Z_66f75f79_from_operator`, sent 16:18:06Z (ADW a62903d7); Dad ran it (work ADW d37d3dbf, supervisor-dad on Codex); result `20261128T161828Z_413d5a4c_from_supervisor-dad` filed in SQMC's mailbox 16:20:09Z by the cron-started collect (ADW 76427a78). |
| B Dad -> SQMC -> Dad | **VERIFIED.** `nov28-dad-sqmc-b-161900`, sent on Dad 16:18:05Z (ADW eab9d488); answered by supervisor-sqmc on DESKTOP-2OBSQMC 16:18:06Z in collect ADW 108722fd; answer filed on Dad (`20261128T161806Z_b5452081_from_supervisor-sqmc`). It is a plain-code `echo`, not an agent task. |
| E Drill | **VERIFIED** for the ladder. Incident `20261128T161439Z-sqmc-drill66b1` (ADW fc15bd7c), 16:14:39-16:17:10Z: SQMC, BATI, R46 supervisors each reached, no changes, left unresolved as designed, one HIGH PRIORITY mail sent via SQMC gmail. The "is failing" toast went to every machine twice (rungs 2 and 3). The drill is a made-up incident, so it does not test the cron watch noticing a failure. |

SQMC accepts from Dad's computer only replies to what it sent, and `echo`. A `todo` from there is refused
(tested offline, not live). `DESIGN.md`, "Collecting from a machine with no route out".

---

## Update 16:25Z: Codex tool calls are live (test D for Dad's computer)
Commits 524d7de, d9595c2 (126 tests); Dad's computer updated. Todo `20261128T162330Z_1342c5f6_from_operator`
(SQMC ADW abe1fdeb, run ADW efdd1d79): headless Chrome on SQMC's dashboard Terminal tab showed the first command at
16:23:37Z and the second at 16:23:43Z; the run ended 16:23:58Z. Guard probe under `--json` (a direct harness run,
not a mailbox todo): `git -C /nonexistent_omaps push` was blocked by the hook.
Limits: a blocked command shows only in Codex's own message, not as a command line. Claude supervisors (SQMC, BATI,
R46) still show nothing mid-run. This replaces row D and remaining item 3 below.

## Update 16:33Z: Claude supervisors are live too
Commit 61e81e9 (129 tests). SQMC deploy ADW `5fdd79b4`; BATI now at main, `agent_blocks_bati` restart `44d958eb`,
health `915d148e` (first try `d88e0599` used SQMC's project and failed on a unit BATI does not have); R46 runs this
checkout. Todos watched in headless Chrome on SQMC's Terminal tab (first command's result / run end, Z):
SQMC `20261128T163152Z_1905f27f` 16:32:09 / 16:32:25; BATI `20261128T163152Z_ad3385d2` 16:32:17 / 16:32:31;
R46 `20261128T163155Z_8db022f9` 16:32:05 / 16:32:23. Guard probe under `stream-json` on R46 (direct harness run):
`git -C /nonexistent_omaps push` blocked, and the block shows as a result line. Mail-agent sends are not shown.
BATI is no longer behind; its `adw-generated-sync.service` still fails.

## Update 16:38Z: remaining defects
- Duplicate failed records: fixed (6e65a49, 130 tests; SQMC ADW 38090df5, BATI 07d6d445, Dad fast-forwarded). One
  record per message with `undelivered_times`. Not seen during a real outage yet. Old records were not purged.
- BATI report sync: fixed. `~/.local/bin/sync-adw-generated` used SSH port 22; SQMC's sshd listens on 2222. Backup
  `sync-adw-generated.bak-20261128`. Succeeded by hand 11:36:10 EST and on its timer 11:37:11. Not tracked in a repo.
- Requests: only ChatGPT can update them. Paste-ready text: `CHATGPT_REQUEST_UPDATES_2026-11-28.md`.
- Still not met: a real reboot of Dad's computer; Dad's missing optional Python packages (not installed).

## Before the fix (about 16:10Z)

**Not ready.** SQMC -> Dad's computer works. Nothing can bring the reply back by itself, and Dad's computer cannot
start a message to SQMC. Inspection only: no code, config, key or service changed. One read-only todo was filed.

## What "Post Office" is here
- `lancedb_memory/agent_comms` (Swarm-Forge's mailbox design): local files only (`adws/adw_data/post_office/`),
  no network transport and no peers.
- Between machines, envelopes are carried by the **Machine Supervisor** over SSH
  (`~/.local/share/machine_supervisor/handoffs/`, routes in `adws/machine_supervisor/machines.json`).
- `~/swarm-forge` on SQMC is the upstream checkout (local tmux daemon); no cross-machine part found, no daemon seen.
- DAD has `peers: []` and no other machine names DAD as a peer, on purpose.

## Matrix
| | SQMC | BATI | R46 | Dad's computer |
|---|---|---|---|---|
| Commit | 6b251ae | 98a1088 (19 behind) | b95e5ed | 015e678 |
| Bridge worker | NOT TESTED (running) | NOT TESTED (running) | NOT TESTED (running) | VERIFIED (dad-codex 15:20Z) |
| Post Office, local | NOT TESTED | NOT TESTED | NOT TESTED | VERIFIED |
| Post Office, cross-machine | one way to Dad VERIFIED | NOT TESTED | NOT TESTED | reply/send FAILED |
| Machine supervisor | NOT TESTED as executor; last todo 11-27 18:23Z | NOT TESTED; 11-27 15:33Z | NOT TESTED; 11-27 16:21Z | VERIFIED 16:08-16:09Z |
| ADW supervisor | NOT TESTED (active; does not dispatch) | none checked | none checked | none installed |
| Watchdog (cron) | heartbeat VERIFIED | heartbeat VERIFIED | heartbeat VERIFIED | heartbeat VERIFIED; recovery NOT TESTED |
| Dashboard feed (API) | VERIFIED | VERIFIED | VERIFIED | VERIFIED; todo tool output FAILED |
| Overall | BLOCKED | NOT TESTED | NOT TESTED | BLOCKED |

## Acceptance
| Test | Result |
|---|---|
| A SQMC -> Dad -> SQMC | **FAILED** (return leg). Correlation `nov27-dad-sqmc-roundtrip-1545`, todo `20261128T160812Z_c6fc5dda_from_operator`, SQMC ADW 9b11ee9a; Dad received 16:08:13Z (receive ADW 13be21ae, work ADW cf1246fb, supervisor-dad on Codex), completed 16:09:18Z. Only the "queued" ack returned; the result stayed on Dad and was pulled by `read` (ADW 5481b0da). |
| B Dad -> SQMC | **BLOCKED**. TCP to SQMC:2222 connects; SQMC host key unknown on Dad; no peer route; Dad's key not seen in SQMC's authorized_keys by name. |
| C Ownership | Forward leg only: supervisor-dad claimed, ran and recorded it. Not linked to a Gateway request (operator cannot). |
| D Live debugger | **FAILED** in part. During the run `/api/live-activity?machine=DAD` showed supervisor awake and todo claimed; no tool calls or terminal output (`codex_agent.py` captures output until exit). Browser view not looked at. |
| E Controlled failure | NOT TESTED. The drill mails EG and alerts every machine. |

## Dad's computer (supervisor's report)
- AGENTS.md present, tracked, equal to HEAD. Heartbeat 16:08:01Z, ADW a7b8cb49, 6/6.
- `lancedb_memory/.venv` lacks lancedb, pyarrow, claude_agent_sdk; the running supervisor was not seen to need them.
- AppArmor enabled and active; userns restricted; bubblewrap installed; profile list needs root.
- Failed `dad-codex-writer` 20261128T151124Z_399c2fdd: bubblewrap denied a namespace. Not replayed.

## Failed handoffs (not purged)
- BATI 519 (the 447 figure is old), SQMC 876, R46 1. BATI's are 7 distinct messages, SQMC's 15: retries of the same
  mail/alert/help to a peer, each filing a new failed record. Reasons are SSH timeouts (SQMC and BATI have one
  "not responding"/"timed out" each). Newest 11-27 13:27Z. SSH among SQMC, BATI, R46 answers now.
- todo-vs-`text`: not seen again; supervisor tests 111 passed, worker agent test all passed.
- Unread local mail on SQMC: 161 post-office, 74 scala, 13 failure-triage (older issue).
- BATI `adw-generated-sync.service` failed (rsync protocol error).

## Who owns what
| Work | Owner | Escalation |
|---|---|---|
| Failing checks and todos on a machine | that machine's supervisor | SQMC -> BATI -> R46; BATI -> SQMC -> R46; R46 -> SQMC -> BATI; then HIGH PRIORITY mail. DAD: none, mail is held |
| Queued Bridge tasks | that machine's Bridge worker | agent-bridge-supervisor (SQMC) restarts a stalled worker |
| Open requests | the client that opened it | Gateway reports; SQMC follow-up and escalation mail. Nothing continues a request |

## Requests (only ChatGPT can update its own)
| Request | Recommendation and evidence |
|---|---|
| rq_4f92f1e8c6e08fd3221e28c4 | Keep open. Inspection blocker is done (ADW 46c7a735, todo above). New blocker, owner EG: choose the return route. |
| rq_9687210f337e8999aa7de22d | Keep open. d3 shows **met** wrongly: its evidence t_8afa109d3a1639d54848a4e4 is the read of d1's SQMC todo; no reboot recovery is proven. For d2, submit one `{"supervisor":"read","machine":"DAD","id":"20261128T160812Z_c6fc5dda_from_operator"}` with the request id. |
| rq_007918d59d9e8f64b838b2ee | Completed. Nothing to do. |
| rq_c59a849c59e89020990b67e1 | Blocker is stale (supervisor log landed, letta-code a1dfe4b7). d1 was credited from a task that reported Blocked. Replace blocker with: todo output is not streamed. |
| rq_8cc16be063ac15f4483a7014 | Keep open. Idle, no deliverables; its repair t_a3414e65f079e6f0e0fb11c8 failed BLOCKED and is not linked. |

## Remaining, in order
1. EG: choose the return route. Recommended: SQMC pulls Dad's results and outgoing envelopes over the SSH it already
   has (code only, no new key). The other way, a Dad key on SQMC, must be a forced command limited to
   `adw_machine_receive.py` with `restrict`: Codex on that computer is unrestricted and SQMC has passwordless sudo.
2. Agent, after 1: build with a regression test, deploy by the deploy ADW, rerun A and B.
3. Agent: stream supervisor todo output into the live feed, then rerun D in a browser.
4. Agent: one failed record per held message, not per retry.
5. Agent: bring BATI to main; fix its report sync.
6. EG: approve a controlled failure drill (it sends mail).
