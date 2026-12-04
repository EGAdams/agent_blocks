import tempfile
import unittest
from pathlib import Path

from r46_terminal.commands import Refused, RootedPaths, default_registry


class GrammarTests( unittest.TestCase ):
    def setUp( self ) -> None:
        self.tmp = Path( tempfile.mkdtemp() ).resolve()
        ( self.tmp / "a/b" ).mkdir( parents=True )
        ( self.tmp / "outside" ).mkdir()
        ( self.tmp / "a/link" ).symlink_to( "/etc" )
        self.paths = RootedPaths( [ self.tmp / "a", self.tmp / "other" ] )
        self.cwd = self.tmp / "a"
        self.reg = default_registry()

    def plan( self, line: str ):
        return self.reg.plan( line, self.cwd, self.paths )

    def test_tree_depth_dirs( self ) -> None:
        argv = self.plan( "tree -L 2 -d" ).argv
        self.assertEqual( argv[ 1: ], [ "-L", "2", "-d", "--", str( self.cwd ) ] )

    def test_tree_default_depth( self ) -> None:
        self.assertIn( "3", self.plan( "tree" ).argv )

    def test_ls_la_relative( self ) -> None:
        argv = self.plan( "ls -la b" ).argv
        self.assertEqual( argv[ 1: 3 ], [ "-l", "-a" ] )
        self.assertEqual( argv[ -1 ], str( self.cwd / "b" ) )

    def test_cd_sets_new_cwd( self ) -> None:
        self.assertEqual( self.plan( "cd b" ).new_cwd, str( self.cwd / "b" ) )

    def test_cd_file_refused( self ) -> None:
        ( self.cwd / "f" ).write_text( "x" )
        with self.assertRaises( Refused ):
            self.plan( "cd f" )

    def test_escape_refused( self ) -> None:
        for line in ( "ls ..", "cd /", "tree /etc", "ls link", "find /tmp -name x", "du ../outside" ):
            with self.assertRaises( Refused, msg=line ):
                self.plan( line )

    def test_find_readonly( self ) -> None:
        argv = self.plan( "find . -type d -name solicitation -maxdepth 4" ).argv
        self.assertEqual( argv[ 0 ], "/usr/bin/find" )
        self.assertLess( argv.index( "-maxdepth" ), argv.index( "-type" ) )
        self.assertEqual( argv[ -1 ], "-print" )
        for line in ( "find . -exec rm {} ;", "find . -delete", "find . -fprint x", "find . -type x",
                      "find . -name" ):
            with self.assertRaises( Refused, msg=line ):
                self.plan( line )

    def test_du_df( self ) -> None:
        self.assertIn( "--max-depth=1", self.plan( "du -h -d 1" ).argv )
        self.assertEqual( self.plan( "df -h" ).argv, [ "/usr/bin/df", "-h" ] )
        self.assertEqual( self.plan( "df -h /tmp" ).argv[ -1 ], "/tmp" )
        with self.assertRaises( Refused ):
            self.plan( "du -x" )
        with self.assertRaises( Refused ):
            self.plan( "tree -L 99" )

    def test_unknown_and_unparsable( self ) -> None:
        self.assertIsNone( self.plan( "hostname" ) )
        self.assertIsNone( self.plan( "rm -rf x" ) )
        with self.assertRaises( Refused ):
            self.plan( "ls 'unterminated" )

    def test_no_shell_metacharacters_are_interpreted( self ) -> None:
        argv = self.plan( "ls ; id $(x)" ).argv       # no shell: these are literal (nonexistent) file names
        self.assertIn( str( self.cwd / ";" ), argv )
        self.assertIn( str( self.cwd / "$(x)" ), argv )


if __name__ == "__main__":
    unittest.main()
