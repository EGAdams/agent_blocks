"""Forced OpenSSH command on Dad's computer. Runs as the existing user."""
from __future__ import annotations

import hashlib
import json
import os
import socket
import stat
import subprocess
from pathlib import Path

IMAGES = Path("/home/adamsl/images")
SCRATCH = Path("/home/adamsl/.local/share/sheila-ssh/acceptance")
ORIGINAL = b"Sheila SSH acceptance upload\n"
EDITED = ORIGINAL + b"Edited on dadscomputer\n"


def manifest(root: Path) -> dict:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"expected a real directory: {root}")
    files = {}
    dirs = []

    def walk_error(error: OSError) -> None:
        raise error

    for folder, children, names in os.walk(root, onerror=walk_error):
        for name in sorted(children + names):
            path = Path(folder, name)
            relative = str(path.relative_to(root))
            if path.is_symlink():
                raise ValueError(f"symbolic link in approved tree: {relative}")
            if path.is_dir():
                dirs.append(relative)
            elif path.is_file():
                with path.open("rb") as stream:
                    files[relative] = [os.fstat(stream.fileno()).st_size, hashlib.file_digest(stream, "sha256").hexdigest()]
            else:
                raise ValueError(f"unsupported entry in approved tree: {relative}")
    return {"files": files, "directories": sorted(dirs)}


def edit_probe() -> str:
    probe = SCRATCH / "roundtrip/probe.txt"
    if probe.parent.resolve() != probe.parent:
        raise ValueError("scratch probe directory contains a symbolic link")
    descriptor = os.open(probe, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "r+b") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("scratch probe must be a regular file with one link")
        content = file.read(len(EDITED) + 1)
        if content == ORIGINAL:
            file.write(EDITED[len(ORIGINAL):])
        elif content != EDITED:
            raise ValueError("scratch probe has unexpected content")
        file.seek(0)
        return file.read().decode().strip()


def main() -> None:
    if socket.gethostname() != "dadscomputer":
        raise ValueError("unexpected remote hostname")
    command = os.environ.get("SSH_ORIGINAL_COMMAND", "")
    if command == "hostname":
        print(socket.gethostname())
    elif command == "manifest":
        print(json.dumps(manifest(IMAGES)))
    elif command == "service-status":
        subprocess.run(["/usr/bin/systemctl", "--user", "is-active", "agent-bridge-worker-machine.service"], check=True)
    elif command == "service-log-status":
        result = subprocess.run(
            ["/usr/bin/journalctl", "--user", "-u", "agent-bridge-worker-machine.service",
             "-p", "warning", "-n", "10", "--no-pager", "-o", "json"],
            capture_output=True, text=True, check=True, timeout=10,
        )
        print(len(result.stdout.splitlines()))
    elif command == "edit-probe":
        print(edit_probe())
    elif command.startswith(("rsync --server ", "scratch-rsync --server ")):
        scratch = command.startswith("scratch-rsync ")
        root = SCRATCH if scratch else IMAGES
        if root.resolve() != root or not root.is_dir():
            raise ValueError("approved rsync directory is missing or a symbolic link")
        env = dict(os.environ, SSH_ORIGINAL_COMMAND="rsync " + command.split(" ", 1)[1])
        os.execve("/usr/bin/rrsync", ["rrsync", "-munge", "-no-del", "-no-overwrite", str(root)], env)
    else:
        raise ValueError("command is outside Sheila's SSH allowlist")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error))
