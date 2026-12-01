"""The fixed Dad Object Debugger release gate. Run with the inspector's Python."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
MEMORY = WORKSPACE / "lancedb_memory"
DASHBOARD = WORKSPACE.parent / "letta-code-debugger-fix/dashboard"
UI = DASHBOARD / "adw_debugger_ui"
STAGED = DASHBOARD / "js/adw-run-sequence"


def run(argv: list[str], cwd: Path) -> None:
    subprocess.run(argv, cwd=cwd, check=True)


def main() -> None:
    for name in ("test_object_trace.py", "test_sssf_reader_handles.py"):
        run([sys.executable, "-B", str(MEMORY / "object_trace/tests" / name)], MEMORY)

    run(["node", "node_modules/vitest/vitest.mjs", "run"], UI)
    run(["node", "node_modules/vue-tsc/bin/vue-tsc.js", "--noEmit"], UI)
    with tempfile.TemporaryDirectory(prefix=".dad-debugger-build-", dir=WORKSPACE) as scratch:
        run(["node", "node_modules/vite/bin/vite.js", "build", "--outDir", f"{scratch}/panel"], UI)
        run(["node", "node_modules/vite/bin/vite.js", "build", "--config", "vite.embed.config.ts",
             "--outDir", f"{scratch}/embed"], UI)
        for name in ("adw-run-sequence.js", "adw-run-sequence.css"):
            if (Path(scratch) / "embed" / name).read_bytes() != (STAGED / name).read_bytes():
                raise SystemExit(f"Built {name} differs from the staged artifact")

    # The service runs the inspector directly from MEMORY. Its loaded build must
    # match disk before this asset-only operation can promise a rollback.
    sys.path.insert(0, str(MEMORY))
    from object_trace.service import source_build

    with urllib.request.urlopen("http://127.0.0.1:8790/api/health", timeout=10) as response:
        health = json.load(response)
    # The prefix is repository HEAD at startup and can move for unrelated work.
    loaded = str(health.get("build", "")).partition("+")[2]
    tested = source_build().partition("+")[2]
    if health.get("ok") is not True or loaded != tested:
        raise SystemExit("Running inspector is unhealthy or differs from the tested source")


if __name__ == "__main__":
    main()
