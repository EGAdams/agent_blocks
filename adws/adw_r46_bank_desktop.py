#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic"]
# ///
"""ADW R46 Bank Desktop -- a bank's own login page, open and in front in the everyday Chrome, without DevTools.

    uv run adws/adw_r46_bank_desktop.py --bank fifth_third

Nothing is typed or clicked; signing in is the person's. Phases: code(adw_r46_bank_desktop)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ))

from cashy.banks.profiles import ALL_BANKS
from r46_repair.bank import BankOnScreen
from r46_repair.desktop import PowerShellDesktop
from r46_repair.run import run_traced


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--bank", required=True )
    parser.add_argument( "--task-id", default="" )
    parser.add_argument( "--json-out", default="" )
    args = parser.parse_args( argv )
    wanted = args.bank.strip().lower().replace( "_", " " )
    profile = next(( b for b in ALL_BANKS if wanted == b.key.replace( "_", " " ) or wanted in b.names ), None )
    if profile is None:
        parser.error( "unknown bank; known: " + ", ".join( b.key for b in ALL_BANKS ))
    return run_traced( "adw_r46_bank_desktop", "r46-repair", args.task_id, args.json_out, { "bank": profile.key },
                       lambda: BankOnScreen( PowerShellDesktop()).show( profile.title, profile.login_url ))


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
