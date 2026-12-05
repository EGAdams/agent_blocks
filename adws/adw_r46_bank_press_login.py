#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic"]
# ///
"""ADW R46 Bank Press Login -- one real mouse click on a bank's Log In button, under its password box.

    uv run adws/adw_r46_bank_press_login.py --bank fifth_third

For when Chrome has filled the form but a DevTools click doesn't release it (EG allows pressing Log In on an
autofilled form, 2026-12-01). Run it only then. Nothing is typed and no field is read.
Phases: code(adw_r46_bank_press_login)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ))

from r46_repair.desktop import PowerShellDesktop
from r46_repair.run import run_traced

SCRIPT = Path( __file__ ).resolve().parent / "r46_repair" / "bank_login.ps1"
#: the login page's window title, per bank whose real click has been seen to work
LOGIN_TITLES = { "fifth_third": "login - Fifth Third Bank" }


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--bank", default="fifth_third", choices=sorted( LOGIN_TITLES ))
    parser.add_argument( "--task-id", default="" )
    parser.add_argument( "--json-out", default="" )
    args = parser.parse_args( argv )
    return run_traced( "adw_r46_bank_press_login", "r46-repair", args.task_id, args.json_out, { "bank": args.bank },
                       lambda: PowerShellDesktop( script=SCRIPT ).run({ "title": LOGIN_TITLES[ args.bank ]}))


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
