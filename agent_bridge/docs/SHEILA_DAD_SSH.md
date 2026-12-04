# Sheila's SSH access to Dad's computer

BATI reaches `dadscomputer` as the ordinary `adamsl` user at
`100.100.229.107:22`. Its dedicated key and pinned host key live under
`~/.config/sheila/dad-ssh`, outside Pi's Bubblewrap workspace. Dad's OpenSSH
enrollment restricts that key to BATI's Tailscale address and the forced
endpoint in `~/.local/share/sheila-ssh/endpoint.py`. The host key was read
over SQMC's existing verified admin connection. SQMC's private key stayed
on SQMC.

Send Sheila a normal Post Office or Bridge assignment with structured text
`{"sheila":"run_adw","adw":"<name>"}`.

| ADW | Operation | Scope |
| --- | --- | --- |
| `dad_ssh_probe` | inspect | Tailscale, host identity, images listing, worker health, and count of recent journal warnings |
| `dad_ssh_transfer` | implement | Copy BATI's images tree to Dad. Existing matching files are reused. Conflicts fail before transfer. Verify every source path, size and SHA-256 from Dad. |
| `dad_ssh_acceptance` | implement | Create a dedicated scratch subdirectory, upload a test file, edit and read it on Dad, and download and check the result on BATI. Repeating the probe reuses the same checked content. |

The adapter reads BATI's images tree using the worker's existing user
permissions. The model's mount list and network policy stay unchanged.
For images and acceptance scratch, the server runs restricted rsync with
link munging, deletion disabled, and overwrites disabled. The only edit
command is the named scratch test. Additional remote diagnostics or edit
workflows can be added as named operations with an explicit directory scope.

Use the existing SQMC request supervisor to dispatch `dad_ssh_probe` with
a stable key. For write ADWs, submit an authorized implement task with a
request and a stable idempotency key. The regular supervisor tracks the
request. The SSH adapter serializes concurrent runs and applies connect,
idle and total timeouts. The Object Debugger receives command, result and
failure events through the existing activity feed. Gateway escalation mail
remains exception-only.

To revoke access, remove the `sheila-bati-dad` public-key entry from Dad's
authorized_keys through the existing admin path. To rotate the host key,
verify the new public host key through that admin path before replacing
BATI's pin.
