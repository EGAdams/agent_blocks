#!/usr/bin/env python3
"""Run a fixed, read-only interactive PTY demonstration on Dad's computer."""

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import pty
import re
import select
import signal
import socket
import stat
import subprocess
import termios
import time
import unicodedata


ACTIVE_VT = Path("/sys/class/tty/tty0/active")
CONSOLE = "/dev/tty1"
CLEAR = b"\x1b[H\x1b[2J"
WORKSPACE = Path(__file__).resolve().parents[1]
DISPLAY_TOKEN = re.compile(
    r"(?P<color>\x1b\[[0-9;]*m)"
    r"|(?:\x1b\]|\x9d)[^\x07\x1b\x9c]*(?:\x07|\x1b\\|\x9c|$)"
    r"|(?:\x1b[P_X^]|[\x90\x98\x9e\x9f])[^\x1b\x9c]*(?:\x1b\\|\x9c|$)"
    r"|(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]?"
    r"|\x1b[ -/]*[0-~]?"
    r"|(?P<char>.)"
)


def console_login() -> int:
    if ACTIVE_VT.read_text().strip() != "tty1":
        raise RuntimeError("tty1 is no longer the active physical VT")
    rows = subprocess.check_output(
        ["/usr/bin/ps", "-t", "tty1", "-o", "pid=,sid=,pgid=,tpgid=,comm="],
        text=True,
        timeout=2,
    ).splitlines()
    if len(rows) == 1:
        pid, sid, pgid, foreground, name = rows[0].split()
        if pid == sid == pgid == foreground and name == "bash":
            return int(pid)
    raise RuntimeError("tty1 must have only its foreground Bash login shell")


def read_output(master: int, expected: bytes) -> bytes:
    deadline = time.monotonic() + 3
    output = bytearray()
    while len(output) < len(expected):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
            raise RuntimeError("PTY output timed out")
        chunk = os.read(master, 4096)
        if not chunk:
            break
        output.extend(chunk)
    if output != expected:
        raise RuntimeError("PTY returned unexpected output")
    return bytes(output)


def run_demo() -> tuple[int, str, bytes, bytes]:
    pid, master = pty.fork()
    if pid == 0:
        try:
            os.chdir(WORKSPACE)
            os.execve(
                "/bin/bash",
                ["bash", "--noprofile", "--norc", "--noediting", "-i"],
                {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TERM": "dumb", "PS1": ""},
            )
        finally:
            os._exit(127)

    reaped = False
    try:
        attrs = termios.tcgetattr(master)
        attrs[3] &= ~termios.ECHO
        termios.tcsetattr(master, termios.TCSANOW, attrs)
        os.write(master, b"pwd\n")
        pwd = read_output(master, os.fsencode(WORKSPACE) + b"\r\n")
        slave = os.readlink(f"/proc/{pid}/fd/0")
        if not (slave.startswith("/dev/pts/") and os.getsid(pid) == pid
                and os.tcgetpgrp(master) == pid):
            raise RuntimeError("Bash does not own a dedicated foreground PTY")
        os.write(master, b"printf 'PTY execution confirmed\\n'\n")
        message = read_output(master, b"PTY execution confirmed\r\n")
        # EOF at the prompt exits Bash without adding another command to the test.
        os.write(master, b"\x04")
        if not select.select([master], [], [], 3)[0]:
            raise RuntimeError("PTY did not close after EOF")
        try:
            trailing = os.read(master, 4096)
        except OSError as error:
            if error.errno != errno.EIO:
                raise
        else:
            if trailing not in (b"", b"exit\r\n"):
                raise RuntimeError("unexpected output while closing the PTY")
            if trailing and not select.select([master], [], [], 3)[0]:
                raise RuntimeError("PTY did not close after exit")
        _, status = os.waitpid(pid, 0)
        reaped = True
        if os.waitstatus_to_exitcode(status) != 0:
            raise RuntimeError("PTY Bash did not exit successfully")
        return pid, slave, pwd, message
    finally:
        os.close(master)
        if not reaped:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)


def display_margins(columns: int) -> tuple[int, int]:
    margins = []
    for name in ("DAD_TTY_MARGIN", "DAD_TTY_RIGHT_MARGIN"):
        value = os.environ.get(name, "8")
        if not value.isascii() or not value.isdecimal():
            raise ValueError(f"{name} must be a nonnegative column count")
        margins.append(int(value))
    left, right = margins
    if left + right >= columns:
        raise ValueError(f"display margins leave no usable width on a {columns}-column console")
    return left, right


def display_row_margins(rows: int | None) -> tuple[int, int]:
    margins = []
    for name in ("DAD_TTY_TOP_MARGIN", "DAD_TTY_BOTTOM_MARGIN"):
        value = os.environ.get(name, "2")
        if not value.isascii() or not value.isdecimal():
            raise ValueError(f"{name} must be a nonnegative row count")
        margins.append(int(value))
    top, bottom = margins
    if rows is not None and top + bottom >= rows:
        raise ValueError(f"display margins leave no usable height on a {rows}-row console")
    return top, bottom


def display_cells(char: str) -> int:
    if unicodedata.category(char) in ("Mn", "Me") or unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def format_display(
    transcript: bytes, *, columns: int, preceding_columns: int = 0, rows: int | None = None
) -> bytes:
    left, right = display_margins(columns)
    width = columns - left - right
    control = CLEAR if transcript.startswith(CLEAR) else b""
    top, bottom = display_row_margins(rows) if control else (0, 0)
    lines = transcript.removeprefix(CLEAR).decode("utf-8", errors="backslashreplace").split("\n")
    indent = " " * left
    output = []
    for index, line in enumerate(lines):
        if index < len(lines) - 1 and line.endswith("\r"):
            line, ending = line[:-1], "\r\n"
        else:
            ending = "\n" if index < len(lines) - 1 else ""
        used = 0
        if index == 0 and not control and preceding_columns:
            used = (preceding_columns - 1) % width + 1
        needs_indent = used == 0
        for token in DISPLAY_TOKEN.finditer(line):
            if token.group("color"):
                output.append(token[0])
                continue
            char = token.group("char")
            if char is None:
                continue
            if char == "\t":
                visible = " " * (8 - (left + used) % 8)
            elif not char.isprintable() or display_cells(char) > width:
                visible = ascii(char)[1:-1]
            else:
                visible = char
            for glyph in visible:
                cells = display_cells(glyph)
                if cells and used + cells > width:
                    output.append("\r\n")
                    used = 0
                    needs_indent = True
                if needs_indent:
                    output.append(indent)
                    needs_indent = False
                output.append(glyph)
                used += cells
        output.append(ending)
    content = "".join(output)
    if rows is not None:
        # A saver frame must fit without scrolling away its margins.
        content = "\n".join(content.split("\n")[:rows - top - bottom]).removesuffix("\r")
    return control + b"\r\n" * top + content.encode("utf-8")


@contextmanager
def open_console():
    fd = os.open(CONSOLE, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        device = os.fstat(fd)
        if not stat.S_ISCHR(device.st_mode) or device.st_rdev != os.makedev(4, 1):
            raise RuntimeError("unexpected console device")
        yield fd
    finally:
        os.close(fd)


def write_console(fd: int, login: int, frame: bytes) -> int:
    if console_login() != login:
        raise RuntimeError("tty1 login changed before mirroring")
    count = os.write(fd, frame)
    if count != len(frame):
        raise RuntimeError(f"tty1 accepted only {count} of {len(frame)} bytes")
    if console_login() != login:
        raise RuntimeError("tty1 login changed after mirroring")
    return count


def mirror(login: int, transcript: bytes, *, preceding_columns: int = 0) -> int:
    with open_console() as fd:
        columns = os.get_terminal_size(fd).columns
        frame = format_display(transcript, columns=columns, preceding_columns=preceding_columns)
        return write_console(fd, login, frame)


def stop(signum: int, _frame: object) -> None:
    raise SystemExit(f"PTY demo stopped by signal {signum}")


def main() -> None:
    if socket.gethostname() != "dadscomputer":
        raise SystemExit("This demonstration is for dadscomputer")
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(15)
    login = console_login()
    pid, slave, pwd, message = run_demo()
    transcript = (
        f"\r\n[Dad Bridge demo: actual Bash PTY {slave}, PID {pid}; output mirrored]\r\n".encode()
        + b"$ pwd\r\n" + pwd
        + b"$ printf 'PTY execution confirmed\\n'\r\n" + message
        + b"[Demo shell exited. The tty1 login shell is still in control.]\r\n"
    )
    count = mirror(login, transcript)
    print(transcript.decode(), end="")
    print(f"Verified child exit, {count} bytes accepted by tty1, login PID {login} still foreground.")


if __name__ == "__main__":
    main()
