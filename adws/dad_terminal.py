"""dad-terminal display for a dedicated window in Dad's recovery session."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess

from dad_pty_demo import ACTIVE_VT, CLEAR, format_display
from dad_pty_session import DISPLAY_PROMPT, check_peer, state_directory

COMMANDS = {
    "df -h": ("/usr/bin/df", "-h"),
    "free -h": ("/usr/bin/free", "-h"),
    "uptime": ("/usr/bin/uptime",),
    "lsblk": ("/usr/bin/lsblk",),
    "systemctl --failed": ("/usr/bin/systemctl", "--failed"),
    "ip -br addr": ("/usr/sbin/ip", "-br", "addr"),
}

ENABLED = Path.home() / ".config/dad-terminal/enabled"


def visible() -> bool:
    clients = subprocess.check_output(
        ["/usr/bin/tmux", "list-clients", "-F", "#{client_tty} #S #{pane_id} #{pane_tty}"],
        timeout=.25, text=True)
    return (ACTIVE_VT.read_text().strip() == "tty2" and
            clients.splitlines() == [f"/dev/tty2 recovery {os.environ['TMUX_PANE']} {os.ttyname(1)}"]
            and os.tcgetpgrp(1) == os.getpgrp())


def frame(command: str, output: str, columns: int, rows: int) -> bytes:
    # Display two empty submissions without sending input to the login shell.
    transcript = CLEAR + (DISPLAY_PROMPT + b"\r\n") * 2 + DISPLAY_PROMPT
    transcript += command.encode() + b"\r\n" + output.replace("\n", "\r\n").encode() + DISPLAY_PROMPT
    return format_display(transcript, columns=columns, rows=rows)


def exchange(command: str = "", output: str = "") -> int:
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
        client.settimeout(.5)
        client.connect(str(state_directory() / "dad-terminal.sock"))
        check_peer(client)
        client.sendall(json.dumps([command, output]).encode())
        return int(client.recv(16))


def respond(client: socket.socket) -> None:
    client.settimeout(.5)
    check_peer(client)
    request = json.loads(client.recv(65536))
    if not isinstance(request, list) or len(request) != 2:
        return
    command, output = request
    if not command and request == ["", ""]:
        client.sendall(b"1" if visible() else b"2")
        return
    if (not isinstance(command, str) or command not in COMMANDS or not isinstance(output, str)
            or len(output) > 8193 or any(c not in "\n\t" and not " " <= c <= "~" for c in output)):
        return
    if not visible():
        client.sendall(b"0")
        return
    data = frame(command, output, *os.get_terminal_size(1))
    written = os.write(1, data)
    client.sendall(str(written if written == len(data) else 0).encode())


def serve() -> None:
    import fcntl
    import termios
    path = state_directory() / "dad-terminal.sock"
    if not os.isatty(1) or "TMUX_PANE" not in os.environ or os.geteuid() == 0:
        raise SystemExit("Use a dedicated unprivileged tmux window")
    with path.with_suffix(".lock").open("a") as lock, socket.socket(
            socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path.unlink(missing_ok=True)
        server.bind(str(path))
        path.chmod(0o600)
        server.listen(4)
        original = termios.tcgetattr(1)
        try:
            settings = termios.tcgetattr(1)
            settings[1] &= ~termios.OPOST
            settings[3] &= ~termios.ECHO
            termios.tcsetattr(1, termios.TCSANOW, settings)
            os.write(1, format_display(CLEAR + b"dad-terminal ready", columns=os.get_terminal_size().columns,
                                       rows=os.get_terminal_size().lines))
            while True:
                client, _ = server.accept()
                with client:
                    try:
                        respond(client)
                    except (OSError, ValueError, subprocess.SubprocessError):
                        pass
        finally:
            termios.tcsetattr(1, termios.TCSANOW, original)
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["health", "view"])
    if parser.parse_args().mode == "view":
        serve()
    elif not ENABLED.is_file():
        print("dad-terminal disabled")
    else:
        try:
            ready = exchange()
        except (OSError, ValueError, RuntimeError):
            ready = 0
        print({1: "dad-terminal ready", 2: "dad-terminal connected, off screen"}.get(ready, "dad-terminal unavailable"))
        raise SystemExit(0 if ready else 1)
