#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW n8n Bridge -- the loopback service through which n8n starts Mazda's ADWs and watches their phases.

    cd /home/adamsl/agent_blocks && lancedb_memory/.venv/bin/python adws/adw_n8n_bridge_service.py

n8n names a row of adws/n8n_bridge/adw_table.json and a correlation id; the bridge starts that ADW
once, follows its phases through the Object Debugger's own records (sssf.db), resumes the n8n
execution's Wait node for each phase in order, and keeps a ledger the supervisor reads. Read
adws/n8n_bridge/DESIGN.md first. Unit: adw-n8n-bridge (systemd user), 127.0.0.1:5683.
"""
from __future__ import annotations

import logging
import signal
import sys
import threading
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ))

from n8n_bridge.http_api import make_server       # noqa: E402
from n8n_bridge.kit import BridgeSettings, build_bridge   # noqa: E402


def main() -> int:
    logging.basicConfig( level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s" )
    settings = BridgeSettings.from_environment()
    bridge = build_bridge( settings )
    stop = threading.Event()
    watcher = threading.Thread( target=bridge.run_forever, args=( stop, ), name="n8n-bridge-watch", daemon=True )
    watcher.start()
    server = make_server( bridge, settings.host, settings.port )

    def _stop( *_args ) -> None:
        stop.set()
        threading.Thread( target=server.shutdown, daemon=True ).start()

    signal.signal( signal.SIGTERM, _stop )
    signal.signal( signal.SIGINT, _stop )
    logging.info( "listening on %s:%s; n8n at %s", settings.host, settings.port, settings.n8n_base )
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit( main())
