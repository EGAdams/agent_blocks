# Setting up or restoring the admin SSH channel

Needed only if `run_elevated.sh` answers "Permission denied" or there is no key.

Pieces: Windows OpenSSH `sshd` running; `sshd_config` has `Match Group administrators` with
`AuthorizedKeysFile __PROGRAMDATA__/ssh/administrators_authorized_keys`; the dedicated key pair in this
WSL (`ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_bati_admin -C claude-bati-admin -N ''`).

Getting the public key into `C:\ProgramData\ssh\administrators_authorized_keys` takes an elevated session,
which is the thing we don't have yet, so EG has to run it once. Use EG's fixed runner, not a pasted
one-liner: `C:\Users\NewUser\Desktop\execute_for_debug.ps1` self-elevates, shows
`execute_for_debug.payload.ps1` and waits for Enter, and writes `execute_for_debug.out.txt` that we read
from `/mnt/c/Users/NewUser/Desktop/`. Replace the payload with a script that:

1. rewrites the file with only well-formed key lines (`^ssh-(ed25519|rsa|ecdsa\S*) AAAA\S+ \S+`) plus
   the key from `~/.ssh/id_ed25519_bati_admin.pub`, as UTF-8 without BOM;
2. fixes the ACL, which sshd insists on: `icacls <file> /inheritance:r /grant "SYSTEM:F" /grant "Administrators:F"`.

Then tell EG to run `powershell -ExecutionPolicy Bypass -File C:\Users\NewUser\Desktop\execute_for_debug.ps1`
and press Enter. The Desktop is the local one (`C:\Users\NewUser\Desktop`), not OneDrive.

The other authorized key in that file is SQMC's supervisor key (`adamsl@DESKTOP-2OBSQMC`); keep it.
