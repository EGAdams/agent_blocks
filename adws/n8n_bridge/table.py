"""The fixed ADW table, and turning n8n's parameters into one ADW's argument list.

A request names a table row and gives values. It can't name a script, add a flag,
or point a path outside the inbox. Anything else is refused before a process starts.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .models import AdwSpec, ParamSpec

TABLE_PATH = Path( __file__ ).resolve().parent / "adw_table.json"


class RequestRefused( ValueError ):
    """A request the bridge will not run. The message is safe to show n8n."""


def load_table( path: Path = TABLE_PATH ) -> dict[ str, AdwSpec ]:
    raw = json.loads( path.read_text())
    return { key: AdwSpec.model_validate( row ) for key, row in raw.items() if not key.startswith( "_" )}


def expand( text: str ) -> str:
    return os.path.expanduser( text )


def build_argv( spec: AdwSpec, params: dict[ str, str | int ], inbox: Path ) -> list[ str ]:
    """The ADW's arguments after its prompt, in table order. Values only; never a flag from n8n."""
    unknown = sorted( set( params ) - set( spec.params ))
    if unknown:
        raise RequestRefused( f"unknown parameter(s) for { spec.name }: { ', '.join( unknown )}" )
    argv: list[ str ] = []
    for name, rule in spec.params.items():
        value = params.get( name, rule.default )
        if value is None or value == "":
            if rule.required:
                raise RequestRefused( f"{ name } is required" )
            continue
        checked = _checked( name, rule, value, inbox )
        # a block may begin with "-" (a bullet list): joined to its flag, argparse cannot take it for an option
        argv += [ f"{ rule.flag }={ checked }" ] if rule.kind == "block" else [ rule.flag, checked ]
    return argv


def _checked( name: str, rule: ParamSpec, value: str | int, inbox: Path ) -> str:
    text = str( value ).strip()
    if rule.kind == "int":
        if isinstance( value, bool ) or not text.lstrip( "-" ).isdigit():
            raise RequestRefused( f"{ name } must be a whole number" )
    if rule.choices and text not in rule.choices:
        raise RequestRefused( f"{ name } must be one of: { ', '.join( c or '(blank)' for c in rule.choices )}" )
    if rule.kind == "text":
        if len( text ) > rule.max_length or any( ord( c ) < 32 for c in text ) or text.startswith( "-" ):
            raise RequestRefused( f"{ name } must be plain text of at most { rule.max_length } characters" )
    if rule.kind == "block":
        if len( text ) > rule.max_length or any( ord( c ) < 32 and c not in "\n\r\t" for c in text ):
            raise RequestRefused( f"{ name } must be text of at most { rule.max_length } characters, without control characters" )
    if rule.kind == "path":
        return str( inbox_file( text, inbox ))
    return text


def inbox_file( text: str, inbox: Path ) -> Path:
    """An existing regular file inside the inbox, links resolved. A relative name is taken inside the inbox."""
    root = inbox.resolve()
    candidate = Path( text ) if os.path.isabs( text ) else root / text
    try:
        resolved = candidate.resolve( strict=True )
    except OSError:
        raise RequestRefused( "the document is not in the n8n inbox" ) from None
    if root not in resolved.parents or not resolved.is_file():
        raise RequestRefused( "the document is not in the n8n inbox" )
    return resolved


def content_sha256( spec: AdwSpec, argv: list[ str ]) -> str:
    """The hash of the content parameter's file: two runs of the same file are the same work."""
    if spec.content_param is None:
        return ""
    flag = spec.params[ spec.content_param ].flag
    path = Path( argv[ argv.index( flag ) + 1 ])
    digest = hashlib.sha256()
    with path.open( "rb" ) as handle:
        for block in iter( lambda: handle.read( 1 << 20 ), b"" ):
            digest.update( block )
    return digest.hexdigest()
