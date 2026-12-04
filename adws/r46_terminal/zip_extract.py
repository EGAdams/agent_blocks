"""Extract one ZIP archive into one directory, safely. Run by the R46 terminal as `python3 -I zip_extract.py ARCHIVE DIR`.

Standard library only, so it runs under the system interpreter in the visible tmux window.

What it refuses or skips, and says so on stderr:
- a member whose path is absolute or climbs out of DIR (`../`), after normalising;
- symbolic links and anything that is not a plain file or directory;
- encrypted members (this terminal never asks for a password);
- an existing file: it is kept and the member is skipped, never overwritten;
- an archive of more than MAX_MEMBERS members or MAX_BYTES uncompressed, refused before anything is written.

Exit status: 0 everything extracted, 1 some members skipped, 2 refused before writing.
"""
from __future__ import annotations

import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath

MAX_MEMBERS = 10_000
MAX_BYTES = 4 * 1024 ** 3
CHUNK = 1024 * 1024


def safe_target( root: Path, name: str ) -> Path | None:
    pure = PurePosixPath( name.replace( "\\", "/" ) )
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        return None
    target = ( root / Path( *pure.parts ) ).resolve()
    return target if target == root or root in target.parents else None


def main( archive: Path, root: Path ) -> int:
    with zipfile.ZipFile( archive ) as zf:
        members = zf.infolist()
        total = sum( m.file_size for m in members )
        if len( members ) > MAX_MEMBERS or total > MAX_BYTES:
            print( f"refused: {len( members )} members, {total} bytes uncompressed "
                   f"(limits {MAX_MEMBERS} members, {MAX_BYTES} bytes)", file=sys.stderr )
            return 2
        root.mkdir( parents=True, exist_ok=True )
        root = root.resolve()
        written = skipped = 0
        for member in members:
            mode = member.external_attr >> 16
            target = safe_target( root, member.filename )
            why = None
            if target is None:
                why = "path leaves the destination"
            elif member.flag_bits & 0x1:
                why = "encrypted"
            elif stat.S_IFMT( mode ) not in ( 0, stat.S_IFREG, stat.S_IFDIR ):    # 0: no type recorded (plain file)
                why = "not a plain file (link or device)"
            elif not member.is_dir() and target.exists():
                why = "already exists; kept"
            if why:
                print( f"skipped {member.filename}: {why}", file=sys.stderr )
                skipped += 1
                continue
            if member.is_dir():
                target.mkdir( parents=True, exist_ok=True )
                continue
            target.parent.mkdir( parents=True, exist_ok=True )
            with zf.open( member ) as source, target.open( "xb" ) as sink:
                while chunk := source.read( CHUNK ):
                    sink.write( chunk )
            written += 1
            print( target )
    print( f"extracted {written} files into {root}; skipped {skipped}", file=sys.stderr )
    return 1 if skipped else 0


if __name__ == "__main__":
    if len( sys.argv ) != 3:
        print( "usage: zip_extract.py ARCHIVE DIR", file=sys.stderr )
        sys.exit( 2 )
    try:
        sys.exit( main( Path( sys.argv[ 1 ] ), Path( sys.argv[ 2 ] ) ) )
    except ( zipfile.BadZipFile, OSError ) as exc:
        print( f"refused: {exc}", file=sys.stderr )
        sys.exit( 2 )
