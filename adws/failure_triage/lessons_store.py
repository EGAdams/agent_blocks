"""ILessonStore over LanceDB. The only module in failure_triage that imports lancedb or pyarrow.

The vectors come from agent_memory's HashingEmbedder (256 dims, lexical, no network and no model), the same
embedder the receptionists' memory uses by default, so a lesson is found by the words of the agent, operation and
error. The table holds the whole lesson as JSON beside the vector: LanceDB is the only read path.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Protocol

import lancedb
import pyarrow as pa

from .models import LessonHit, OperationalLesson

TABLE = "operational_lessons"


class IVectoriser( Protocol ):
    @property
    def dimensions( self ) -> int: ...

    def vector( self, text: str ) -> list[ float ]: ...


class HashingVectoriser:
    """agent_memory's HashingEmbedder, whose `embed` is a coroutine, as a plain call."""

    def __init__( self, dimensions: int = 256 ) -> None:
        from agent_memory.adapters.hashing_embedder import HashingEmbedder
        self._embedder = HashingEmbedder( dimensions )

    @property
    def dimensions( self ) -> int:
        return self._embedder.dimensions

    def vector( self, text: str ) -> list[ float ]:
        return asyncio.run( self._embedder.embed( text ))


def _quote( value: str ) -> str:
    return "'" + value.replace( "'", "''" ) + "'"


class LanceDBLessonStore:

    def __init__( self, uri: Path, vectoriser: IVectoriser, table: str = TABLE ) -> None:
        uri.mkdir( parents=True, exist_ok=True )
        self._vec = vectoriser
        self._db = lancedb.connect( str( uri ))
        schema = pa.schema([
            pa.field( "id", pa.string()),
            pa.field( "vector", pa.list_( pa.float32(), vectoriser.dimensions )),
            pa.field( "agent", pa.string()),
            pa.field( "state", pa.string()),
            pa.field( "updated", pa.float64()),
            pa.field( "text", pa.string()),
            pa.field( "record", pa.string()),
        ])
        try:
            self._table = self._db.open_table( table )
        except ( FileNotFoundError, ValueError ):          # not there yet; the error kind differs between versions
            self._table = None
        if self._table is not None:
            size = getattr( self._table.schema.field( "vector" ).type, "list_size", None )
            if size is not None and size != vectoriser.dimensions:
                raise ValueError( f"table { table } holds { size }-dim vectors, the embedder makes { vectoriser.dimensions }" )
        else:
            self._table = self._db.create_table( table, schema=schema )

    def get( self, lesson_id: str ) -> OperationalLesson | None:
        rows = self._table.search().where( f"id = { _quote( lesson_id )}" ).limit( 1 ).to_list()
        return OperationalLesson.model_validate_json( rows[ 0 ][ "record" ]) if rows else None

    def put( self, lesson: OperationalLesson ) -> None:
        self._table.delete( f"id = { _quote( lesson.id )}" )
        self._table.add([ self._row( lesson )])

    def search( self, query: str, agent: str = "", limit: int = 5 ) -> list[ LessonHit ]:
        where = f"agent = { _quote( agent )}" if agent else None
        if query.strip():
            builder = self._table.search( self._vec.vector( query ), vector_column_name="vector" )
            if where:
                builder = builder.where( where, prefilter=True )
            rows = builder.limit( limit ).to_list()
        else:                                    # no words: the newest lessons, optionally for one agent
            builder = self._table.search()
            if where:
                builder = builder.where( where )
            rows = sorted( builder.limit( 1000 ).to_list(), key=lambda r: -r[ "updated" ])[ :limit ]
        return [ LessonHit( lesson=OperationalLesson.model_validate_json( r[ "record" ]),
                            distance=float( r.get( "_distance", 0.0 ))) for r in rows ]

    def _row( self, lesson: OperationalLesson ) -> dict[ str, Any ]:
        text = lesson.text()
        return { "id": lesson.id, "vector": self._vec.vector( text ), "agent": lesson.agent, "state": lesson.state,
                 "updated": lesson.updated_at.timestamp(), "text": text,
                 "record": json.dumps( lesson.model_dump( mode="json" )) }
