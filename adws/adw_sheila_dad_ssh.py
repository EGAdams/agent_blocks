"""Run Sheila's fixed Dad SSH diagnostics, image transfer, or scratch acceptance."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path

from machine_supervisor.adw import finish, start
from machine_supervisor.adapters.live import PostOfficeSteps
from sheila_ssh.endpoint import EDITED, IMAGES, ORIGINAL, manifest

TARGET = "adamsl@100.100.229.107"
CONFIG = Path.home() / ".config/sheila/dad-ssh"
SSH = [
    "/usr/bin/ssh", "-F", "/dev/null", "-i", str(CONFIG / "identity"),
    "-o", f"UserKnownHostsFile={CONFIG / 'known_hosts'}", "-o", "GlobalKnownHostsFile=/dev/null",
    "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
    "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=2",
]


class DadSsh:
    def __init__(self, record):
        self.record = record

    def run(self, label: str, argv: list[str], timeout: int = 45) -> str:
        self.record("command", label)
        process = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        if process.returncode:
            raise ValueError(f"{label} exited {process.returncode}: {process.stderr.strip()[-600:]}")
        self.record("output", f"{label} succeeded")
        return process.stdout.strip()

    def ssh(self, command: str, timeout: int = 45) -> str:
        return self.run(f"DAD SSH {command}", [*SSH, TARGET, command], timeout)

    def rsync(self, source: str, target: str, *, scratch: bool = False) -> str:
        return self.run(
            "DAD rsync download" if source.startswith(TARGET) else "DAD rsync upload",
            ["/usr/bin/rsync", "-rt", "--ignore-existing", "--omit-dir-times", "--timeout=30",
             "--itemize-changes", "-e", shlex.join(SSH), "--rsync-path=scratch-rsync" if scratch else "--rsync-path=rsync",
             source, target], 300,
        )

    def probe(self) -> dict:
        ping = self.run("Tailscale ping dadscomputer", ["tailscale", "ping", "--c=1", "100.100.229.107"], 15)
        hostname = self.ssh("hostname")
        if hostname != "dadscomputer":
            raise ValueError(f"unexpected remote hostname: {hostname}")
        snapshot = json.loads(self.ssh("manifest"))
        return {"hostname": hostname, "tailscale": ping, "worker": self.ssh("service-status"),
                "recent_worker_warning_entries": int(self.ssh("service-log-status")),
                "files": len(snapshot["files"]), "directories": len(snapshot["directories"]),
                "listing_sample": sorted([*snapshot["directories"], *snapshot["files"]])[:5]}

    def transfer(self) -> dict:
        source = manifest(IMAGES)
        before = json.loads(self.ssh("manifest"))
        conflicts = [name for name, info in source["files"].items()
                     if (name in before["files"] and info != before["files"][name]) or name in before["directories"]]
        conflicts.extend(set(source["directories"]) & before["files"].keys())
        if conflicts:
            raise ValueError(f"destination conflicts, files preserved: {sorted(conflicts)[:10]}")
        missing = source["files"].keys() - before["files"].keys()
        if missing or set(source["directories"]) - set(before["directories"]):
            self.rsync(f"{IMAGES}/", f"{TARGET}:./")
        self.record("command", "Verify destination sizes and SHA-256 checksums")
        after = json.loads(self.ssh("manifest"))
        if (any(after["files"].get(name) != info for name, info in source["files"].items())
                or not set(source["directories"]).issubset(after["directories"]) or manifest(IMAGES) != source):
            raise ValueError("source changed or destination failed SHA-256, size or directory verification")
        self.record("output", f"Verified {len(source['files'])} file(s) by SHA-256")
        return {"host": "dadscomputer", "path": str(IMAGES), "files": len(source["files"]),
                "destination_files": len(after["files"]), "bytes": sum(info[0] for info in source["files"].values()),
                "new_files": len(missing), "sha256": dict(list(source["files"].items())[:3])}

    def acceptance(self) -> dict:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            upload = folder / "roundtrip"
            upload.mkdir()
            (upload / "probe.txt").write_bytes(ORIGINAL)
            self.rsync(str(upload), f"{TARGET}:./", scratch=True)
            edited = self.ssh("edit-probe")
            download = folder / "returned.txt"
            self.rsync(f"{TARGET}:roundtrip/probe.txt", str(download), scratch=True)
            if edited != EDITED.decode().strip() or download.read_bytes() != EDITED:
                raise ValueError("returned scratch content differs from the remote edit")
            return {"verified": "rsync upload, remote creation and edit, remote read, rsync download",
                    "returned": edited}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("probe", "transfer", "acceptance"))
    action = parser.parse_args().action
    adw_id, kit = start(f"Sheila DAD SSH {action}")

    event_root = Path(os.environ.get("AGENT_POST_OFFICE_ROOT") or Path(__file__).resolve().parent / "adw_data/post_office")
    steps = PostOfficeSteps(event_root / "events.jsonl", "sheila")
    steps.adw_id = adw_id

    def record(phase: str, message: str) -> None:
        steps.step(adw_id, phase, message)
        kit.log.line(f"[{adw_id}] {message}")

    try:
        with (CONFIG / "operation.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            dad = DadSsh(record)
            result = {"probe": dad.probe, "transfer": dad.transfer, "acceptance": dad.acceptance}[action]()
        record("finished", f"DAD SSH {action} verified")
        return finish(None, True, f"DAD SSH {action} verified", result, adw_id, as_json=True)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        record("error", f"DAD SSH {action} failed: {error}")
        return finish(None, False, str(error), adw_id=adw_id, as_json=True)


if __name__ == "__main__":
    raise SystemExit(main())
