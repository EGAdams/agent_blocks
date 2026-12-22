#!/usr/bin/env bash
# Run a PowerShell script on BATI's Windows host, elevated, from this WSL. Usage: run_elevated.sh <script.ps1>
# Why the gateway IP: `localhost` from WSL is WSL's own sshd; Windows' sshd is the default route's gateway.
set -euo pipefail
script="${1:?usage: run_elevated.sh <script.ps1>}"
key="$HOME/.ssh/id_ed25519_bati_admin"
gw="$(ip route | awk '/default/{print $3; exit}')"
[ -r "$key" ] || { echo "no key at $key: see references/setup.md" >&2; exit 2; }
[ -n "$gw" ] || { echo "no default route, so no Windows gateway" >&2; exit 2; }
opts=(-i "$key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=8)
name="claude_$(basename "$script")"
scp -q "${opts[@]}" "$script" "NewUser@$gw:C:/Users/NewUser/AppData/Local/Temp/$name"
ssh "${opts[@]}" "NewUser@$gw" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\Users\\NewUser\\AppData\\Local\\Temp\\$name"
