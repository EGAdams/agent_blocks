"""The reader closes what it opens: a leak once used up the inspection service's file handles."""
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from object_trace.adapters.sssf_reader import SssfReader


class SssfReaderHandles( unittest.TestCase ):
    def test_repeated_reads_do_not_accumulate_open_files( self ):
        with tempfile.TemporaryDirectory() as folder:
            db = Path( folder ) / "sssf.db"
            setup = sqlite3.connect( db )
            setup.execute( "CREATE TABLE sessions ( adw_id TEXT, adw_name TEXT, started_at TEXT )" )
            setup.close()
            reader = SssfReader( db )
            before = len( os.listdir( "/proc/self/fd" ))
            kept = []
            original = reader._connect
            reader._connect = lambda: kept.append( original()) or kept[ -1 ]     # hold them, so GC cannot hide a leak
            for _ in range( 25 ):
                self.assertEqual( reader.status(), "readable" )
                reader.adw_names()
            self.assertEqual( len( os.listdir( "/proc/self/fd" )), before )


if __name__ == "__main__":
    unittest.main()
