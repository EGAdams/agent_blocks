# Shiori · Dad’s Studies librarian

**High priority. Local retrieval verified. Provider and production Bridge activation pending.**

Shiori owns Dad’s topical Bible studies. Verify each complete verse against
the requested edition before presenting it. Save the reference, full text,
translation, explanation, topic, match type and edition source before
reading results to Dad. Use the saved text for requests to reopen a study.

Follow the established [Dad study workflow](DAD_TEXT_STUDY.md). Bare
“More” advances the current page. “Find more verses” uses the active topic,
translation and reference list to guide deeper research. Check the surrounding
passage, append verified new references and retain the current page unless
Dad asks to open the new results. Use the shared pager and its snapshot for
safe margins and readback. Dad should be able to do this entirely by voice.

Dad’s existing library is `/home/adamsl/Studies`. The Jealousy and Envy text
archive lives at `jealousy_and_envy/study.txt` under that root. Shiori keeps
the existing structured memory key for the “jealousy” and “jealousy and envy”
aliases. The text archive
predates Shiori and lacks per-verse source metadata. Continue serving it
through the existing workflow until the source metadata has been verified.
The completed deeper-study Bridge task is `t_f629667951a847d329034654`.

## Local memory

From the repository root, run the following with the repository venv.
The input and output use the existing pager’s Study JSON schema.

```bash
lancedb_memory/.venv/bin/python adws/shiori_studies.py save < verified-study.json
lancedb_memory/.venv/bin/python adws/shiori_studies.py get --topic Jealousy --translation KJV
```

The owner-only LanceDB directory is
`~/.local/share/shiori/studies/lance`, table `shiori_study_verses`.
Lookup is by normalized topic and translation. Saves serialize through a
local lock, preserve insertion order and skip repeated references. The save command also appends to the matching Studies archive. Each
destination deduplicates on retry. Only feed verified studies to save.
Archive readback uses the existing pager without writing to the console.

## Activation checkpoint, 2026-12-12 UTC

Continue request `rq_3c156b65532f4fa4a41828aa`. Both previous tasks stopped
on activation. The original files were present untracked on dadscomputer.
The local Post Office accepted Dad's sender, rejected the general sender,
found the Jealousy archive and reopened its text from a spoken-style prompt.
Pi 1.10.0 ran under bubblewrap with an empty test login. Live audio,
provider calls, display changes and production delivery remain unverified.

1. Dad's provider administrator must authorize a distinct Shiori identity
   with access to `openai-codex/gpt-6-sol`. Arrange owner-managed issuance
   and renewal of a private, regular 0600 file at
   `~/.local/share/shiori/login/auth.json`, containing only the openai-codex
   OAuth entry with type, access, expiry in milliseconds (`expires`) and
   optional accountId. No refresh key, shared login, token transfer or
   secrets in chat. The file is bound read-only. If the provider cannot
   supply this form, leave Pi disabled pending an approved auth integration.
   The user-local runtime is `~/.local/share/shiori/runtime/bin/pi`.
2. Dad's worker operator should review the shared working tree and reload
   `agent-bridge-worker-machine.service` via a user service restart when
   idle. The worker mapping adds only Shiori inspect to Dad's private lane.
3. Gateway owner tinman72 backs up the private bridge.php and SQLite DB.
   Verify dad-email's private client and unique Dad worker pin. Deploy
   `gateway/config/shiori.php` privately alongside bridge.php and apply the
   returned function to the base config before returning it, e.g.
   `return (require __DIR__ . '/shiori.php')($config);`. Lint and run the
   gateway's bin/migrate.php to seed the card. The helper rejects duplicate
   routes. Never add a public fallback or write grant.
4. Confirm discovery and submit as Dad with agent and workspace `shiori`,
   operation `inspect`, mode `read_only`. Verify denial for another client,
   workspace, write and worker. Ask Dad to say “Shiori, find wrath envy
   jealousy” and “Shiori, open my study on jealousy”. Check actual spoken
   readback against the archive. For More, send the next page using
   `{"action":"open","query":"jealousy","page":2}` when available.
   `remembered: <description>` sends only the description to tool-free Pi
   for search keywords. Verify this separately with Shiori authentication.
   Review sources with Dad or EG before enabling sermons or research.
   Live deeper research and cross-agent access still need separate verification.

## Approved library scope and status

EG approved the full Shiori design. Dad Home’s Plan for Today tracks the
high-priority item in In progress. Its checklist lives in Project Bulletin
Board_EG on Currently Working On. Record every task, start urgent and high
priority work immediately, and explicitly mark low-priority work Deferred.
Codex owns technical operations. System settings and permanent deletion
require permission.

For topical research, find direct matches and relevant cross-references,
read the surrounding passages, and verify the full verse text against the
requested translation. Include reference, full text, translation, specific
edition source, and a plain-language explanation. Distinguish direct matches
from thematic links, flag uncertainty, and report when no further strong
matches are verified. Save every study and append deduplicated results to
its existing topic folder, including spoken-only results.

The local library lookup reads Dad Home's active notes and
`~/Studies/<topic>/study.txt` through a fresh in-memory full-text index.
Search by topic or remembered wording, review the source and excerpt, and
ask Dad to choose if multiple results fit. This lookup creates no persistent
copies or changes to the source records.

```bash
lancedb_memory/.venv/bin/python adws/shiori_library.py 'wrath envy jealousy'
```

Search results identify the originating note ID or study path. Open the
matching study with the existing study pager when requested, using its
margins and readback. Local notes and studies search passed. Dad or EG must
identify the authoritative sermon and research stores before they can be
connected. Add scoped read/index adapters for those stores and verify
description-based retrieval. Live voice routing and collaboration with authorized agents await the protected Bridge
route and Shiori Pi runtime. Keep Bridge permissions limited to the specific
required operations.
