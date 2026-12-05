"""IWindowsCommand: the argv that really starts a Windows program from this WSL distro.

Normally the kernel's `WSLInterop` binfmt_misc entry hands an .exe to `/init`. Every distro on a machine shares
that one table, so another distro starting or stopping can remove the entry (R46, 2026-12-05): the .exe is then
read as a shell script, while the interop sockets are still healthy. Naming `/init` ourselves works either way,
needs no root and no WSL restart, and is decided at each launch, so nothing has to watch for the loss.
"""
from __future__ import annotations

import glob
import os
from pathlib import PurePosixPath

BINFMT_ROOT = "/proc/sys/fs/binfmt_misc"
INIT = "/init"


def interop_registered(root: str = BINFMT_ROOT) -> bool:
    return bool(glob.glob(os.path.join(root, "WSLInterop*")))


class WindowsCommand:
    def __init__(self, binfmt_root: str = BINFMT_ROOT, init: str = INIT) -> None:
        self._root, self._init = binfmt_root, init

    def argv(self, program: str, *args: str) -> list[str]:
        """`program` is the full /mnt/... path of an .exe."""
        if interop_registered(self._root) or not os.path.exists(self._init):
            return [program, *args]
        return [self._init, program, PurePosixPath(program).name, *args]


def windows_argv(program: str, *args: str) -> list[str]:
    return WindowsCommand().argv(program, *args)
