# Dad’s voice Bible study

Dad can ask ChatGPT by voice for Bible references on any topic and specify
a translation or number of results. ChatGPT defaults to about five results
in the public-domain KJV. Open a reliable edition or publisher source and
check the verse reference, complete wording, and surrounding passage before
including a result. Use the requested edition throughout. If the requested
wording cannot be verified or reproduced, say so and offer verified
references and context or ask before switching translations. Explain in one
or two sentences why each verse relates. Label direct keyword matches and
related concepts separately. For jealousy, distinguish God's claim to
exclusive worship from human envy, rivalry, or rage.

## Authenticated Bridge calls

Use `submit_agent_task` with agent and workspace `dad-codex` and operation
`implement`. The existing Dad worker runs this fixed entry point from
`/home/adamsl/agent_blocks`. Poll the task and relay its result before
sending the next action. The Bridge prompt should ask Dad Codex to run only
the exact invocation, treating the encoded argument as opaque data. Encode
the serialized UTF-8 JSON as standard Base64 without newlines. Use the
Base64 alphabet only in that argument. Do not paste study text into a
shell or into the worker's instructions.

```text
lancedb_memory/.venv/bin/python adws/dad_text_study.py show --payload BASE64
```

The payload has `topic`, optional `translation` (defaults to `KJV`),
optional `label`, and a `verses` array. Each verse has `reference`,
`text`, `match` (`direct keyword` or `related concept`), `context`,
and the verified edition's HTTP(S) `source`. ChatGPT is responsible for
verification against those sources. The terminal tool validates the
payload and displays the supplied text offline. For preformatted text,
pass `--text` with the same Base64 transport and include the translation
and reference labels in the text. A local caller can use stdin instead
of `--payload`.

Only send live `show` after Dad asks to switch the visible screen to the
study. While the study is active, route these spoken requests to the same
entry point:

| Dad says | Arguments |
| --- | --- |
| Bare “More” or “Next” | `next` |
| Back or Previous | `back` |
| Read the screen | `snapshot` |
| Exit study | `exit` |
| “Do you have any more verses?”, “Find more scriptures”, or “more verses” | Read the active study with `snapshot`, research and verify additional verses, then `append --payload BASE64` |

Send each spoken navigation request once. Exit clears the study frame
and closes its session. Snapshot returns the last frame successfully
written, including its page and footer. It reads the pager's record of
the display. The to-do pager retains its own state and can be redrawn
through its existing Bridge action.

## Persistent studies · high priority

Save every verse and explanation Dad receives. Use structured study JSON for
all Bible study results. `show` and `append` save by default to
`/home/adamsl/Studies/<topic-folder>/study.txt`. For a spoken answer that should leave
the terminal as it is, use `save --payload BASE64` with the same JSON as
`show`. Wait for a successful save before giving Dad the results. Plain-text
`show --text` remains available for other reading material.

For “open my study on jealousy” or equivalent, send
`lancedb_memory/.venv/bin/python adws/dad_text_study.py open --topic Jealousy`
through the same authenticated Bridge workflow. Use the requested saved topic
for other studies. Never generate replacement content when asked to open a
saved study. The open action restores the existing pager and supports further
append requests. Repeat references in the same translation are skipped, and
new batches preserve the earlier text. “Jealousy”, “Jealousy and Envy”, and
`jealousy_and_envy` all open and save the same lowercase snake_case archive,
`/home/adamsl/Studies/jealousy_and_envy/study.txt`.
The existing `Holiness` and `Obedience` folders retain their names.

## Researching additional verses

This is the follow-up requirement for Bridge task
`t_f629667951a847d329034654`. Keep the active topic and translation and
exclude every reference in the snapshot's `references` list, including
references on pages Dad has yet to visit. Search beyond the initial
four or five matches. Follow cross-references and search synonyms and
related biblical concepts, then read the surrounding passage to
verify the connection and wording in the active translation.

Give Dad each reference, verified verse and a short reason it fits.
Use `direct keyword` when the verse directly uses the study wording,
and `related concept` for a thematic connection. Use the verse's
`context` field for the reason, and include its edition source.
If no further strong, verified references turn up, say so and leave
the study as it is.

Send the same JSON shape as `show` plus the snapshot's `study_id`.
Copy the topic and translation exactly. Use full book names and one
verse per entry (for example, `1 Corinthians 13:4`). The helper checks
the study identity under its session lock and filters duplicate
references within the batch and across the study. A duplicate-only
retry returns `added: 0`. Each batch starts a new page and the display
stays at the current page. If Dad explicitly asks to open the new
verses, add `--open-new` to open the first new page. The same voice
commands navigate all the pages.

The Bridge caps each prompt at 8,000 characters. Keep each verified
batch within that limit. Plain-text and older study sessions can still
be navigated. Start a structured study with `show` to enable research
and append for those sessions.

## Offline demonstration

From the repository root, preview the verified KJV fixture on a virtual
80×30 display. The preview opens no terminal or live session.

```bash
lancedb_memory/.venv/bin/python adws/dad_text_study.py show --dry-run \
  < adws/fixtures/dad_jealousy_kjv.json
lancedb_memory/.venv/bin/python adws/dad_text_study.py show --dry-run --page 2 \
  < adws/fixtures/dad_jealousy_kjv.json
```

The study shares Dad's pager renderer and console checks. It keeps its
state in `/run/user/<uid>/dad-text-study`, with owner-only access, and
uses the existing authenticated Bridge. The entry point runs no shell
commands and opens no network listener.
