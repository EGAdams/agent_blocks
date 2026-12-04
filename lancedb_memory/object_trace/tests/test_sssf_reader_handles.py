"""The reader closes what it opens: a leak once used up the inspection service's file handles."""
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from object_trace.adapters.sssf_reader import SssfReader


def open_handles( path: Path ) -> int:
    """This process's handles on one file; a count of them all moves with whatever other tests left open."""
    found = 0
    for handle in Path( "/proc/self/fd" ).iterdir():
        try:
            found += os.readlink( handle ) == str( path.resolve())
        except OSError:                          # closed while we looked
            pass
    return found


class SssfReaderHandles( unittest.TestCase ):
    def test_repeated_reads_do_not_accumulate_open_files( self ):
        with tempfile.TemporaryDirectory() as folder:
            db = Path( folder ) / "sssf.db"
            setup = sqlite3.connect( db )
            setup.execute( "CREATE TABLE sessions ( adw_id TEXT, adw_name TEXT, started_at TEXT )" )
            setup.close()
            reader = SssfReader( db )
            kept = []
            original = reader._connect
            reader._connect = lambda: kept.append( original()) or kept[ -1 ]     # hold them, so GC cannot hide a leak
            for _ in range( 25 ):
                self.assertEqual( reader.status(), "readable" )
                reader.adw_names()
            self.assertEqual( open_handles( db ), 0 )


if __name__ == "__main__":
    unittest.main()
