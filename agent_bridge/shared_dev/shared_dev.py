"""Shared development resources: one read-only channel from SQMC to the other machines.

SQMC is the source of truth. `publish` (SQMC only) copies a fixed allowlist into `snapshot/` and records every
file's SHA-256 in `snapshot_manifest.json`, plus whether BATI holds identical bytes. Git carries it to Dad's
computer. `list`, `show` and `verify` run anywhere and only read. No caller names a path: ids come from resources.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SNAP = HERE / "snapshot"
TEXT = {".md", ".js", ".css", ".json", ".html", ".py", ".txt"}
MAX_FILE = 600_000
sys.path.insert(0, str(REPO / "lancedb_memory"))
from agent_bridge_worker.redaction import SecretScanner  # noqa: E402  (the Bridge's own credential detector)


class Refused(Exception):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(name: str = "resources.json") -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def expand(root: Path, rel: str) -> list[Path]:
    """Regular text files under one allowlisted entry. Never follows a link out of the root."""
    base = (root / rel)
    if base.is_symlink() or not str(base.resolve()).startswith(str(root.resolve()) + "/"):
        raise Refused(f"outside the allowlisted root: {rel}")
    found = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file()) if base.is_dir() else []
    if not found:
        raise Refused(f"missing: {rel}")
    keep = []
    for p in found:
        if p.is_symlink() or not str(p.resolve()).startswith(str(root.resolve()) + "/"):
            raise Refused(f"link refused: {p.relative_to(root)}")
        if p.suffix in TEXT and "__pycache__" not in p.parts and ".bak" not in p.name and p.stat().st_size <= MAX_FILE:
            keep.append(p)
    return keep


def collect(cfg: dict, rsc: dict) -> dict[str, bytes]:
    root = Path(cfg["origin_roots"][rsc["root"]])
    scanner, files = SecretScanner(), {}
    for rel in rsc["paths"]:
        for p in expand(root, rel):
            data = p.read_bytes()
            if scanner.found(data.decode("utf-8", "replace")):
                raise Refused(f"credential-like text, not published: {p.relative_to(root)}")
            files[str(p.relative_to(root))] = data
    return files


def peer_hashes(cfg: dict, name: str, rsc: dict, rels: list[str]) -> dict[str, str]:
    peer = cfg["peers"][name]
    root = peer["roots"][rsc["root"]]
    script = "cd %s && sha256sum -- %s 2>/dev/null" % (json.dumps(root), " ".join(json.dumps(r) for r in rels))
    out = subprocess.run(["ssh", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes", peer["host"], script],
                         capture_output=True, text=True, timeout=60).stdout
    return {line.split(None, 1)[1].strip(): line.split()[0] for line in out.splitlines() if line.strip()}


def publish(peers: bool = True) -> dict:
    cfg = load()
    if socket.gethostname().upper() != cfg["origin_machine"]:
        raise Refused(f"publish runs only on {cfg['origin_machine']}")
    manifest = {"published": datetime.now(timezone.utc).isoformat(timespec="seconds"), "origin_machine": cfg["origin_machine"],
                "resources": {}}
    for rsc in cfg["resources"]:
        if "root" not in rsc:
            continue
        files = collect(cfg, rsc)
        out = SNAP / rsc["id"]
        for rel, data in files.items():
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_bytes(data)
        rows = {rel: {"sha256": sha(d), "bytes": len(d)} for rel, d in files.items()}
        for name in (cfg["peers"] if peers else {}):
            try:
                theirs = peer_hashes(cfg, name, rsc, list(rows))
                for rel, row in rows.items():
                    row.setdefault("peers", {})[name] = ("identical" if theirs.get(rel) == row["sha256"]
                                                         else "differs" if rel in theirs else "absent")
            except Exception as exc:                    # an unreachable peer is a finding, not a failure
                for row in rows.values():
                    row.setdefault("peers", {})[name] = "unreachable"
        manifest["resources"][rsc["id"]] = rows
    (HERE / "snapshot_manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify() -> list[str]:
    """Problems found; empty means every snapshot file is exactly what was published and nothing extra is present."""
    problems, mf = [], load("snapshot_manifest.json")
    for rid, rows in mf["resources"].items():
        for rel, row in rows.items():
            p = SNAP / rid / rel
            if not p.is_file() or p.is_symlink():
                problems.append(f"missing {rid}/{rel}")
            elif sha(p.read_bytes()) != row["sha256"]:
                problems.append(f"changed {rid}/{rel}")
        have = {str(p.relative_to(SNAP / rid)) for p in (SNAP / rid).rglob("*") if p.is_file()} if (SNAP / rid).is_dir() else set()
        problems += [f"unlisted {rid}/{x}" for x in sorted(have - set(rows))]
    for rsc in load()["resources"]:
        for rel in ([rsc["in_repo"]] if "in_repo" in rsc else rsc.get("in_repo_files", [])):
            if not (REPO / rel).exists():
                problems.append(f"in-repo resource missing {rsc['id']}: {rel}")
    return problems


def where(rid: str) -> list[Path]:
    for rsc in load()["resources"]:
        if rsc["id"] == rid:
            if "in_repo" in rsc:
                return [REPO / rsc["in_repo"]]
            if "in_repo_files" in rsc:
                return [REPO / f for f in rsc["in_repo_files"]]
            return [SNAP / rid]
    raise Refused(f"unknown resource: {rid}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["list", "show", "verify", "publish"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--no-peers", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            for r in load()["resources"]:
                flag = "  [READ BEFORE " + r["must_read_before"].upper() + "]" if "must_read_before" in r else ""
                print(f"{r['id']}: {r['title']}{flag}\n    {', '.join(str(p.relative_to(REPO)) for p in where(r['id']))}")
        elif a.cmd == "show":
            for base in where(a.id or ""):
                for p in ([base] if base.is_file() else sorted(q for q in base.rglob("*") if q.is_file())):
                    print(p.relative_to(REPO))
        elif a.cmd == "verify":
            bad = verify()
            print("\n".join(bad) if bad else "ok: snapshot matches its manifest")
            return 1 if bad else 0
        else:
            m = publish(not a.no_peers)
            print(json.dumps({k: len(v) for k, v in m["resources"].items()}))
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
