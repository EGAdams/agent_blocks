"""Command Strategies for the R46 terminal ADW.

Each command is one class that turns a request's argument words into an argv, or refuses.
No shell ever sees the words: paths are resolved against the session's working directory,
must land inside an authorized root after symlinks are followed, and only listed flags pass.

Capabilities, not per-command approvals: a path is wanted to LIST (names), READ (contents) or WRITE
(create or move). Listing is open under the roots; reading and writing exclude hidden entries, AppData
and credential-looking names; writes never replace or delete anything that exists.
"""
from __future__ import annotations

import fnmatch
import shlex
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, Field

MAX_COMMAND_CHARS = 512
BIN = Path( "/usr/bin" )


class Plan( BaseModel ):
    """What a validated request will run: the argv, and the directory to leave the session in."""
    argv: list[ str ]
    display: str
    new_cwd: str | None = Field( default=None, description="set only by cd" )


class Refused( ValueError ):
    """A request outside the grammar. The message says what to change."""


class Purpose:
    """Why a path is wanted. Listing shows names; reading shows contents; writing creates or moves."""
    LIST = "list"
    READ = "read"
    WRITE = "write"


class IPathPolicy( Protocol ):
    def resolve( self, word: str, cwd: Path, purpose: str = Purpose.LIST ) -> Path: ...


#: Names whose contents are credentials or browser/OS state. Their names may be listed; their contents are never
#: read, copied, moved or written by this terminal, and recursive searches skip them.
SECRET_NAMES = ( "*token*", "*secret*", "*passw*", "*credential*", "*apikey*", "*api_key*", "key_*", "*_key",
                 "*_key.*", "*.key", "*.pem", "*.p12", "*.pfx", "*.kdbx", "id_rsa*", "id_ed25519*", "id_ecdsa*",
                 "*.env", "auth.json", "client_secret*", "cookies*", "login data*", "ntuser*" )
#: Folders whose contents are configuration and application state rather than EG's files.
PRIVATE_FOLDERS = ( "AppData", )


def sensitive_reason( path: Path, roots: list[ Path ] ) -> str | None:
    """Why a path's contents are off limits, or None. Judged on the part below its authorized root."""
    root = next( ( r for r in roots if path == r or r in path.parents ), None )
    parts = path.relative_to( root ).parts if root else path.parts
    for part in parts:
        if part.startswith( "." ):
            return f"{part} is a hidden (configuration) entry"
        if part in PRIVATE_FOLDERS:
            return f"{part} holds application state, not documents"
        if any( fnmatch.fnmatch( part.lower(), pattern ) for pattern in SECRET_NAMES ):
            return f"{part} looks like a credential"
    return None


class RootedPaths:
    """Resolve a word against cwd and require the real path to sit under an authorized root.

    Listing is allowed anywhere under a root. Reading contents and writing are refused for hidden entries,
    AppData and credential-looking names (`sensitive_reason`); a write may never target a root itself."""

    def __init__( self, roots: list[ Path ] ) -> None:
        self._roots = [ root.resolve() for root in roots ]

    @property
    def roots( self ) -> list[ Path ]:
        return list( self._roots )

    def resolve( self, word: str, cwd: Path, purpose: str = Purpose.LIST ) -> Path:
        if not word or "\x00" in word:
            raise Refused( "empty or invalid path" )
        candidate = Path( word ).expanduser() if word.startswith( "~" ) else Path( word )
        real = ( candidate if candidate.is_absolute() else cwd / candidate ).resolve()
        if not any( real == root or root in real.parents for root in self._roots ):
            roots = ", ".join( str( root ) for root in self._roots )
            raise Refused( f"path {real} is outside the authorized roots ({roots})" )
        if purpose in ( Purpose.READ, Purpose.WRITE ):
            reason = sensitive_reason( real, self._roots )
            if reason:
                raise Refused( f"{purpose} refused for {real}: {reason}" )
        if purpose == Purpose.WRITE and real in self._roots:
            raise Refused( f"{real} is an authorized root and cannot be the target of a write" )
        return real


class ICommand( Protocol ):
    name: str

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan: ...


def _int_in( word: str, low: int, high: int, what: str ) -> int:
    if not word.isdecimal() or not low <= int( word ) <= high:
        raise Refused( f"{what} must be a whole number from {low} to {high}" )
    return int( word )


def _split_flags( words: list[ str ], single: str, ) -> tuple[ list[ str ], list[ str ] ]:
    """Separate clustered single-letter flags (-la) from operands. Letters must be in `single`."""
    flags: list[ str ] = []
    rest: list[ str ] = []
    for word in words:
        if word.startswith( "-" ) and len( word ) > 1 and not word.startswith( "--" ):
            bad = [ ch for ch in word[ 1: ] if ch not in single ]
            if bad:
                raise Refused( f"flag -{bad[ 0 ]} is not supported (allowed: -{single})" )
            flags.extend( f"-{ch}" for ch in word[ 1: ] )
        else:
            rest.append( word )
    return flags, rest


def _operands( words: list[ str ], cwd: Path, paths: IPathPolicy, purpose: str = Purpose.LIST ) -> list[ str ]:
    for word in words:
        if word.startswith( "-" ):
            raise Refused( f"option {word} is not supported" )
    return [ str( paths.resolve( word, cwd, purpose ) ) for word in words ] or [ str( paths.resolve( str( cwd ), cwd, purpose ) ) ]


def _files( words: list[ str ], cwd: Path, paths: IPathPolicy, what: str ) -> list[ str ]:
    """Operands that must name existing readable files (a command with none would wait on the keyboard)."""
    if not words:
        raise Refused( f"{what} needs at least one file" )
    out = []
    for word in words:
        if word.startswith( "-" ):
            raise Refused( f"option {word} is not supported by {what}" )
        real = paths.resolve( word, cwd, Purpose.READ )
        if not real.exists():
            raise Refused( f"{real} does not exist" )
        out.append( str( real ) )
    return out


class Args:
    """A small flag grammar: clustered single letters, valued flags, and pass-through long flags.

    `valued` maps a flag (`-n`, `--include`) to a check that returns the value to pass on or raises Refused.
    Accepts `-n 5`, `-n5` and `--include=x`. Everything that is not a flag is an operand, in order."""

    def __init__( self, what: str, letters: str = "", valued: dict | None = None, longs: set[ str ] | None = None,
                  aliases: dict[ str, str ] | None = None ) -> None:
        self._what, self._letters = what, letters
        self._valued = valued or {}
        self._longs = longs or set()
        self._aliases = aliases or {}

    def parse( self, words: list[ str ] ) -> tuple[ list[ str ], list[ tuple[ str, str ] ], list[ str ] ]:
        flags: list[ str ] = []
        values: list[ tuple[ str, str ] ] = []
        operands: list[ str ] = []
        index = 0
        while index < len( words ):
            word = self._aliases.get( words[ index ], words[ index ] )
            index += 1
            if word == "--":
                operands += words[ index: ]
                break
            if word.startswith( "--" ):
                name, eq, value = word.partition( "=" )
                if name in self._valued:
                    if not eq:
                        if index >= len( words ):
                            raise Refused( f"{name} needs a value" )
                        value, index = words[ index ], index + 1
                    values.append( ( name, self._valued[ name ]( value ) ) )
                elif word in self._longs:
                    flags.append( word )
                else:
                    raise Refused( f"{self._what} option {word} is not supported ({self.usage()})" )
            elif word.startswith( "-" ) and len( word ) > 1:
                head = word[ :2 ]
                if head in self._valued:
                    value = word[ 2: ]
                    if not value:
                        if index >= len( words ):
                            raise Refused( f"{head} needs a value" )
                        value, index = words[ index ], index + 1
                    values.append( ( head, self._valued[ head ]( value ) ) )
                    continue
                for ch in word[ 1: ]:
                    if ch not in self._letters:
                        raise Refused( f"{self._what} flag -{ch} is not supported ({self.usage()})" )
                    flags.append( f"-{ch}" )
            else:
                operands.append( word )
        return flags, values, operands

    def usage( self ) -> str:
        parts = [ f"-{self._letters}" ] if self._letters else []
        parts += [ f"{flag} V" for flag in self._valued ] + sorted( self._longs )
        return "allowed: " + ", ".join( parts ) if parts else "no options"


def number( low: int, high: int, what: str ):
    return lambda word: str( _int_in( word, low, high, what ) )


def text( limit: int, what: str, slash: bool = True ):
    def check( word: str ) -> str:
        if not word or len( word ) > limit or "\x00" in word or ( not slash and "/" in word ):
            raise Refused( f"{what} must be 1 to {limit} characters" + ( "" if slash else " with no slash" ) )
        return word
    return check


def _pairs( values: list[ tuple[ str, str ] ] ) -> list[ str ]:
    out: list[ str ] = []
    for flag, value in values:
        out += [ f"{flag}={value}" ] if flag.startswith( "--" ) else [ flag, value ]
    return out


def _legacy_count( words: list[ str ] ) -> list[ str ]:
    """`head -20` is `head -n 20`."""
    return [ f"-n{word[ 1: ]}" if word[ :1 ] == "-" and word[ 1: ].isdecimal() else word for word in words ]


class Pwd:
    name = "pwd"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        if words:
            raise Refused( "pwd takes no arguments" )
        return Plan( argv=[ str( BIN / "printf" ), "%s\\n", str( cwd ) ], display="pwd" )


class Cd:
    name = "cd"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        if len( words ) > 1:
            raise Refused( "cd takes one path" )
        target = paths.resolve( words[ 0 ] if words else "~", cwd )
        if not target.is_dir():
            raise Refused( f"{target} is not a directory" )
        return Plan( argv=[ str( BIN / "printf" ), "%s\\n", str( target ) ], display="cd " + str( target ),
                     new_cwd=str( target ) )


class Ls:
    name = "ls"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, rest = _split_flags( words, "laAhdtSr1F" )
        return Plan( argv=[ str( BIN / "ls" ), *flags, "--quoting-style=escape", "--", *_operands( rest, cwd, paths ) ],
                     display="ls" )


class Tree:
    name = "tree"
    VALUE_FLAGS = { "-L": "depth", "-I": "pattern" }

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        argv = [ str( BIN / "tree" ) ]
        operands: list[ str ] = []
        index = 0
        while index < len( words ):
            word = words[ index ]
            if word == "-L" or word == "-I":
                if index + 1 >= len( words ):
                    raise Refused( f"{word} needs a value" )
                value = words[ index + 1 ]
                if word == "-L":
                    argv += [ "-L", str( _int_in( value, 1, 8, "tree depth -L" ) ) ]
                else:
                    if "/" in value or len( value ) > 64:
                        raise Refused( "-I takes a short name pattern with no slash" )
                    argv += [ "-I", value ]
                index += 2
                continue
            if word.startswith( "-L" ) and word[ 2: ].isdecimal():
                argv += [ "-L", str( _int_in( word[ 2: ], 1, 8, "tree depth -L" ) ) ]
            elif word in { "-d", "-a", "-h", "-F", "--dirsfirst" }:
                argv.append( word )
            elif word.startswith( "-" ) and not word.startswith( "--" ) and len( word ) > 2 \
                    and all( ch in "daFh" for ch in word[ 1: ] ):
                argv += [ f"-{ch}" for ch in word[ 1: ] ]
            elif word.startswith( "-" ):
                raise Refused( f"tree option {word} is not supported (-L N, -d, -a, -h, -F, -I pattern, --dirsfirst)" )
            else:
                operands.append( word )
            index += 1
        if "-L" not in argv:
            argv += [ "-L", "3" ]                      # an unbounded tree of a drive is not a useful answer
        return Plan( argv=[ *argv, "--", *_operands( operands, cwd, paths ) ], display="tree" )


class Du:
    name = "du"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        argv = [ str( BIN / "du" ) ]
        operands: list[ str ] = []
        index = 0
        while index < len( words ):
            word = words[ index ]
            if word in { "-d", "--max-depth" }:
                if index + 1 >= len( words ):
                    raise Refused( f"{word} needs a value" )
                argv.append( f"--max-depth={_int_in( words[ index + 1 ], 0, 8, 'du depth' )}" )
                index += 2
                continue
            if word.startswith( "--max-depth=" ):
                argv.append( f"--max-depth={_int_in( word.split( '=', 1 )[ 1 ], 0, 8, 'du depth' )}" )
            elif word in { "--summarize", "--human-readable", "--total" }:
                argv.append( word )
            elif word.startswith( "-" ) and not word.startswith( "--" ):
                flags, _ = _split_flags( [ word ], "hsc" )
                argv += flags
            elif word.startswith( "-" ):
                raise Refused( f"du option {word} is not supported (-h, -s, -c, -d N)" )
            else:
                operands.append( word )
            index += 1
        return Plan( argv=[ *argv, "--", *_operands( operands, cwd, paths ) ], display="du" )


class AnyExistingPath:
    """df reports a filesystem's capacity, never contents, so any existing path may name the filesystem."""

    def resolve( self, word: str, cwd: Path ) -> Path:
        real = ( Path( word ) if Path( word ).is_absolute() else cwd / word ).resolve()
        if not real.exists():
            raise Refused( f"{real} does not exist" )
        return real


class Df:
    name = "df"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, rest = _split_flags( words, "hTi" )
        targets = [ str( AnyExistingPath().resolve( word, cwd ) ) for word in rest ]
        return Plan( argv=[ str( BIN / "df" ), *flags, "--", *targets ] if targets else [ str( BIN / "df" ), *flags ],
                     display="df" )


class Find:
    """Read-only find. Only these tests are accepted; -exec, -delete, -fprint and friends never are."""
    name = "find"
    TYPES = { "f", "d", "l" }

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        starts: list[ str ] = []
        index = 0
        while index < len( words ) and not words[ index ].startswith( "-" ):
            starts.append( str( paths.resolve( words[ index ], cwd ) ) )
            index += 1
        expression: list[ str ] = []
        while index < len( words ):
            word = words[ index ]
            if word in { "-name", "-iname", "-path", "-ipath" } and index + 1 < len( words ):
                if len( words[ index + 1 ] ) > 128:
                    raise Refused( "pattern too long" )
                expression += [ word, words[ index + 1 ] ]
            elif word == "-type" and index + 1 < len( words ) and words[ index + 1 ] in self.TYPES:
                expression += [ word, words[ index + 1 ] ]
            elif word in { "-maxdepth", "-mindepth" } and index + 1 < len( words ):
                expression += [ word, str( _int_in( words[ index + 1 ], 0, 12, word ) ) ]
            else:
                raise Refused( f"find expression {word} is not supported "
                               "(-name P, -iname P, -path P, -ipath P, -type f|d|l, -maxdepth N, -mindepth N)" )
            index += 2
        # global options must precede tests; maxdepth/mindepth first avoids a find warning
        ordered = [ item for pair in zip( expression[ ::2 ], expression[ 1::2 ] ) if pair[ 0 ] in { "-maxdepth", "-mindepth" }
                    for item in pair ]
        ordered += [ item for pair in zip( expression[ ::2 ], expression[ 1::2 ] ) if pair[ 0 ] not in { "-maxdepth", "-mindepth" }
                     for item in pair ]
        return Plan( argv=[ str( BIN / "find" ), *( starts or [ str( cwd ) ] ), *ordered, "-print" ], display="find" )


class Cat:
    """cat and less. Both return the file's text; less pages it through `read` pages and the scroll controls."""

    def __init__( self, name: str ) -> None:
        self.name = name

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, _, rest = Args( self.name, "nN" ).parse( words )
        numbered = [ "-n" ] if flags else []
        return Plan( argv=[ str( BIN / "cat" ), *numbered, "--", *_files( rest, cwd, paths, self.name ) ], display=self.name )


class HeadTail:
    def __init__( self, name: str ) -> None:
        self.name = name

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        grammar = Args( self.name, "qv", { "-n": number( 0, 100000, f"{self.name} -n" ),
                                           "-c": number( 1, 10_000_000, f"{self.name} -c" ) },
                        aliases={ "--lines": "-n", "--bytes": "-c" } )
        flags, values, rest = grammar.parse( _legacy_count( words ) )
        return Plan( argv=[ str( BIN / self.name ), *flags, *_pairs( values ), "--", *_files( rest, cwd, paths, self.name ) ],
                     display=self.name )


class FileReader:
    """wc, file and sha256sum: read whole files, print a short answer about each."""

    def __init__( self, name: str, letters: str ) -> None:
        self.name, self._letters = name, letters

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, _, rest = Args( self.name, self._letters ).parse( words )
        return Plan( argv=[ str( BIN / self.name ), *flags, "--", *_files( rest, cwd, paths, self.name ) ], display=self.name )


class Stat:
    """Metadata only, so any listable path may be named."""
    name = "stat"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, _, rest = Args( "stat", "Lt" ).parse( words )
        if not rest:
            raise Refused( "stat needs at least one path" )
        return Plan( argv=[ str( BIN / "stat" ), *flags, "--", *_operands( rest, cwd, paths ) ], display="stat" )


#: Patterns every recursive search skips, so a search of a whole folder never reads a credential's contents.
SEARCH_SKIPS = [ ".?*", *PRIVATE_FOLDERS ]


class Grep:
    """grep, read-only. Recursion (-r) skips hidden folders, AppData and credential-looking files; -R (which follows
    symlinks out of the roots) is not offered. With no file and no -r grep would wait on the keyboard: refused."""
    name = "grep"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        grammar = Args( "grep", "inclLwxvrEFHhos", {
            "-e": text( 256, "grep pattern" ), "-m": number( 1, 100000, "grep -m" ),
            "-A": number( 0, 50, "grep -A" ), "-B": number( 0, 50, "grep -B" ), "-C": number( 0, 50, "grep -C" ),
            "--include": text( 64, "--include glob", slash=False ), "--exclude": text( 64, "--exclude glob", slash=False ) },
            aliases={ "--recursive": "-r", "--ignore-case": "-i", "--line-number": "-n", "--count": "-c",
                      "--files-with-matches": "-l", "--word-regexp": "-w", "--invert-match": "-v" } )
        flags, values, rest = grammar.parse( words )
        patterns = [ value for flag, value in values if flag == "-e" ]
        if not patterns:
            if not rest:
                raise Refused( "grep needs a pattern" )
            patterns, rest = [ text( 256, "grep pattern" )( rest[ 0 ] ) ], rest[ 1: ]
        recursive = "-r" in flags
        if recursive:
            targets = _operands( rest, cwd, paths, Purpose.READ )
            skips = [ f"--exclude-dir={name}" for name in SEARCH_SKIPS ]
            skips += [ "--exclude=.?*" ] + [ f"--exclude={pattern}" for pattern in SECRET_NAMES ]
        else:
            targets, skips = _files( rest, cwd, paths, "grep" ), []
        others = [ item for flag, value in values if flag != "-e" for item in _pairs( [ ( flag, value ) ] ) ]
        return Plan( argv=[ str( BIN / "grep" ), *flags, *others, *skips, *[ f"--regexp={p}" for p in patterns ],
                            "--", *targets ], display="grep" )


class Rg:
    """ripgrep, read-only. Hidden entries are never searched (--hidden, -u and --no-ignore are not offered) and
    the skip globs are placed last, where ripgrep gives them precedence over anything the request adds."""
    name = "rg"

    @staticmethod
    def _glob( word: str ) -> str:
        word = text( 64, "rg glob" )( word )
        if any( part.lstrip( "!" ).startswith( "." ) for part in word.split( "/" ) ):
            raise Refused( "rg globs may not name hidden entries" )
        return word

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        grammar = Args( "rg", "inclwxvFS", {
            "-e": text( 256, "rg pattern" ), "-g": self._glob, "-t": text( 20, "rg type", slash=False ),
            "-m": number( 1, 100000, "rg -m" ), "-A": number( 0, 50, "rg -A" ), "-B": number( 0, 50, "rg -B" ),
            "-C": number( 0, 50, "rg -C" ), "--max-depth": number( 0, 32, "rg --max-depth" ) },
            longs={ "--files", "--count-matches", "--no-heading", "--heading" },
            aliases={ "--glob": "-g", "--type": "-t", "--ignore-case": "-i", "--line-number": "-n",
                      "--files-with-matches": "-l", "--count": "-c", "--fixed-strings": "-F" } )
        flags, values, rest = grammar.parse( words )
        patterns = [ value for flag, value in values if flag == "-e" ]
        if not patterns and "--files" not in flags:
            if not rest:
                raise Refused( "rg needs a pattern (or --files)" )
            patterns, rest = [ text( 256, "rg pattern" )( rest[ 0 ] ) ], rest[ 1: ]
        targets = _operands( rest, cwd, paths, Purpose.READ )
        others = [ item for flag, value in values if flag != "-e" for item in _pairs( [ ( flag, value ) ] ) ]
        skips = [ f"--glob=!{name}" for name in [ ".*", *PRIVATE_FOLDERS, *SECRET_NAMES ] ]
        return Plan( argv=[ str( BIN / "rg" ), "--no-config", "--color=never", *flags, *others, *skips,
                            *[ f"--regexp={p}" for p in patterns ], "--", *targets ], display="rg" )


class Mkdir:
    name = "mkdir"

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        flags, _, rest = Args( "mkdir", "pv", aliases={ "--parents": "-p", "--verbose": "-v" } ).parse( words )
        if not rest:
            raise Refused( "mkdir needs a directory name" )
        targets = [ str( paths.resolve( word, cwd, Purpose.WRITE ) ) for word in rest ]
        return Plan( argv=[ str( BIN / "mkdir" ), *flags, "--", *targets ], display="mkdir" )


class CopyMove:
    """cp and mv that never replace an existing file (--update=none is always added; -f is not offered), so
    nothing already on disk can be lost. Sources and destination obey the write policy (no hidden entries,
    AppData or credentials); cp's sources only need to be readable."""

    def __init__( self, name: str ) -> None:
        self.name = name

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        letters = "rRpv" if self.name == "cp" else "v"
        flags, _, rest = Args( self.name, letters, aliases={ "--recursive": "-r", "--verbose": "-v" } ).parse( words )
        if len( rest ) < 2:
            raise Refused( f"{self.name} needs a source and a destination" )
        source_purpose = Purpose.READ if self.name == "cp" else Purpose.WRITE
        sources = []
        for word in rest[ :-1 ]:
            real = paths.resolve( word, cwd, source_purpose )
            if not real.exists():
                raise Refused( f"{real} does not exist" )
            sources.append( str( real ) )
        target = paths.resolve( rest[ -1 ], cwd, Purpose.WRITE )
        if len( sources ) > 1 and not target.is_dir():
            raise Refused( f"{self.name} of several sources needs an existing folder as the destination" )
        # --update=none skips an existing file without a word; say so before anything runs instead.
        landing = [ target / Path( s ).name for s in sources ] if target.is_dir() else [ target ]
        taken = [ str( place ) for place in landing if place.exists() or place.is_symlink() ]
        if taken:
            raise Refused( f"{', '.join( taken )} already exists; {self.name} never overwrites. Choose another name" )
        destination = str( target )
        flags = [ "-r" if flag == "-R" else flag for flag in flags ]
        return Plan( argv=[ str( BIN / self.name ), *dict.fromkeys( flags ), "--update=none", "--", *sources, destination ],
                     display=self.name )


ZIP_EXTRACTOR = Path( __file__ ).with_name( "zip_extract.py" )


class Unzip:
    """unzip -l / zipinfo list an archive. unzip ARCHIVE [-d DIR] extracts through zip_extract.py, which never
    overwrites, never writes outside DIR, and skips links, encrypted members and oversized archives."""

    def __init__( self, name: str ) -> None:
        self.name = name

    def plan( self, words: list[ str ], cwd: Path, paths: IPathPolicy ) -> Plan:
        letters = "lqv" if self.name == "unzip" else "1hlmst"
        valued = { "-d": text( 256, "unzip -d directory" ) } if self.name == "unzip" else {}
        flags, values, rest = Args( self.name, letters, valued ).parse( words )
        if len( rest ) != 1:
            raise Refused( f"{self.name} takes one archive" )
        archive = paths.resolve( rest[ 0 ], cwd, Purpose.READ )
        if not archive.is_file():
            raise Refused( f"{archive} is not a file" )
        if self.name == "zipinfo":
            return Plan( argv=[ str( BIN / "zipinfo" ), *flags, "--", str( archive ) ], display="zipinfo" )
        if "-l" in flags or "-v" in flags:
            return Plan( argv=[ str( BIN / "unzip" ), "-l" if "-l" in flags else "-v", "--", str( archive ) ],
                         display="unzip" )
        target = dict( values ).get( "-d" ) or archive.stem
        destination = paths.resolve( target, cwd, Purpose.WRITE )
        return Plan( argv=[ str( BIN / "python3" ), "-I", str( ZIP_EXTRACTOR ), str( archive ), str( destination ) ],
                     display="unzip" )


class Registry:
    """Name to Strategy. A new command is one register() call."""

    def __init__( self, commands: list[ ICommand ] ) -> None:
        self._by_name = { command.name: command for command in commands }

    @property
    def names( self ) -> list[ str ]:
        return sorted( self._by_name )

    def plan( self, line: str, cwd: Path, paths: IPathPolicy ) -> Plan | None:
        """None means the name is not one of ours (the caller tries its fixed table)."""
        if len( line ) > MAX_COMMAND_CHARS or "\x00" in line:
            raise Refused( "command is too long or invalid" )
        try:
            words = shlex.split( line )
        except ValueError as exc:
            raise Refused( f"cannot parse command: {exc}" ) from exc
        if not words or words[ 0 ] not in self._by_name:
            return None
        plan = self._by_name[ words[ 0 ] ].plan( words[ 1: ], cwd, paths )
        return plan.model_copy( update={ "display": line.strip() } )


def default_registry() -> Registry:
    return Registry( [ Pwd(), Cd(), Ls(), Tree(), Du(), Df(), Find(), Cat( "cat" ), Cat( "less" ), HeadTail( "head" ),
                       HeadTail( "tail" ), FileReader( "wc", "lwcmL" ), FileReader( "file", "bi" ),
                       FileReader( "sha256sum", "b" ), Stat(), Grep(), Rg(), Mkdir(), CopyMove( "cp" ), CopyMove( "mv" ),
                       Unzip( "unzip" ), Unzip( "zipinfo" ) ] )
