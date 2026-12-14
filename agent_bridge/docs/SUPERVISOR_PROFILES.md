# Supervisor account profiles

Select the account for each supervisor job using the Bridge
`machine-supervisor` agent and workspace. Each profile uses its enrolled
worker and provider login.

| Profile | Machine | Configured provider |
| --- | --- | --- |
| `eg` | SQMC | Claude |
| `mom` | R46 (Rosemary46) | Claude |
| `dad` | Dad's computer | Codex |

Use `inspect` to check a profile's machine status.

```json
{"supervisor":"status","profile":"mom"}
```

Use `implement` to assign a supervisor todo and pass the existing Bridge
request ID separately.

```json
{"supervisor":"todo","profile":"mom","text":"Check the machine worker and watchdog."}
```

From this checkout, use the same profiles directly with the existing ADWs.

```bash
lancedb_memory/.venv/bin/python adws/adw_machine_todo.py --profile mom --text "Check the machine worker and watchdog."
lancedb_memory/.venv/bin/python adws/adw_machine_mailbox.py status --profile mom
```

To switch accounts, choose the desired profile on the next assignment.
Keep the original task and mailbox IDs for work already handed over. The
todo receipt names its actual machine and the mailbox read that follows it.
Use a new idempotency key for a new assignment and the original key when
retrying the same submission.

The Bridge still accepts explicit machine names. A todo with a declared
acceptance check uses its explicit machine because the gateway binds that
evidence to the machine in the original prompt. Generic Bridge Sonnet and
Opus coding agents use their existing SQMC routes. Dad's enrolled login
serves Codex supervisor tasks.

Profiles carry only machine and provider metadata. Login provisioning and
renewal happen through each worker's existing local provider configuration.
