"""Windows desktop operations on R46, validated here and carried out by `adws/r46_desktop.ps1`.

`DesktopPlanner` turns a request into the JSON spec the PowerShell script runs, or refuses. What it allows:
- windows: list the ordinary top-level windows (title, process, handle, state).
- focus / maximize / minimize / restore: a window named by title text, process name or handle (default:
  the foreground window, except focus). close: asks one uniquely named window to close (WM_CLOSE), so an
  application with unsaved work shows its own prompt; the desktop shell and taskbar are never targets.
- explorer: File Explorer at an authorized folder. open: an authorized document or image in its default
  application -- never a program, script or shortcut. open_url: an http(s) address in the default browser.
- launch: one of LAUNCHABLE's ordinary applications.
- scroll_up / scroll_down / page_up / page_down / top / bottom: keystrokes to a window (default: foreground).
- screenshot: the whole desktop as a JPEG, published so ChatGPT can look at it.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from .commands import IPathPolicy, Purpose, Refused

#: Applications `launch` may start: a name EG would say, the program, and fixed arguments.
LAUNCHABLE: dict[ str, tuple[ str, list[ str ] ] ] = {
    "notepad": ( "notepad.exe", [] ),
    "calculator": ( "calc.exe", [] ),
    "paint": ( "mspaint.exe", [] ),
    "file explorer": ( "explorer.exe", [] ),
    "chrome": ( "chrome.exe", [] ),
    "edge": ( "msedge.exe", [] ),
    "word": ( "winword.exe", [] ),
    "excel": ( "excel.exe", [] ),
    "terminal": ( "wt.exe", [] ),
    "settings": ( "ms-settings:", [] ),
    "photos": ( "ms-photos:", [] ),
}
#: Files `open` hands to their default application: documents, images, text. No executables or shortcuts.
OPENABLE = { ".pdf", ".txt", ".md", ".csv", ".log", ".json", ".xml", ".html", ".htm", ".rtf", ".doc", ".docx", ".odt",
             ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff",
             ".webp", ".heic", ".svg", ".mp3", ".wav", ".mp4", ".mov", ".zip" }
KEYS = { "scroll_up": "{UP}", "scroll_down": "{DOWN}", "page_up": "{PGUP}", "page_down": "{PGDN}",
         "top": "^{HOME}", "bottom": "^{END}" }
TARGET = re.compile( r"[A-Za-z0-9 ._()\-:,'&]{1,80}" )
OPS = { "windows", "focus", "maximize", "minimize", "restore", "close", "explorer", "open", "open_url", "launch",
        "screenshot", *KEYS }


class DesktopRequest( BaseModel ):
    op: str
    target: str = ""
    path: str = ""
    url: str = ""
    app: str = ""
    count: int = 1


class IWindowsPaths( Protocol ):
    def windows_path( self, path: Path ) -> str: ...


class WslPaths:
    def windows_path( self, path: Path ) -> str:
        return subprocess.run( [ "/usr/bin/wslpath", "-w", str( path ) ], text=True, capture_output=True, check=True,
                               timeout=10 ).stdout.strip()


class DesktopPlanner:
    def __init__( self, paths: IPathPolicy, windows: IWindowsPaths, cwd: Path ) -> None:
        self._paths, self._windows, self._cwd = paths, windows, cwd

    def plan( self, request: DesktopRequest, name: str ) -> dict:
        op = request.op
        if op not in OPS:
            raise Refused( f"desktop operation {op!r} is not one of: {', '.join( sorted( OPS ) )}" )
        if request.target and not TARGET.fullmatch( request.target ):
            raise Refused( "target is a window title fragment, process name or handle (letters, digits, spaces, ._-():,'&)" )
        if op in ( "focus", "close" ) and not request.target:
            raise Refused( f"{op} needs a target window (title text, process name or handle)" )
        if op == "windows":
            return { "op": op }
        if op in ( "focus", "maximize", "minimize", "restore", "close" ):
            return { "op": op, "target": request.target }
        if op in KEYS:
            if not 1 <= request.count <= 50:
                raise Refused( "count must be 1 to 50" )
            return { "op": "keys", "target": request.target, "keys": KEYS[ op ], "count": request.count }
        if op == "explorer":
            folder = self._paths.resolve( request.path or str( self._cwd ), self._cwd, Purpose.LIST )
            if not folder.is_dir():
                raise Refused( f"{folder} is not a folder" )
            return { "op": op, "path": str( folder ), "windows_path": self._windows.windows_path( folder ) }
        if op == "open":
            if not request.path:
                raise Refused( "open needs a path" )
            target = self._paths.resolve( request.path, self._cwd, Purpose.READ )
            if not target.is_file():
                raise Refused( f"{target} is not a file" )
            if target.suffix.lower() not in OPENABLE:
                raise Refused( f"open takes documents and images ({', '.join( sorted( OPENABLE ) )}), not {target.suffix or 'that file'}" )
            return { "op": op, "path": str( target ), "windows_path": self._windows.windows_path( target ) }
        if op == "open_url":
            if not re.fullmatch( r"https?://[^\s\"'`<>]{1,2000}", request.url ):
                raise Refused( "open_url takes one http:// or https:// address" )
            return { "op": op, "url": request.url }
        if op == "launch":
            app = request.app.strip().lower()
            if app not in LAUNCHABLE:
                raise Refused( f"launch takes one of: {', '.join( LAUNCHABLE )}" )
            program, arguments = LAUNCHABLE[ app ]
            return { "op": op, "app": app, "program": program, "arguments": arguments }
        return { "op": "screenshot", "name": name }
