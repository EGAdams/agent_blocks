"""Brings the coding agents' copy of this repository up to the live checkout before a new write task.

Nobody's work is lost: a file an agent changed is kept as it is. When the live checkout changed that
same file too, it is reported as a conflict, and its old baseline stays, so
`agent_bridge/development/deploy.py` still refuses to copy it over the newer one.

The caller must hold the workspace's write lock.
"""
import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

from pydantic import BaseModel

from agent_comms.executors.jail import PRIVATE_NAME

LEFT_OUT = ( "lancedb_memory/lance_data/", "lancedb_memory/nexus/", "adws/adw_data/", ".claude/" )   # records, not code


class RefreshReport( BaseModel ):
    commit    : str
    updated   : list[ str ] = []
    conflicts : list[ str ] = []      # changed here and in the live checkout: left alone


class GitWorkspaceRefresher:
    def __init__( self, production: Path, baseline: Path, timeout_seconds: float = 120.0 ) -> None:
        self._production = Path( production )
        self._baseline   = Path( baseline )                       # {path: sha256}, shared with development/deploy.py
        self._commit     = self._baseline.with_suffix( ".commit" )
        self._timeout    = timeout_seconds

    def refresh( self, workdir: Path ) -> RefreshReport:
        commit = self._git( "rev-parse", "HEAD" ).decode().strip()
        if self._commit.is_file() and self._commit.read_text( encoding="utf-8" ).strip() == commit:
            return RefreshReport( commit=commit )
        report   = RefreshReport( commit=commit )
        baseline = json.loads( self._baseline.read_text( encoding="utf-8" )) if self._baseline.is_file() else {}
        source   = self._source( commit )
        for name in sorted( baseline.keys() | source.keys()):
            before, ( data, mode ) = baseline.get( name ), source.get( name, ( None, 0 ))
            wanted = _digest( data )
            target = Path( workdir ) / name
            if not _plain( target, Path( workdir )):              # an agent's symlink must never steer this write
                report.conflicts.append( name )
                continue
            here = _digest( target.read_bytes() if target.is_file() else None )
            if here != wanted:
                if here != before:
                    if before != wanted:
                        report.conflicts.append( name )
                    continue
                _put( target, data, mode )
                report.updated.append( name )
            if wanted is None:
                baseline.pop( name, None )
            else:
                baseline[ name ] = wanted
        _replace( self._baseline, json.dumps( baseline, indent=1, sort_keys=True ).encode(), 0o600 )
        _replace( self._commit, commit.encode(), 0o600 )
        return report

    def _source( self, commit: str ) -> dict[ str, tuple[ bytes, int ]]:
        out = {}
        with tarfile.open( fileobj=io.BytesIO( self._git( "archive", "--format=tar", commit ))) as archive:
            for member in archive:
                name = member.name
                if member.isfile() and not name.startswith( LEFT_OUT ) and not any( map( PRIVATE_NAME.search, Path( name ).parts )):
                    out[ name ] = ( archive.extractfile( member ).read(), 0o755 if member.mode & 0o100 else 0o644 )
        return out

    def _git( self, *args: str ) -> bytes:
        done = subprocess.run([ "git", "-C", str( self._production ), *args ], capture_output=True, timeout=self._timeout )
        if done.returncode != 0:
            raise RuntimeError( f"git { args[ 0 ]} failed: { done.stderr.decode( 'utf-8', 'replace' ).strip()[ :200 ]}" )
        return done.stdout


def _digest( data: bytes | None ) -> str | None:
    return None if data is None else hashlib.sha256( data ).hexdigest()


def _plain( target: Path, root: Path ) -> bool:
    """True when nothing between `root` and `target` is a symlink, and `target` is a file or absent."""
    for path in ( target, *target.parents ):
        if path == root:
            return not target.exists() or target.is_file()
        if path.is_symlink() or ( path != target and path.exists() and not path.is_dir()):
            return False
    return False


def _put( target: Path, data: bytes | None, mode: int ) -> None:
    if data is None:
        target.unlink( missing_ok=True )
        return
    _replace( target, data, mode )


def _replace( target: Path, data: bytes, mode: int ) -> None:
    target.parent.mkdir( parents=True, exist_ok=True )
    fd, tmp = tempfile.mkstemp( dir=target.parent, prefix=".tmp_" )
    with os.fdopen( fd, "wb" ) as handle:
        handle.write( data )
    os.chmod( tmp, mode )
    os.replace( tmp, target )
