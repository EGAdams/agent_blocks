"""The concrete looks: systemd, HTTP and the dashboard's log file."""
from __future__ import annotations

import shlex
import socket
import subprocess
import time
import urllib.error
import urllib.request

from .interfaces import IHostShell

BOOT_MARKER = "Dashboard server on "


class CommandShell:
    """Implements IHostShell: the script goes in on stdin, so nothing needs quoting through ssh or cmd.exe."""

    def __init__( self, argv: list[ str ]):
        self._argv = argv

    def run( self, script: str, timeout: float ) -> str | None:
        try:
            done = subprocess.run( self._argv, input=script.encode(), capture_output=True, timeout=timeout )
        except ( OSError, subprocess.TimeoutExpired ):
            return None
        return done.stdout.decode( "utf-8", "replace" ).replace( "\0", "" ) if done.returncode == 0 else None


def local_shell() -> CommandShell:
    return CommandShell([ "sh", "-s" ])


def wsl_over_ssh_shell( windows: str, distro: str ) -> CommandShell:
    return CommandShell([ "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", windows, f"wsl -d { distro } -- sh -s" ])


class TcpPortProbe:
    """Implements IPortProbe."""

    def __init__( self, host: str, port: int = 22 ):
        self._address = ( host, port )

    def answers( self ) -> bool:
        try:
            socket.create_connection( self._address, timeout=8 ).close()
            return True
        except OSError:
            return False


class ThisMachine:
    """Implements IPortProbe when the watch runs on the dashboard's own machine."""

    def answers( self ) -> bool:
        return True


USER_BUS = 'export XDG_RUNTIME_DIR="/run/user/$(id -u)"\n'


class SystemdUnitProbe:
    """Implements IUnitProbe."""

    def __init__( self, shell: IHostShell, unit: str ):
        self._shell, self._unit = shell, unit

    def active_since( self ) -> float | None:
        out = self._shell.run( USER_BUS + f"systemctl --user show { shlex.quote( self._unit )} -p ActiveState "
                               "-p ActiveEnterTimestampMonotonic\n"
                               'echo "Uptime=$(cut -d\' \' -f1 /proc/uptime)"\necho "Epoch=$(date +%s)"\n', 60 )
        values = dict( line.split( "=", 1 ) for line in ( out or "" ).splitlines() if "=" in line )
        if values.get( "ActiveState" ) != "active":
            return None
        age = float( values[ "Uptime" ]) - int( values.get( "ActiveEnterTimestampMonotonic" ) or 0 ) / 1_000_000
        return float( values[ "Epoch" ]) - age


class ShellHttpProbe:
    """Implements IHttpProbe as seen from the dashboard's own machine. GET only."""

    def __init__( self, shell: IHostShell ):
        self._shell = shell

    def status( self, url: str, timeout: float ) -> int:
        out = self._shell.run( f"curl -s -o /dev/null -m { int( timeout )} -w '%{{http_code}}' { shlex.quote( url )} || true\n",
                               timeout + 30 )
        return int( out ) if out and out.strip().isdigit() else 0


class UrlHttpProbe:
    """Implements IHttpProbe as seen from the watching machine. GET only."""

    def status( self, url: str, timeout: float ) -> int:
        try:
            with urllib.request.urlopen( url, timeout=timeout ) as response:
                response.read()
                return response.status
        except urllib.error.HTTPError as error:
            return error.code
        except ( OSError, ValueError ):
            return 0


class ShellBootLog:
    """Implements IBootLog: only the lines a phase reads, from the last start banner on."""

    def __init__( self, shell: IHostShell, path: str, wanted: list[ str ]):
        self._shell, self._path = shell, path
        self._wanted = [ BOOT_MARKER, *wanted ]

    def current_boot( self, since: float ) -> str | None:
        patterns = " ".join( f"-e { shlex.quote( text )}" for text in self._wanted )
        out = self._shell.run(
            f"f={ shlex.quote( self._path )}\n"
            f'[ "$(stat -c %Y "$f")" -ge { int( since ) - 2 } ] || exit 1\n'      # an older file is another start's log
            f'n=$(grep -naF -e { shlex.quote( BOOT_MARKER )} "$f" | tail -n1 | cut -d: -f1)\n'
            f'[ -n "$n" ] && tail -n +"$n" "$f" | grep -aF { patterns }\n', 60 )
        return out or None


class WallClock:
    """Implements IClock."""

    def now( self ) -> float:
        return time.time()

    def sleep( self, seconds: float ) -> None:
        time.sleep( seconds )
