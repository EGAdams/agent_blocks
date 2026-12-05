"""InteropReport: why this distro can or cannot reach Windows. Read-only."""
from __future__ import annotations

import glob

from browser_control.link import WslInteropLink
from browser_control.windows_exec import interop_registered

from .desktop import DesktopFailed, IDesktop

RESTORE = "sudo sh -c 'echo :WSLInterop:M::MZ::/init:PF > /proc/sys/fs/binfmt_misc/register'"


def report( desktop: IDesktop, registered: bool | None = None, sockets: list[ str ] | None = None,
            reach: tuple[ bool, str ] | None = None ) -> dict:
    registered = interop_registered() if registered is None else registered
    sockets = glob.glob( "/run/WSL/*_interop" ) if sockets is None else sockets
    reach = WslInteropLink().ensure() if reach is None else reach
    found = { "binfmt_registered": registered, "interop_sockets": len( sockets ), "windows_launch": reach[ 0 ],
              "desktop": False, "windows": 0, "problems": [], "restore": "" }
    if not registered:
        found[ "problems" ].append( "the WSLInterop binfmt entry is missing: running an .exe directly fails "
                                    "(launches that name /init still work)" )
        found[ "restore" ] = RESTORE
    if not reach[ 0 ]:
        found[ "problems" ].append( reach[ 1 ])
    else:
        try:
            found[ "windows" ] = len( desktop.run({ "op": "windows" }).get( "windows", []))
            found[ "desktop" ] = True
        except DesktopFailed as exc:
            found[ "problems" ].append( str( exc ))
    return found
