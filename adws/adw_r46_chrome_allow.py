#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic"]
# ///
"""ADW R46 Chrome Allow -- press Chrome's "Allow remote debugging?" for Cashy's relay, on a person's say-so.

    uv run adws/adw_r46_chrome_allow.py --approved-by EG --words "yes, allow it"

Run only when that person has just said yes. Phases: code(adw_r46_chrome_allow)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ))

from r46_repair.allow import ApproveAllow, LoopbackRelay
from r46_repair.desktop import PowerShellDesktop
from r46_repair.run import run_traced

SCRIPT = Path( __file__ ).resolve().parent / "r46_repair" / "chrome_allow.ps1"


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--approved-by", required=True )
    parser.add_argument( "--words", required=True, help="what the person said" )
    parser.add_argument( "--task-id", default="" )
    parser.add_argument( "--json-out", default="" )
    args = parser.parse_args( argv )
    return run_traced( "adw_r46_chrome_allow", "r46-repair", args.task_id, args.json_out,
                       { "approved_by": args.approved_by, "words": args.words },
                       lambda: ApproveAllow( PowerShellDesktop( script=SCRIPT ), LoopbackRelay())
                       .approve( args.approved_by, args.words ))


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
