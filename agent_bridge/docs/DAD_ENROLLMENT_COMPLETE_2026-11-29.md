# Dad enrollment — deployed and verified, 2026-11-29

Dad's existing OAuth scope is active on the existing Bridge. The gateway
isolation repair is live. No existing OAuth grant was changed, revoked or
replaced; all six existing owner bindings retain shared owner access.

**Dad's Notes: https://dadscomputer.tailb8fc54.ts.net/** — Tailscale only.
A real Chrome session at 390 px loaded the Notes editor. The physical iPhone
and Dad's actual ChatGPT conversation were unavailable for direct UI testing.
His existing OAuth grant was independently exercised over production HTTPS;
the owner's actual connected ChatGPT tools were tested separately.

## Notes and development

Reused the existing Dad Home Notes application, `FileNoteStore`, Notes ADW and
service. Its independent database is the JSON store in
`~/.local/share/dad_home/notes`, with previous copies and soft trash. Its
configuration and speech storage also remain on Dad's computer. No SQMC notes
were copied and no parallel Notes implementation or Bridge was created.

The existing Notes Command now supports list/read, revision-aware save,
rename through save, trash and restore. Browser saves carry their revision;
a stale revision refuses a write. Pydantic requests validate note data.

Dad's assistant uses **agent/workspace `dad-codex`, operation `implement`** for
reads and writes, through the existing `submit_agent_task`. Discovery now
explains `adw_dad_home_note.py` and its actions/fields. The owner `notes_*`
family remains owner-only. Both paths use their respective application's store.

Codex still ran as **`codex:danger-full-access`** under Dad's existing Linux
account. The live probe wrote Notes storage and a verified marker outside the
repository. No sandbox, directory execution allowlist or task approval was
added. Existing Codex auth and worker-token files remain 0600.

Execution still uses Uncle Bob's Post Office. Intentional sharing remains a
Post Office workflow, with no shared Notes store or automatic replication.
No cross-account note-sharing message was sent: no recipient/content was requested.

| Live Dad evidence | Result/ID |
|---|---|
| Existing grant | `g_b0d8d25dd02a5cb3e65aba89` |
| Supervised request | `rq_62a1a872a9c9065e5bab8e27`, completed |
| Health task | `t_53f0951c23fe7c1a8ce9807c`, succeeded |
| Health ADW | `291b8f8b`, verified, no failing checks |
| Codex/Notes task | `t_471be4a8a014b15d8bb69036`, succeeded, `codex:danger-full-access` |
| Notes lifecycle | create/read/edit/rename/trash/restore; stale write denied; page read endpoint matches |
| Existing notes | preserved; harmless probe left in Dad's trash |
| Supervisor watch | `55fd74da`, **6/6 passing**; existing two-minute cron present |
| Mailbox ADW | `c32347a6`; no new/in-process/failed/undelivered messages at inspection |

Initial acceptance requests used matches naming JSON keys rather than operation
values. They were cancelled with the reason recorded. Replacement requests
used correct matches and completed with real task evidence. No unmatched
request was marked completed.

## Receiving owner service boundaries

The audit closed the original SQMC Notes exposure and two bypasses: BATI's
anonymous dashboard TCP proxy and its native Windows `8283` Letta portproxy.

- The SQMC dashboard's Protection Proxy runs before every HTTP route/method,
  including static files, Notes, logs, terminal/WebSocket and documentation.
  A typed access Strategy permits local/authorized owner callers or an owner
  bearer/browser session. Forwarding headers do not confer identity;
  cross-origin browser calls are refused.
- Public Funnel and cloudflared callers must authenticate. Documentation now
  goes through the dashboard gate. The existing Funnel remains enabled.
- Persistent `owner-service-boundary.service` nftables rules protect private
  ports on SQMC/BATI and forwarded BATI container traffic. The persistent
  Windows rule `ADW-OwnerServices-TailnetBoundary` prevents non-owner tailnet
  TCP callers bypassing Linux through native proxies. Existing owner machines
  remain authorized. These are receiving-machine policies, not a Dad sandbox.
- WSL needed an explicit `loopback0` rule. The first SQMC deployment failed
  health and rolled back before that correction. Existing R46 recovery auth
  still returns 401 to Dad; it was unchanged.

**Final isolation ADW `a23a3d80`: 22 private endpoint probes denied/unavailable,
2 Dad endpoints HTTP 200.** Coverage includes SQMC IPv4/IPv6/LAN/Windows and
HTTPS Notes/logs/terminal/docs; the BATI dashboard proxy; Linux/Windows
Letta/browser/executor aliases; and R46 recovery. Private bodies are not read.
Independent owner probes still returned HTTP 200 from BATI's native Windows
API, Linux API and dashboard proxy. The acceptance tests reject a general
outage when Dad's own service also fails.

Remote owner sign-in is `/dashboard-access/login`. Its key stays on SQMC at
`~/.config/letta-code/dashboard-access.key` (0600); the policy stores its hash.
No key/token was printed or sent to Dad. Owner local Chrome loaded the
dashboard and Notes with HTTP 200. The owner Notes listing fingerprint matched
before/after the service deployment. Prior credential/mount/SSH findings are
in the historical [isolation report](DAD_OAUTH_ISOLATION_2026-11-29.md).

## Gateway and account verification

The staged `IRecordVisibility` Strategy, scoped discovery and cache backstops
are live. Dad's exact task scope remains:

- `dad-computer / dad-computer / inspect`
- `dad-codex / dad-codex / implement`

Final comparison permits only this binding, the explicit six-owner viewer
migration and Dad's Notes discovery description. Other config, client scopes
and worker pins are unchanged; config is **0600**. Live source hashes match
the tested source. Existing OAuth grant rows match the pre-deploy fingerprint.
Disposable acceptance access tokens reused the existing grant and were removed
after testing. No grant or refresh token was issued, revoked or rotated.

- Actual owner ChatGPT connector: **23 agents**; Notes task
  `t_f7e86f15aa5b7433e9dfe45d` succeeded; request
  `rq_03caf5fb8adc9405485411ef` completed.
- Dad HTTPS: own discovery/requests/alerts/health work; owner tool families are
  refused. Production REST status/result/events give 200 for his task and 404
  for a real foreign task. Foreign cancellation is 404 with no task mutation;
  foreign request status is 404. Restricted alerts omit foreign worker metadata.
- Gateway health ADW **`d2b0db2e`**: HTTP 200, `ok=true`.
- Dashboard health ADW **`e6491775`**: healthy, service active.

| Tests | Result |
|---|---|
| Gateway, local and gateway-host candidate | **223 passed, 0 failed**, live hashes identical |
| MCP inventory | 86 tools audited; **75 forbidden direct calls denied** |
| Dad task policy | 2 allowed combinations; **8,110 denied** |
| Dashboard access/routing/Notes | **355 passed** |
| Dad Home/lifecycle/isolation | **28 local**, **29 on Dad** (one existing extra test) |
| Existing Codex/computer-status contracts | **7 passed** |
| Syntax/hygiene | PHP lint, Python compile, JS syntax, scoped diff checks passed |

Sanitized evidence: [dad_enrollment_completion_20261129](evidence/dad_enrollment_completion_20261129).
Applied policies: [owner_boundary](../development/owner_boundary).
Repeat network acceptance on Dad with:

```bash
cd ~/agent_blocks
lancedb_memory/.venv/bin/python adws/adw_dad_isolation_check.py
```

## Backups and remaining checks

Reused the original gateway backup, unchanged:
`~/agent_bridge_backups/dad_scope_20261129T151153Z/`. `gateway-isolation/` holds
original complete code, pre-deploy source, active candidate, scripts and final
verification. Use `final-verify.py` for live state; the older `verify.php` is
pre-deployment only. Gateway source/config rollback was exercised for failed
HTTP preflights (hosting User-Agent filtering and PHP cache settling). No stale
OAuth database was restored. The successful deployment uses the existing
worker User-Agent and waits for PHP's cache to revalidate.

Other backups are `~/backups/dad-enrollment-20261129/` on SQMC/Dad/BATI and
under NewUser's home on BATI Windows, including its firewall export/portproxy
dump. Removing only the newly named service/rule undoes those network changes;
existing rules and proxies were preserved. Passed protections remain enabled.

No server-side enrollment blocker remains in the tested paths. Physical iPhone
Chrome and a tool call from Dad's actual ChatGPT conversation remain direct
user-side checks. Cross-account intentional note sharing was not exercised.
Source changes are uncommitted; no commit or push was requested or performed.
Unrelated WIP, Dad's newer Worker Q implementation and nested repo changes
were preserved.
