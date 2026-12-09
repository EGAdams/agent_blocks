#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich", "lancedb>=0.40", "pyarrow"]
# ///
"""ADW Failure Lessons -- read the shared operational lessons before a similar task. Reads only.

    adw_failure_lessons.py lessons --query "notes list prompt"          the closest lessons, by their words
    adw_failure_lessons.py lessons --agent notes                        the newest lessons about one agent
    adw_failure_lessons.py lessons --agent notes --query "rejected"     both
    adw_failure_lessons.py lessons --cluster 3f2a9c                     one lesson in full (an id prefix of 4+)

The triage pass (adw_failure_triage.py) writes one lesson per failure cluster into LanceDB on SQMC: what failed and
where, the root cause, the corrective action, the verified outcome, and what to do before a similar task. Other
machines and agents read them through the protected `failure-triage` Bridge agent:
`{"triage": "lessons", "agent": "notes", "query": "..."}`. Read failure_triage/DESIGN.md.
"""
import argparse
import sys
from pathlib import Path
from typing import Any

_HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( _HERE ))

from failure_triage.adw import finish, new_id            # noqa: E402
from failure_triage.kit import build_lesson_store         # noqa: E402
from failure_triage.models import OperationalLesson       # noqa: E402

LIMIT_MAX = 20


def brief( lesson: OperationalLesson ) -> dict[ str, Any ]:
    return { "id": lesson.id, "agent": lesson.agent, "operation": lesson.operation, "state": lesson.state,
             "count": lesson.count, "last_seen": lesson.last_seen.isoformat(), "machines": lesson.machines,
             "error": lesson.error[ :240 ], "root_cause": lesson.root_cause, "corrective_action": lesson.corrective_action,
             "verified_outcome": lesson.verified_outcome, "lesson": lesson.lesson }


def main( argv: list[ str ] | None = None ) -> int:
    parser = argparse.ArgumentParser( description="Read the shared operational lessons." )
    parser.add_argument( "operation", choices=[ "lessons" ])
    parser.add_argument( "--query", default="" )
    parser.add_argument( "--agent", default="" )
    parser.add_argument( "--cluster", default="" )
    parser.add_argument( "--limit", type=int, default=5 )
    parser.add_argument( "--json", action="store_true" )
    parser.add_argument( "--json-out" )
    parser.add_argument( "--task-id" )               # the Bridge's own bookkeeping; not used here
    parser.add_argument( "--client" )
    args = parser.parse_args( argv )
    adw_id = new_id()
    try:
        store = build_lesson_store()
    except ( ImportError, OSError, ValueError ) as exc:
        return finish( args.json_out, False, f"FAILED: the lesson store could not be opened ({ type( exc ).__name__ })",
                       adw_id=adw_id, as_json=args.json )
    if args.cluster:
        key = args.cluster.strip()
        found = store.get( key )
        if found is None and len( key ) >= 4:
            close = [ h.lesson for h in store.search( "", limit=1000 ) if h.lesson.id.startswith( key )]
            found = close[ 0 ] if len( close ) == 1 else None
        if found is None:
            return finish( args.json_out, False, f"REFUSED: no single lesson matches { key!r}", adw_id=adw_id, as_json=args.json )
        line = f"{ found.agent } ({ found.state }): { found.lesson }"
        return finish( args.json_out, True, line, { "lesson": found.model_dump( mode="json" )}, adw_id, as_json=args.json )

    hits = store.search( args.query, args.agent, max( 1, min( LIMIT_MAX, args.limit )))
    about = " about " + args.agent if args.agent else ""
    if not hits:
        line = f"No lessons{ about } yet: nothing like this has failed since the lessons began."
    else:
        line = f"{ len( hits )} lesson(s){ about }. First: { hits[ 0 ].lesson.agent } ({ hits[ 0 ].lesson.state }): { hits[ 0 ].lesson.lesson }"
    return finish( args.json_out, True, line[ :1000 ], { "lessons": [ brief( h.lesson ) | { "distance": round( h.distance, 4 )}
                                                                        for h in hits ]}, adw_id, as_json=args.json )


if __name__ == "__main__":
    sys.exit( main())
