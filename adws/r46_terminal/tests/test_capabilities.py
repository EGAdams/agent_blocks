"""Capability grammar, ZIP extraction, view controls, job paging and desktop planning. Offline.

    cd adws && ../lancedb_memory/.venv/bin/python -m pytest -q r46_terminal/tests
"""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from r46_terminal.commands import Refused, RootedPaths, default_registry
from r46_terminal.desktop import DesktopPlanner, DesktopRequest
from r46_terminal.jobs import JobFiles, MAX_PAGE_CHARS
from r46_terminal.view import ViewRequest, default_controls, read_state

EXTRACT = Path( __file__ ).resolve().parents[ 1 ] / "zip_extract.py"


class Base( unittest.TestCase ):
    def setUp( self ) -> None:
        self.tmp = Path( tempfile.mkdtemp() ).resolve()
        self.root = self.tmp / "home"
        ( self.root / "docs" ).mkdir( parents=True )
        ( self.root / ".ssh" ).mkdir()
        ( self.root / ".ssh/id_rsa" ).write_text( "secret" )
        ( self.root / "AppData/Local" ).mkdir( parents=True )
        ( self.root / "docs/notes.txt" ).write_text( "alpha\nbeta\n" )
        ( self.root / "docs/client_token.txt" ).write_text( "secret" )
        ( self.root / "docs/server.pem" ).write_text( "secret" )
        self.paths = RootedPaths( [ self.root ] )
        self.cwd = self.root / "docs"
        self.reg = default_registry()

    def plan( self, line: str ):
        return self.reg.plan( line, self.cwd, self.paths )

    def refused( self, *lines: str ) -> None:
        for line in lines:
            with self.assertRaises( Refused, msg=line ):
                self.plan( line )


class ReadingTests( Base ):
    def test_readers( self ) -> None:
        for line in ( "cat notes.txt", "less notes.txt", "head -n 5 notes.txt", "tail -20 notes.txt", "stat notes.txt",
                      "file notes.txt", "wc -l notes.txt", "sha256sum notes.txt" ):
            argv = self.plan( line ).argv
            self.assertEqual( argv[ -1 ], str( self.cwd / "notes.txt" ), line )
            self.assertIn( "--", argv, line )

    def test_secrets_and_hidden_refused( self ) -> None:
        self.refused( "cat client_token.txt", "head server.pem", "cat ../.ssh/id_rsa", "sha256sum ../.ssh/id_rsa",
                      "cat ../AppData/Local", "cat /etc/passwd", "tail -n 999999 notes.txt", "cat" )

    def test_listing_names_is_allowed_where_reading_is_not( self ) -> None:
        self.assertEqual( self.plan( "ls -la ../.ssh" ).argv[ -1 ], str( self.root / ".ssh" ) )
        self.plan( "stat client_token.txt" )

    def test_grep_recursive_skips_private( self ) -> None:
        argv = self.plan( "grep -rin beta ." ).argv
        self.assertIn( "--exclude-dir=.?*", argv )
        self.assertIn( "--exclude-dir=AppData", argv )
        self.assertTrue( any( a.startswith( "--exclude=*token*" ) for a in argv ) )
        self.assertIn( "--regexp=beta", argv )
        self.refused( "grep beta", "grep -r beta ../.ssh", "grep beta client_token.txt", "grep -P x notes.txt" )

    def test_rg_skips_private( self ) -> None:
        argv = self.plan( "rg -i beta" ).argv
        self.assertIn( "--no-config", argv )
        self.assertIn( "--glob=!.*", argv )
        self.assertIn( "--glob=!AppData", argv )
        self.refused( "rg -g .ssh/* x", "rg --pre cat x", "rg -L x" )


class WritingTests( Base ):
    def test_mkdir_cp_mv_never_overwrite( self ) -> None:
        self.assertEqual( self.plan( "mkdir -p new/deeper" ).argv[ -1 ], str( self.cwd / "new/deeper" ) )
        cp = self.plan( "cp notes.txt copy.txt" ).argv
        self.assertIn( "--update=none", cp )
        ( self.cwd / "sub" ).mkdir()
        mv = self.plan( "mv notes.txt sub" ).argv
        self.assertIn( "--update=none", mv )

    def test_existing_destination_is_named_not_skipped( self ) -> None:
        ( self.cwd / "copy.txt" ).write_text( "mine" )
        ( self.cwd / "sub" ).mkdir()
        ( self.cwd / "sub/notes.txt" ).write_text( "mine" )
        self.refused( "cp notes.txt copy.txt", "mv notes.txt sub", "cp notes.txt copy.txt sub2" )

    def test_writes_refused( self ) -> None:
        self.refused( "mkdir ../.ssh/x", "cp client_token.txt x", "cp notes.txt ../.ssh", "mv notes.txt /tmp",
                      "mv ../.ssh/id_rsa .", "cp -f notes.txt x", "mkdir /etc/x", "mv .. x", "cp notes.txt" )

    def test_rm_is_not_a_command( self ) -> None:
        self.assertIsNone( self.plan( "rm notes.txt" ) )

    def test_unzip_runs_the_safe_extractor( self ) -> None:
        with zipfile.ZipFile( self.cwd / "pack.zip", "w" ) as z:
            z.writestr( "a.txt", "a" )
        self.assertEqual( self.plan( "unzip -l pack.zip" ).argv[ :2 ], [ "/usr/bin/unzip", "-l" ] )
        argv = self.plan( "unzip pack.zip -d out" ).argv
        self.assertEqual( argv[ -2: ], [ str( self.cwd / "pack.zip" ), str( self.cwd / "out" ) ] )
        self.assertTrue( argv[ -3 ].endswith( "zip_extract.py" ) )
        self.assertEqual( self.plan( "unzip pack.zip" ).argv[ -1 ], str( self.cwd / "pack" ) )
        self.refused( "unzip pack.zip -d ../.ssh", "unzip -o pack.zip" )


class ZipExtractTests( unittest.TestCase ):
    def setUp( self ) -> None:
        self.tmp = Path( tempfile.mkdtemp() ).resolve()

    def extract( self, archive: Path, dest: Path ) -> subprocess.CompletedProcess:
        return subprocess.run( [ sys.executable, "-I", str( EXTRACT ), str( archive ), str( dest ) ],
                               capture_output=True, text=True )

    def test_slip_and_symlink_skipped_existing_kept( self ) -> None:
        archive = self.tmp / "bad.zip"
        with zipfile.ZipFile( archive, "w" ) as z:
            z.writestr( "ok/a.txt", "fresh" )
            z.writestr( "../escape.txt", "x" )
            z.writestr( "/abs.txt", "x" )
            link = zipfile.ZipInfo( "link" )
            link.external_attr = ( 0o120777 << 16 )
            z.writestr( link, "/etc/passwd" )
            z.writestr( "keep.txt", "new" )
        dest = self.tmp / "out"
        dest.mkdir()
        ( dest / "keep.txt" ).write_text( "old" )
        result = self.extract( archive, dest )
        self.assertEqual( result.returncode, 1, result.stdout + result.stderr )
        self.assertEqual( ( dest / "ok/a.txt" ).read_text(), "fresh" )
        self.assertEqual( ( dest / "keep.txt" ).read_text(), "old" )
        self.assertFalse( ( self.tmp / "escape.txt" ).exists() )
        self.assertFalse( ( dest / "link" ).exists() or ( dest / "link" ).is_symlink() )

    def test_clean_archive_exit_zero( self ) -> None:
        archive = self.tmp / "good.zip"
        with zipfile.ZipFile( archive, "w" ) as z:
            z.writestr( "x/y.txt", "y" )
        self.assertEqual( self.extract( archive, self.tmp / "o" ).returncode, 0 )
        self.assertEqual( ( self.tmp / "o/x/y.txt" ).read_text(), "y" )


class FakeTmux:
    """Enough of tmux copy-mode for the controls: a 100-line history and a 10-line pane."""

    def __init__( self ) -> None:
        self.mode, self.position, self.calls = False, 0, []

    def __call__( self, *args: str ) -> str:
        self.calls.append( args )
        if args[ 0 ] == "display-message":
            fmt = args[ -1 ]
            if fmt == "#{pane_in_mode}":
                return "1\n" if self.mode else "0\n"
            return f"t_job\t%1\t{int( self.mode )}\t{self.position}\t100\t10\n"
        if args[ 0 ] == "copy-mode":
            self.mode = True
        if args[ 0 ] == "send-keys" and "-X" in args:
            motion, n = args[ -1 ], int( args[ args.index( "-N" ) + 1 ] ) if "-N" in args else 1
            step = { "scroll-up": 1, "scroll-down": -1, "page-up": 10, "page-down": -10 }.get( motion )
            if step:
                self.position = max( 0, min( 100, self.position + step * n ) )
            elif motion == "history-top":
                self.position = 100
            elif motion == "history-bottom":
                self.position = 0
            elif motion == "cancel":
                self.mode, self.position = False, 0
        if args[ 0 ] == "capture-pane":
            return "line\n" * 10
        return ""


class ViewTests( unittest.TestCase ):
    def apply( self, tmux: FakeTmux, control: str, count: int = 1, text: str = "" ):
        default_controls().get( control ).apply( tmux, "%1", ViewRequest( control=control, count=count, text=text ) )
        return read_state( tmux, "%1" )

    def test_scroll_page_top_exit( self ) -> None:
        tmux = FakeTmux()
        self.assertEqual( self.apply( tmux, "scroll_up", 5 ).scroll_position, 5 )
        self.assertEqual( self.apply( tmux, "page_up", 2 ).scroll_position, 25 )
        state = self.apply( tmux, "top" )
        self.assertTrue( state.at_top and state.in_scrollback )
        state = self.apply( tmux, "exit_scrollback" )
        self.assertFalse( state.in_scrollback )
        self.assertTrue( state.at_bottom )

    def test_limits_and_unknown( self ) -> None:
        with self.assertRaises( Refused ):
            self.apply( FakeTmux(), "page_up", 0 )
        with self.assertRaises( Refused ):
            self.apply( FakeTmux(), "search" )
        with self.assertRaises( Refused ):
            default_controls().get( "kill-server" )

    def test_search_is_literal_text( self ) -> None:
        tmux = FakeTmux()
        self.apply( tmux, "search", text="solicitation" )
        self.assertIn( ( "send-keys", "-t", "%1", "-X", "search-backward-text", "solicitation" ), tmux.calls )


class JobPagingTests( unittest.TestCase ):
    def test_pages_cover_every_line( self ) -> None:
        root = Path( tempfile.mkdtemp() )
        ( root / "t_x" ).mkdir()
        ( root / "t_x/meta.json" ).write_text( "{}" )
        ( root / "t_x/stdout" ).write_text( "".join( f"{n}\n" for n in range( 1, 1001 ) ) )
        ( root / "t_x/exit" ).write_text( "0\n" )
        files = JobFiles( root )
        first = files.page( "t_x", "stdout", 1, 300 )
        last = files.page( "t_x", "stdout", 4, 300 )
        self.assertEqual( ( first.pages, first.total_lines, first.has_more ), ( 4, 1000, True ) )
        self.assertEqual( last.text.splitlines()[ -1 ], "1000" )
        self.assertFalse( last.has_more )
        self.assertEqual( files.exit_status( "t_x" ), 0 )
        with self.assertRaises( Refused ):
            files.page( "t_x", "stdout", 1, 5000 )

    def test_long_lines_say_page_cut( self ) -> None:
        root = Path( tempfile.mkdtemp() )
        ( root / "t_y" ).mkdir()
        ( root / "t_y/stdout" ).write_text( "x" * ( MAX_PAGE_CHARS + 10 ) )
        self.assertTrue( JobFiles( root ).page( "t_y" ).page_cut )


class FakeWindows:
    def windows_path( self, path: Path ) -> str:
        return "C:\\" + path.name


class DesktopTests( Base ):
    def planner( self ) -> DesktopPlanner:
        return DesktopPlanner( self.paths, FakeWindows(), self.cwd )

    def plan_desktop( self, **fields ):
        return self.planner().plan( DesktopRequest( **fields ), "screen-x" )

    def test_allowed( self ) -> None:
        self.assertEqual( self.plan_desktop( op="explorer", path="." )[ "path" ], str( self.cwd ) )
        self.assertEqual( self.plan_desktop( op="open", path="notes.txt" )[ "op" ], "open" )
        self.assertEqual( self.plan_desktop( op="page_down", target="Notepad", count=3 )[ "keys" ], "{PGDN}" )
        self.assertEqual( self.plan_desktop( op="launch", app="Notepad" )[ "program" ], "notepad.exe" )
        self.assertEqual( self.plan_desktop( op="screenshot" ), { "op": "screenshot", "name": "screen-x" } )

    def test_refused( self ) -> None:
        ( self.cwd / "run.bat" ).write_text( "x" )
        for fields in ( { "op": "open", "path": "run.bat" }, { "op": "open", "path": "client_token.txt" },
                        { "op": "explorer", "path": "/etc" }, { "op": "launch", "app": "cmd" },
                        { "op": "open_url", "url": "file:///C:/x" }, { "op": "close" },
                        { "op": "focus", "target": "x; Stop-Computer" }, { "op": "page_up", "count": 99 },
                        { "op": "shutdown" } ):
            with self.assertRaises( Refused, msg=str( fields ) ):
                self.plan_desktop( **fields )


if __name__ == "__main__":
    unittest.main()
