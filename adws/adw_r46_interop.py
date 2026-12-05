#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic"]
# ///
"""ADW R46 Interop -- can this distro reach Windows and its desktop, and if not, why? Read-only.

    uv run adws/adw_r46_interop.py

Phases: code(adw_r46_interop)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ))

from r46_repair.desktop import PowerShellDesktop
from r46_repair.interop import report
from r46_repair.run import run_traced


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--task-id", default="" )
    parser.add_argument( "--json-out", default="" )
    args = parser.parse_args( argv )
    return run_traced( "adw_r46_interop", "r46-repair", args.task_id, args.json_out, {},
                       lambda: report( PowerShellDesktop()))


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
