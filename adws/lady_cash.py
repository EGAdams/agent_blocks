"""Lady Cash. Chrome inherits private CDP pipes. Only fixed commands cross the user socket."""
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict
from dad_pty_session import check_peer

NAME = "lady-cash"
SOCKET = Path(f"/run/user/{os.getuid()}/lady-cash.sock")
PROFILE = Path.home() / ".local/share/lady-cash"
PAGES = {"blank": "about:blank", "home": "http://localhost:8800/",
         "current-note": "http://localhost:8800/current-note"}
GAPS = {"approved": (28, 17), "smaller": (48, 20), "compact": (64, 32)}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    command: Literal["status", "blank", "home", "current-note", "up", "down", "zoom-in",
                     "zoom-out", "zoom-reset", "approved", "smaller", "compact"]


class Chrome:
    def __init__(self, profile, headless=False):
        profile.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.pipe, child = socket.socketpair()
        self.pipe.settimeout(3)
        self.pending = b""
        self.seq = 0
        with child:
            self.proc = subprocess.Popen([
                "/bin/bash", "-c", 'exec 3<&0 4>&1 </dev/null >/dev/null; exec "$@"',
                NAME, "/opt/google/chrome/chrome", "--remote-debugging-pipe",
                "--headless=new" if headless else "--ozone-platform=x11",
                f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                "--disable-background-mode", "about:blank"], stdin=child, stdout=child)

    def call(self, method, session=None, **params):
        self.seq += 1
        msg = dict(id=self.seq, method=method, params=params)
        if session:
            msg["sessionId"] = session
        self.pipe.sendall(json.dumps(msg).encode() + b"\0")
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if b"\0" not in self.pending:
                chunk = self.pipe.recv(65536)
                if not chunk or len(self.pending) > 2000000:
                    raise OSError("CDP unavailable")
                self.pending += chunk
                continue
            raw, self.pending = self.pending.split(b"\0", 1)
            reply = json.loads(raw)
            if reply.get("id") == self.seq:
                if "error" in reply or reply["result"].get("errorText"):
                    raise RuntimeError(str(reply.get("error")))
                return reply["result"]
        raise TimeoutError()

    def execute(self, request):
        cmd = request.command
        pages = [t for t in self.call("Target.getTargets")["targetInfos"]
                 if t["type"] == "page"]
        if len(pages) != 1:
            raise RuntimeError("Need one tab")
        target = pages[0]["targetId"]
        if cmd in GAPS:
            x, y = GAPS[cmd]
            gaps = "; ".join(f"gaps {side} current set {amount}" for side, amount in
                             (("left", x), ("right", x), ("top", y), ("bottom", y)))
            result = json.loads(subprocess.check_output(["i3-msg", gaps], timeout=2))
            if len(result) != 4 or not all(item["success"] for item in result):
                raise RuntimeError("i3 refused resize")
            time.sleep(.15)
        if cmd in GAPS or cmd == "status":
            bounds = self.call("Browser.getWindowForTarget", targetId=target)["bounds"]
            rect = [bounds[k] for k in ("width", "height", "left", "top")]
            if cmd in GAPS and rect != [640-2*x, 480-2*y, x, y]:
                raise RuntimeError("Size unconfirmed")
            return dict(rect=rect)
        session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        try:
            if cmd in PAGES:
                self.call("Page.navigate", session, url=PAGES[cmd])
            elif cmd in ("up", "down"):
                self.call("Input.dispatchMouseEvent", session, type="mouseWheel", x=100, y=100,
                          deltaX=0, deltaY=220 if cmd == "down" else -220)
            else:
                scale = self.call("Page.getLayoutMetrics", session)["cssVisualViewport"]["scale"]
                value = {"zoom-in": scale+.25, "zoom-out": scale-.25, "zoom-reset": 1}[cmd]
                self.call("Emulation.setPageScaleFactor", session, pageScaleFactor=max(1, min(3, value)))
                actual = self.call("Page.getLayoutMetrics", session)["cssVisualViewport"]["scale"]
                if abs(actual - max(1, min(3, value))) > .01:
                    raise RuntimeError("Zoom unconfirmed")
                return dict(scale=actual)
            return dict(accepted=True)
        finally:
            self.call("Target.detachFromTarget", sessionId=session)


def exchange(request):
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
        client.settimeout(8)
        client.connect(str(SOCKET))
        check_peer(client)
        client.sendall(request.model_dump_json().encode())
        return json.loads(client.recv(1024))


def serve():
    os.umask(0o077)
    with SOCKET.with_suffix(".lock").open("a") as lock, socket.socket(
            socket.AF_UNIX, socket.SOCK_SEQPACKET) as server:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        SOCKET.unlink(missing_ok=True)
        server.bind(str(SOCKET))
        server.listen(4)
        server.settimeout(.5)
        browser = Chrome(PROFILE)
        try:
            while browser.proc.poll() is None:
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    continue
                with conn:
                    conn.settimeout(1)
                    try:
                        check_peer(conn)
                        request = Command.model_validate_json(conn.recv(4096))
                        result = browser.execute(request)
                        conn.sendall(json.dumps(result).encode())
                    except (ValueError, OSError, RuntimeError, KeyError, subprocess.SubprocessError):
                        continue
        finally:
            SOCKET.unlink(missing_ok=True)
            browser.pipe.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        serve()
    else:
        print(exchange(Command(command=sys.argv[1])))
