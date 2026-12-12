#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Outgoing -- the collected machine's side, run by its collector over SSH. Prints JSON.

    adw_machine_outgoing.py list                  what is waiting to be collected
    adw_machine_outgoing.py taken|refused --id I  the collector has it / will not take it
    adw_machine_outgoing.py deliver < reply.json  file a reply to something this machine asked

`deliver` is also run on a machine in another's `relay_from`, to hand it the answer to a passed-on todo.
"""
import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402
import json                                                              # noqa: E402

from agent_comms.models import Envelope                                  # noqa: E402
from machine_supervisor.errors import Refused                            # noqa: E402
from machine_supervisor.operations.collect import file_reply             # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="What this machine has waiting for its collector.")
    parser.add_argument("operation", choices=["list", "taken", "refused", "deliver"])
    parser.add_argument("--id", default="")
    args = parser.parse_args()
    adw_id, kit = start(f"outgoing {args.operation}", quiet=True)
    me = kit.catalog.me()
    data: dict = {}
    if args.operation == "list":
        waiting = kit.outgoing.waiting()
        data = {"envelopes": [json.loads(e.model_dump_json()) for e in waiting]}
        ok, line = True, f"{len(waiting)} waiting"
    elif args.operation in ("taken", "refused"):
        ok = kit.outgoing.done(args.id, taken=args.operation == "taken")
        line = f"{args.id[:80]} {args.operation}" if ok else f"nothing waiting named {args.id[:80]}"
        kit.log.line(f"outgoing: {line}")
    else:
        try:
            reply = Envelope.model_validate_json(sys.stdin.read())
            origin = kit.catalog.by_agent(reply.sender)
            if me.collected_by:
                sender = kit.catalog.get(me.collected_by).agent
            elif origin is not None and me.name in origin.relay_from:
                sender = origin.agent
            else:
                raise Refused(f"{me.name} takes no delivery from {reply.sender[:40]}")
            ok, line = True, file_reply(kit.boxes, sender, reply)
        except (ValueError, Refused) as error:
            ok, line = False, str(error)[:300]
        kit.log.line(f"outgoing: {line}")
    return finish(None, ok, line, data, adw_id, as_json=True, trace=kit.run_trace)


if __name__ == "__main__":
    sys.exit(main())
