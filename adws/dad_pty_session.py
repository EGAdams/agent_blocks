#!/usr/bin/env python3
"""Owner-only, fixed-command PTY lifecycle for the Dad Bridge workspace."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import signal
import socket
import stat
import struct
import subprocess
import sys
import termios
import time

from dad_pty_demo import CLEAR, WORKSPACE as SOURCE_WORKSPACE, console_login, mirror, read_output


IDLE_SECONDS = 300
MAX_SECONDS = 900
SERVICE_SOURCE = Path("/usr/local/lib/dad-pty-session/dad_pty_session.py")
WORKSPACE = (Path("/home/adamsl/agent_blocks")
             if Path(__file__).resolve() == SERVICE_SOURCE else SOURCE_WORKSPACE)
PROMPT = b"dad-pty$ "
DISPLAY_PROMPT = b"dads-computer "
RESPONSE_LIMIT = 8192
COMMANDS = {
    "seed": (b"pty_demo=plover-6149; pwd\n", os.fsencode(WORKSPACE) + b"\r\n"),
    "recall": (b"""printf 'PTY state: %s\\n' "$pty_demo"\n""", b"PTY state: plover-6149\r\n"),
}


def state_directory() -> Path:
    runtime = Path(f"/run/user/{os.getuid()}")
    directory = runtime / "dad-pty-session"
    for path in (runtime, directory):
        if path == directory:
            path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            raise RuntimeError(f"unsafe runtime directory: {path}")
    return directory


def check_peer(connection: socket.socket) -> None:
    size = struct.calcsize("3i")
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, size)
    if struct.unpack("3i", credentials)[1] != os.getuid():
        raise PermissionError("terminal peer must have the owner's UID")


class Session:
    def __init__(self, pid: int, master: int):
        self.pid = pid
        self.master = master
        self.slave = os.readlink(f"/proc/{pid}/fd/0")
        self.results: dict[str, str] = {}
        self.login: int | None = None
        self.mirrored: set[str] = set()

    def execute(self, action: str) -> str:
        command, expected = COMMANDS[action]
        try:
            opening = CLEAR + DISPLAY_PROMPT
            if self.login is not None:
                mirror(self.login, opening)
            transcript = bytearray(opening)
            for _ in range(2):
                os.write(self.master, b"\n")
                blank = read_output(self.master, b"\r\n" + PROMPT)
                blank = blank[:-len(PROMPT)] + DISPLAY_PROMPT
                if self.login is not None:
                    mirror(self.login, blank)
                transcript.extend(blank)
            os.write(self.master, command)
            echoed = command[:-1] + b"\r\n"
            result = read_output(self.master, echoed + expected + PROMPT)
            result = result[:-len(PROMPT)] + DISPLAY_PROMPT
            if os.tcgetpgrp(self.master) != self.pid:
                raise RuntimeError("Bash lost its dedicated PTY foreground")
            if self.login is not None:
                mirror(self.login, result, preceding_columns=len(DISPLAY_PROMPT))
                self.mirrored.add(action)
        except OSError as error:
            raise RuntimeError("terminal I/O failed; closing the session") from error
        self.results[action] = expected.decode()
        return (transcript + result).decode()

    def response(self, action: str) -> dict:
        response = {"pid": self.pid, "pty": self.slave, "output": self.results}
        if action == "begin-display":
            self.login = console_login()
            self.mirrored.clear()
        elif action == "show":
            if self.mirrored != COMMANDS.keys():
                raise ValueError("start the display and complete both PTY actions first")
            response["display"] = "Both actions completed with tty1 mirroring enabled."
        elif action in COMMANDS:
            if action == "recall" and "seed" not in self.results:
                raise ValueError("run seed before recall")
            response["transcript"] = self.execute(action)
        return response


def serve(listener: socket.socket, session: Session, idle: int) -> socket.socket | None:
    hard_deadline = time.monotonic() + MAX_SECONDS
    deadline = time.monotonic() + idle
    while (remaining := deadline - time.monotonic()) > 0:
        listener.settimeout(min(remaining, 1))
        try:
            connection, _ = listener.accept()
        except TimeoutError:
            if select.select([session.master], [], [], 0)[0]:
                raise RuntimeError("unexpected PTY activity or shell exit")
            continue
        with connection:
            connection.settimeout(1)
            try:
                check_peer(connection)
                packet = connection.recv(64)
                if time.monotonic() >= deadline:
                    return None
                if packet == b"stop":
                    return connection.dup()
                action = packet.decode("ascii")
                if action not in ACTIONS:
                    raise ValueError("unknown action")
                result = session.response(action)
                deadline = min(hard_deadline, time.monotonic() + idle)
                connection.sendall(json.dumps(result).encode())
            except (ValueError, OSError) as error:
                try:
                    connection.sendall(json.dumps({"error": str(error)}).encode())
                except OSError:
                    pass
    return None


def terminate(_signum: int, _frame: object) -> None:
    raise SystemExit(0)


def own_session(directory: Path, idle: int, *, detach: bool) -> None:
    os.umask(0o077)
    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGALRM, terminate)
    endpoint = directory / "session.sock"
    lock_fd = os.open(directory / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        endpoint.unlink(missing_ok=True)
        pid, master = pty.fork()
        if pid == 0:
            try:
                os.chdir(WORKSPACE)
                os.execve("/bin/bash", ["bash", "--noprofile", "--norc", "--noediting", "-i"],
                          {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TERM": "dumb", "PS1": PROMPT.decode()})
            finally:
                os._exit(127)
        stop = None
        try:
            attrs = termios.tcgetattr(master)
            attrs[3] |= termios.ECHO
            termios.tcsetattr(master, termios.TCSANOW, attrs)
            read_output(master, PROMPT)
            session = Session(pid, master)
            with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
                listener.bind(str(endpoint))
                endpoint.chmod(0o600)
                listener.listen(4)
                signal.alarm(MAX_SECONDS)
                print(json.dumps(session.response("read")), flush=True)
                if detach:
                    sys.stdout.close()
                    os.close(1)
                stop = serve(listener, session, idle)
        finally:
            signal.alarm(0)
            os.close(master)
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
            endpoint.unlink(missing_ok=True)
    if stop is not None:
        with stop:
            stop.sendall(json.dumps({"stopped": pid}).encode())


ACTIONS = ("read", "seed", "recall", "begin-display", "show")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "serve", "stop", *ACTIONS, "_owner"))
    parser.add_argument("--idle", type=int, choices=range(1, IDLE_SECONDS + 1),
                        default=IDLE_SECONDS, metavar="SECONDS")
    parser.add_argument("--display", action="store_true",
                        help="render the verified transcript on this client's terminal")
    parser.add_argument("--require-apparmor", action="store_true",
                        help="refuse to serve without the enforcing service profile")
    args = parser.parse_args()
    if args.require_apparmor:
        if args.action != "serve":
            parser.error("--require-apparmor requires serve")
        label = Path("/proc/thread-self/attr/apparmor/current").read_text().strip()
        if label != "dad-pty-session (enforce)":
            raise RuntimeError("dad-pty-session AppArmor profile must be in enforce mode")
    if args.display and args.action not in COMMANDS:
        parser.error("--display requires seed or recall")
    if args.display and not sys.stdout.isatty():
        parser.error("--display requires a terminal on stdout")
    if socket.gethostname() != "dadscomputer" or os.getuid() == 0:
        raise RuntimeError("run as Dad's ordinary user on dadscomputer")
    directory = state_directory()
    if args.action in ("serve", "_owner"):
        own_session(directory, args.idle, detach=args.action == "_owner")
        return
    if args.action == "start":
        owner = subprocess.Popen(
            [sys.executable, __file__, "_owner", "--idle", str(args.idle)],
            start_new_session=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        with owner.stdout:
            if not select.select([owner.stdout], [], [], 5)[0]:
                owner.terminate()
                owner.wait(timeout=5)
                raise RuntimeError("PTY startup timed out")
            ready = owner.stdout.readline()
        if not ready:
            owner.wait(timeout=5)
            raise RuntimeError("could not start PTY; a session may already own the lock")
        print(ready.decode().strip())
    else:
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
            client.settimeout(8)
            try:
                client.connect(str(directory / "session.sock"))
            except (FileNotFoundError, ConnectionRefusedError) as error:
                raise RuntimeError("no live PTY session; run start first") from error
            check_peer(client)
            client.sendall(args.action.encode())
            result = json.loads(client.recv(RESPONSE_LIMIT))
        if "error" in result:
            raise RuntimeError(result["error"])
        if args.display:
            print(result["transcript"], end="", flush=True)
        else:
            print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error))
