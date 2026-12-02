#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich", "lancedb", "pyarrow"]
# ///
"""ADW Cashy Recent Transactions -- Read the latest transactions off an account's online activity page (no statement is downloaded).

    cd /home/adamsl/agent_blocks && uv run adws/adw_cashy_recent_transactions.py --port 9222

One Cashy operation as one ADW run, in-process, over the DevTools protocol
(see cashy/DESIGN.md). What it reads is in the --json-out result, never in a log.

Phases: code(cashy_recent_transactions)
"""
import sys

from browser_workflow_adw import ENDPOINT_FLAGS, Flag, run_browser_operation
from cashy.operations import cashy_operations

FLAGS = [
    Flag( "account", "the account whose page to read; omit to read the page now open" ),
    Flag( "count", "how many, newest first (default 10, at most 25)", kind="int" ),
    Flag( "page", "which page of activity (default 1)", kind="int" ),
    Flag( "session", "which conversation (default \"default\")" ),
    Flag( "actor", "who is asking: user (default), toyota, sydney, ... -- only the user may approve" ),
    *ENDPOINT_FLAGS,
]

if __name__ == "__main__":
    sys.exit( run_browser_operation( "cashy_recent_transactions", __doc__, sys.argv[ 1: ], FLAGS,
                                     catalog=cashy_operations, default_transport="cdp", stamp_adw_id=True ))
