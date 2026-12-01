#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic"]
# ///
"""ADW Toshiba Find Vue Sequence -- pull each Toshiba backup zip off the
jewelry host one at a time, unzip it, look for the Vue Sequence Diagram
project, and stop at the first zip that holds it.

For each zip, in order:
  fetch (scp) -> extract (unzip into its own new dir) -> search
  found     -> leave the extracted tree, delete only the downloaded zip, stop
  not found -> delete the extracted tree AND the zip, move to the next one

Nothing is ever written outside `--work-dir`, and nothing on the remote host
is touched (read-only scp). Only the directory this run created for a zip is
ever deleted.

A match is, outside any node_modules: a directory named like
"sequence diagram" (any separator), or a package.json that depends on vue
and whose name/description mentions "sequence".

Usage:
    uv run adws/adw_toshiba_find_vue_sequence.py [--work-dir ~/toshiba_search]
        [--host tinman72@americansjewelry.com] [--remote-dir toshiba]
        [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

ZIPS: list[str] = [
    "toshiba_2022_april.zip",
    "august.zip",
    "toshiba_2022_july.zip",
    "toshiba_2022_june_2nd_3rd_week.zip",
    "4th_week.zip",
    "toshiba_2022.zip",
]

NAME_RX = re.compile(r"sequence[\W_]*diagram", re.IGNORECASE)


class Hit(BaseModel):
    path: str
    reason: str


class ZipOutcome(BaseModel):
    zip_name: str
    status: str  # found | not_found | fetch_failed | extract_failed | dry_run
    extract_dir: str | None = None
    hits: list[Hit] = []
    nested_archives: int = 0
    seconds: float = 0.0


class IFetcher(Protocol):
    def fetch(self, zip_name: str, dest: Path) -> None: ...


class IExtractor(Protocol):
    def extract(self, zip_path: Path, into: Path) -> None: ...


class IProjectFinder(Protocol):
    def find(self, root: Path) -> list[Hit]: ...


class ScpFetcher:
    def __init__(self, host: str, remote_dir: str) -> None:
        self._host = host
        self._remote_dir = remote_dir

    def fetch(self, zip_name: str, dest: Path) -> None:
        for attempt in range(3):  # a dropped connection is retried, not fatal
            r = subprocess.run(
                ["scp", "-q", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=15",
                 f"{self._host}:{self._remote_dir}/{zip_name}", str(dest)])
            if r.returncode == 0:
                return
            time.sleep(5 * (attempt + 1))
        raise RuntimeError("scp failed after 3 attempts")


class UnzipExtractor:
    def extract(self, zip_path: Path, into: Path) -> None:
        # -q quiet, -o overwrite (dir is new), exit 1 = warnings only.
        r = subprocess.run(["unzip", "-q", "-o", str(zip_path), "-d", str(into)])
        if r.returncode not in (0, 1):
            raise RuntimeError(f"unzip exit {r.returncode}")


class VueSequenceFinder:
    def find(self, root: Path) -> list[Hit]:
        hits: list[Hit] = []
        for p in root.rglob("*"):
            rel = p.relative_to(root)
            if "node_modules" in rel.parts:
                continue
            if p.is_dir() and NAME_RX.search(p.name):
                hits.append(Hit(path=str(p), reason="directory name"))
            elif p.name == "package.json" and p.is_file():
                try:
                    pkg = json.loads(p.read_text(errors="replace"))
                except Exception:
                    continue
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                label = f"{pkg.get('name', '')} {pkg.get('description', '')}"
                if "vue" in deps and re.search(r"sequence", label, re.IGNORECASE):
                    hits.append(Hit(path=str(p.parent), reason=f"vue package.json ({pkg.get('name')})"))
        return hits


def count_nested(root: Path) -> int:
    return sum(1 for p in root.rglob("*") if p.suffix.lower() in {".zip", ".tar", ".gz", ".7z", ".rar"})


class Workflow:
    def __init__(self, fetcher: IFetcher, extractor: IExtractor,
                 finder: IProjectFinder, work: Path) -> None:
        self._fetcher, self._extractor, self._finder, self._work = fetcher, extractor, finder, work

    def run_one(self, zip_name: str) -> ZipOutcome:
        t0 = time.time()
        stem = Path(zip_name).stem
        zip_path = self._work / zip_name
        out = self._work / stem
        if out.exists():  # never reuse or delete something this run did not create
            return ZipOutcome(zip_name=zip_name, status="extract_failed", extract_dir=str(out))
        try:
            self._fetcher.fetch(zip_name, zip_path)
        except Exception as e:
            zip_path.unlink(missing_ok=True)
            print(f"  fetch failed: {e}")
            return ZipOutcome(zip_name=zip_name, status="fetch_failed", seconds=time.time() - t0)
        out.mkdir()
        try:
            self._extractor.extract(zip_path, out)
        except Exception as e:
            print(f"  extract failed: {e}")
            shutil.rmtree(out, ignore_errors=True)
            zip_path.unlink(missing_ok=True)
            return ZipOutcome(zip_name=zip_name, status="extract_failed", seconds=time.time() - t0)
        hits = self._finder.find(out)
        nested = count_nested(out)
        zip_path.unlink(missing_ok=True)
        if hits:
            return ZipOutcome(zip_name=zip_name, status="found", extract_dir=str(out),
                              hits=hits, nested_archives=nested, seconds=time.time() - t0)
        shutil.rmtree(out, ignore_errors=True)
        return ZipOutcome(zip_name=zip_name, status="not_found", nested_archives=nested,
                          seconds=time.time() - t0)


def build_application(host: str, remote_dir: str, work: Path) -> Workflow:
    """The only place concretes are named."""
    return Workflow(ScpFetcher(host, remote_dir), UnzipExtractor(), VueSequenceFinder(), work)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", default=str(Path.home() / "toshiba_search"))
    ap.add_argument("--host", default="tinman72@americansjewelry.com")
    ap.add_argument("--remote-dir", default="toshiba")
    ap.add_argument("--only", action="append", help="search just this zip (repeatable)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    work = Path(a.work_dir).expanduser()
    if a.dry_run:
        print(f"would search, in order, into {work}:")
        for z in ZIPS:
            print(f"  {a.host}:{a.remote_dir}/{z}")
        return 0
    work.mkdir(parents=True, exist_ok=True)
    wf = build_application(a.host, a.remote_dir, work)
    log: list[ZipOutcome] = []
    for z in (a.only or ZIPS):
        print(f"[{z}] fetching, extracting, searching...", flush=True)
        o = wf.run_one(z)
        log.append(o)
        print(f"[{z}] {o.status} ({o.seconds:.0f}s)", flush=True)
        if o.status == "found":
            print("\nFOUND in", z)
            for h in o.hits:
                print(f"  {h.path}   [{h.reason}]")
            if o.nested_archives:
                print(f"  note: {o.nested_archives} nested archive(s) inside, left packed")
            break
    (work / "run_log.json").write_text(json.dumps([o.model_dump() for o in log], indent=2))
    return 0 if any(o.status == "found" for o in log) else 1


if __name__ == "__main__":
    sys.exit(main())
