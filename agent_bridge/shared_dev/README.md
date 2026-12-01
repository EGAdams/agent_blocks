# Shared development resources (read only)

One channel for the GoF Constitution and our live-update code. **SQMC is the source of truth.** Git carries a
checked copy to every machine that clones `agent_blocks` (Dad's computer already does). Nothing here reaches
Dad's notes, mail or contacts, and no machine is given a new door into another.

## Find and read (any machine, from the repo root)

    python3 agent_bridge/shared_dev/shared_dev.py list          # ids, titles, where each lives
    python3 agent_bridge/shared_dev/shared_dev.py show <id>     # the files of one resource
    python3 agent_bridge/shared_dev/shared_dev.py verify        # every file still matches its published hash

| id | what | where |
|---|---|---|
| `gof-constitution` | **Read before any architectural change** | `snapshot/gof-constitution/` |
| `realtime-object-debugger-ui` | ADW debugger + run-sequence views | `snapshot/...` |
| `realtime-page-updaters` | live-activity view, widget registry, polling, terminal feed | `snapshot/...` |
| `realtime-monitor-kit` | ViewUpdater, fetch runners (backoff/dedup/last-good), poll scheduler, component kit | `snapshot/...` |
| `object-trace`, `live-activity` | the Python backends (already in this repo) | `lancedb_memory/object_trace`, `adws/live_activity` |
| `architecture-docs` | Bridge architecture, object debugger, discovery, watch | `agent_bridge/docs/` |

`resources.json` is the allowlist (data). `snapshot_manifest.json` holds each file's SHA-256 and whether BATI holds
identical bytes (`identical`, `differs`, `absent`, `unreachable`).

## Update (SQMC only; refuses elsewhere)

    python3 agent_bridge/shared_dev/shared_dev.py publish       # then commit and push to main

Publishing refuses a path outside the allowlisted roots, a link, a non-text file, a file over 600 KB, and any text
the Bridge's own credential detector (`SecretScanner`) flags. Then `git pull` on the other machines, then `verify`.

## Rules for agents

1. Read `gof-constitution` before changing architecture. `AGENTS.md` says so.
2. Reuse before you build: for a page that updates live, start from `realtime-monitor-kit` and
   `realtime-page-updaters`, and for object tracing from `object-trace`. Do not copy a snapshot into your own tree;
   read it, and port the pattern.
3. A snapshot is a copy. If it disagrees with SQMC, SQMC wins; ask for a `publish`.

## Tests

    python3 -m unittest discover -s agent_bridge/shared_dev/tests -t agent_bridge/shared_dev -q
