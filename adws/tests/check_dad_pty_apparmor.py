#!/usr/bin/env python3
"""Deployment acceptance checks. Run as Dad after loading policy and starting the unit."""

import errno
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import tempfile


LABEL = "dad-pty-session"
CHILD_LABEL = LABEL + "//&dad-pty-shell"
WORKSPACE = Path("/home/adamsl/agent_blocks")
SOURCE = WORKSPACE / "adws/dad_pty_session.py"
UNIT = "dad-pty-session.service"


def verify_process(pid, label):
    proc = Path(f"/proc/{pid}")
    assert (proc / "attr/apparmor/current").read_text().strip() == f"{label} (enforce)"
    status = dict(line.split(":", 1) for line in (proc / "status").read_text().splitlines())
    assert status["NoNewPrivs"].strip() == "1"
    assert int(status["CapEff"], 16) == 0
    assert int(status["Uid"].split()[1]) == os.getuid()


def expect_denial(name, operation):
    try:
        operation()
    except OSError as error:
        if error.errno in (errno.EACCES, errno.EPERM):
            print(f"Denied: {name}", flush=True)
            return
        raise
    raise AssertionError(f"Unexpectedly allowed: {name}")


def probe(fixture):
    verify_process(os.getpid(), LABEL)
    expect_denial("read outside the service", fixture.read_bytes)
    expect_denial("write outside the service", lambda: os.open(fixture, os.O_WRONLY))
    expect_denial("execute unrelated binary", lambda: subprocess.run(["/usr/bin/true"]))
    expect_denial("IP socket", lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM))
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as endpoint:
        expect_denial("abstract socket bind", lambda: endpoint.bind("\0dad-pty-apparmor-test"))
        expect_denial("out-of-scope socket path", lambda: endpoint.bind(str(fixture) + ".sock"))
    # The Bash process enters by the production stacked transition. These are
    # offline policy probes with a synthetic file, outside the command protocol.
    result = subprocess.run(
        ["/usr/bin/bash", "--noprofile", "--norc", "-c",
         'for path in "$1" "$2"; do'
         ' if IFS= read -r probe < "$path"; then exit 11; fi; done;'
         ' if ( : > "$1" ); then exit 12; fi;'
         ' /usr/bin/true; test "$?" -eq 126',
         "probe", str(fixture), "/usr/local/lib/dad-pty-session/dad_pty_session.py"],
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, capture_output=True, text=True,
        timeout=5, check=True,
    )
    assert result.stderr.count("Permission denied") == 4, result.stderr
    print("Denied: Bash external reads, writes, and unrelated execution", flush=True)


def client(action):
    return json.loads(subprocess.check_output(
        ["/usr/bin/python3", str(SOURCE), action], text=True, timeout=10,
    ))


def main():
    assert os.getuid() == 1000 and socket.gethostname() == "dadscomputer"
    owner = int(subprocess.check_output(
        ["systemctl", "--user", "show", "--property=MainPID", "--value", UNIT], text=True,
    ))
    assert owner > 0
    verify_process(owner, LABEL)

    endpoint = Path("/run/user/1000/dad-pty-session/session.sock")
    initial = client("read")
    shell = initial["pid"]
    verify_process(shell, CHILD_LABEL)
    assert initial["pty"].startswith("/dev/pts/")
    for path, mode, kind in ((endpoint.parent, 0o700, stat.S_ISDIR),
                             (endpoint, 0o600, stat.S_ISSOCK)):
        info = path.lstat()
        assert kind(info.st_mode) and stat.S_IMODE(info.st_mode) == mode
        assert info.st_uid == os.getuid()

    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as connection:
        connection.settimeout(5)
        connection.connect(str(endpoint))
        connection.sendall(b"pwd")
        assert json.loads(connection.recv(8192)) == {"error": "unknown action"}

    seed, recall = client("seed"), client("recall")
    assert seed["pid"] == recall["pid"] == shell
    assert seed["output"]["seed"] == str(WORKSPACE) + "\r\n"
    assert recall["output"]["recall"] == "PTY state: plover-6149\r\n"

    with tempfile.TemporaryDirectory(prefix="dad-pty-apparmor-") as directory:
        fixture = Path(directory) / "readable"
        fixture.write_text("synthetic fixture\n")
        assert fixture.read_text() == "synthetic fixture\n"
        assert os.access(fixture, os.W_OK)
        subprocess.run(
            ["/usr/bin/setpriv", "--no-new-privs", "/usr/bin/aa-exec", "-p", LABEL,
             "--", "/usr/bin/python3", "-E", "-S", "-B", "-c",
             # Pass a compiled test payload without granting the policy repo reads.
             compile_probe_payload(), str(fixture)],
            check=True, timeout=15,
        )

    assert client("stop") == {"stopped": shell}
    assert not endpoint.exists() and not Path(f"/proc/{shell}").exists()
    print("Service and child labels, fixed actions, socket and cleanup passed.")


def compile_probe_payload():
    import inspect

    return "\n".join((
        "import errno, os, socket, subprocess, sys",
        "from pathlib import Path",
        f"LABEL = {LABEL!r}",
        inspect.getsource(verify_process),
        inspect.getsource(expect_denial),
        inspect.getsource(probe),
        "probe(Path(sys.argv[1]))",
    ))


if __name__ == "__main__":
    main()
