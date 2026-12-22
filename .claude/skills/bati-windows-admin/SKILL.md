---
name: bati-windows-admin
description: Run elevated PowerShell on BATI's Windows host (DESKTOP-SHDBATI) from this WSL over a dedicated SSH key, and diagnose or repair BATI's Windows Tailscale client. Use whenever BATI's Windows side needs an admin command, whenever "the dashboard can't be reached from BATI" / the tailnet URL fails in BATI's Windows browser while WSL reaches it fine, whenever `tailscale status` on Windows says "Tailscale is starting" or NoState / NeedsLogin, or when the bati-windows-tailscale supervisor check fails. Also use before asking EG to paste any PowerShell into a Windows terminal — this channel exists so that nobody has to copy and paste.
argument-hint: "[what to run or fix on BATI's Windows side]"
---

# BATI's Windows host: elevated PowerShell and Windows Tailscale

BATI is two machines in one box: this WSL (a Linux tailnet node, 100.80.49.10) and the Windows host
around it (a separate Tailscale node, `desktop-shdbati-2`, 100.96.120.127). The dashboard lives on
SQMC, and people on BATI's desktop open it in a **Windows** browser, so it is the *Windows* Tailscale
that has to be healthy. This WSL's `tailscaled` being fine proves nothing about it.

## Run an elevated PowerShell script

Write the script to a file (never a long one-liner), then:

```bash
.claude/skills/bati-windows-admin/scripts/run_elevated.sh /path/to/script.ps1
```

It copies the file to BATI's Windows temp folder and runs it over SSH as `NewUser` with the dedicated
key. The session is elevated because `NewUser` is an administrator and Windows OpenSSH hands admins
their full token. Why files and not inline commands: quoting between bash, ssh, cmd and PowerShell
breaks long commands, and EG's own terminal wraps long lines (which once split an SSH key in two).

Two traps the script already handles, worth knowing if you do it by hand:
- Connect to the **default-route gateway** (`ip route`, e.g. 172.30.160.1), not `localhost`. From WSL,
  `localhost` is WSL's own sshd and rejects the key.
- The user is `NewUser`, and the key is `~/.ssh/id_ed25519_bati_admin` (comment `claude-bati-admin`).

If it fails with "Permission denied", the key line is missing or mangled in
`C:\ProgramData\ssh\administrators_authorized_keys`; read `references/setup.md` to restore it.

## When the dashboard "can't be reached from BATI"

Work from the cheap end, and don't touch the dashboard until you've shown it is the one that's down.

1. From WSL, `curl -s -o /dev/null -w '%{http_code}' http://desktop-2obsqmc.tailb8fc54.ts.net:8765/`
   and the same for `http://localhost:8765/`. 200 means the dashboard is fine and the fault is on
   BATI's Windows side. (`dashboard-proxy` on BATI forwards :8765 to SQMC; SQMC runs
   `dashboard-server.service`.)
2. Run `scripts/tailscale_status.ps1` through `run_elevated.sh`. It prints the prefs, the backend state,
   the service log's last state changes and a ping to SQMC.
3. Read it like this:
   - `BackendState=Running` and the ping answers: Tailscale is fine; look at DNS. Windows resolves the
     tailnet name to SQMC's *public* Funnel addresses when the client is down, so retest after step 4.
   - `NoState` / `NeedsLogin` with log lines "client disconnected: disconnecting Tailscale", or
     `ForceDaemon` false: this is the 2026-12-22 fault. Unattended mode is off, so whenever a
     client (the GUI, a CLI call) disconnects, Tailscale shuts itself off. Repair below.
   - Control plane unreachable, or a different message: that's a new problem; read the log before acting.
4. Repair: `scripts/tailscale_unattended_repair.ps1` through `run_elevated.sh`. It runs
   `tailscale set --unattended` then `tailscale up` and shows the state again 20 seconds later. After a
   good repair the log reads "client disconnected: **staying on profile**" instead of "disconnecting".

**Do not** `tailscale logout`, uninstall, or re-register without EG's explicit yes. That makes a new node
identity (the old `desktop-shdbati-2` would sit offline in the admin console), and none of the faults
above need it.

## Monitoring

The Machine Supervisor has a no-model check, `bati-windows-tailscale`
(`adws/machine_supervisor/checks/bati_windows_tailscale.py`, entry in `adws/machine_supervisor/machines.json`
under BATI). Every two minutes it checks three things and prints one line each: the Windows client is
Running, SQMC is an online peer from Windows, and the admin channel still works with `ForceDaemon` true.
It also repairs: when the client is down or unattended mode is off and the admin channel works, it runs the
same two commands as `tailscale_unattended_repair.ps1` (at most once per 10 minutes), looks again, and mails EG
whether it worked, or, at most once per six hours, that it could not. State is in
`~/.local/state/bati_windows_tailscale.json`. The supervisor's own shell guard forbids `ssh`, key files and
`tailscale up`, so a fault the check cannot fix escalates to EG with the line that names the blocker, and the repair
is then yours to run by hand. Verified live 2026-12-22 by switching unattended mode off: repaired in 17 s, mail sent.

## Adding other Windows admin tasks

Put the script in a file, read-only first, then run it. Keep each script to one purpose and have it
print what it found, so the transcript is the evidence. Anything that changes state beyond what EG asked
for needs a question first. This channel is full admin on EG's machine; the key is dedicated so it can be
revoked alone (delete its line from `administrators_authorized_keys`).
