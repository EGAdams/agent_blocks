"""The app's one HTTP face (Facade): the page, its data, its operations, and a proxy to the two debugger services.

Bound to loopback only; Tailscale puts https in front of it. A write needs the app's own header (so another web
page cannot send one) and a Host this app knows (so a rebound name cannot reach it). Operations run as ADW
subprocesses (Proxy to the Command), so every one is a traced run.
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Container
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from typing import Protocol
from urllib.parse import parse_qs, urlsplit

from pydantic import ValidationError

from ..kit import REPO, Kit, build
from ..models import Answer
from ..viewer_control import SelectionStore, selectable_folders
from .components import CurrentNoteSnapshot, component_events, current_note, wait_for_note_change, watch_notes
from .images import GALLERY_ROUTE, IMAGE_PREFIX, IMAGE_ROOT, gallery, image_bytes
from .live_tunnel import LIVE_ROUTE, carry, open_upstream
from .picture_viewer import CATALOG_ROUTE, PICTURE_PREFIX, VIEWER_ROUTE, equipment_folders, picture_bytes

STATIC = Path(__file__).resolve().parent / "static"
FILES = {VIEWER_ROUTE: ("picture_viewer.html", "text/html; charset=utf-8"),
         "/picture_viewer.js": ("picture_viewer.js", "text/javascript"),
         "/picture_viewer.css": ("picture_viewer.css", "text/css"),
         "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/app.css": ("app.css", "text/css"), "/current-note.js": ("current-note.js", "text/javascript")}
COMPONENT_STREAM = "/dad/api/components"
CURRENT_NOTE_DATA = "/dad/api/current-note"
SHARED_ROOT = REPO / "agent_bridge/shared_dev/snapshot/realtime-monitor-kit/abstract"
SHARED_PREFIX = "/dad/shared/monitor/"
SHARED_MODULES = {
    SHARED_PREFIX + name: SHARED_ROOT / name
    for name in (
        "monitors/fetch/monitor-fetch-runner.js",
        "monitors/fetch/fetch-runner.interface.js",
        "monitors/fetch/fetch-runner.js",
        "monitors/fetch/backoff-fetch-runner.js",
        "monitors/fetch/dedup-fetch-runner.js",
        "monitors/fetch/last-good-fetch-runner.js",
        "monitors/sources/poll-scheduler.js",
        "not-implemented.js",
    )
}
OPERATIONS = ("hello", "note", "plan")
MAX_JSON, MAX_AUDIO = 2_000_000, 25_000_000


class IOperationRunner(Protocol):
    def run(self, name: str, args: dict) -> Answer: ...


class AdwSubprocessRunner:
    def run(self, name: str, args: dict) -> Answer:
        script = REPO / "adws" / f"adw_dad_home_{name}.py"
        try:
            done = subprocess.run([sys.executable, str(script), "--args", "-"], cwd=REPO, input=json.dumps(args),
                                  capture_output=True, text=True, timeout=700)
            return Answer.model_validate_json(done.stdout.strip().splitlines()[-1])
        except (OSError, subprocess.TimeoutExpired, IndexError, ValueError) as error:
            return Answer(ok=False, line=f"the ADW gave no answer: {type(error).__name__}")


@dataclass(frozen=True)
class Reply:
    status: int
    content_type: str
    body: bytes


def reply(body: object, status: int = 200) -> Reply:
    return Reply(status, "application/json", json.dumps(body, default=str).encode())


class App:
    def __init__(self, kit: Kit, adws: IOperationRunner, hosts: Container[str], inspector: str = "http://127.0.0.1:8790",
                 feed: str = "http://127.0.0.1:8765", *, image_root: Path = IMAGE_ROOT) -> None:
        self._kit, self._adws, self._hosts, self._inspector, self._feed = kit, adws, hosts, inspector, feed
        self._image_root = image_root
        self._viewer_state = SelectionStore(kit.settings.picture_viewer_state)
        self._streams = BoundedSemaphore(32)

    def allows_host(self, host: str) -> bool:
        return host.split(":")[0] in self._hosts

    def stream_components(self, handler: BaseHTTPRequestHandler) -> None:
        if not self._streams.acquire(blocking=False):
            handler.send_error(503)
            return
        started = False
        try:
            with watch_notes(self._kit.settings.home / "notes") as fd:
                handler.connection.settimeout(10)
                handler.send_response(200)
                handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
                handler.send_header("Cache-Control", "no-store, no-transform")
                handler.send_header("X-Content-Type-Options", "nosniff")
                handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
                handler.send_header("X-Accel-Buffering", "no")
                handler.send_header("Connection", "close")
                handler.close_connection = True
                started = True
                handler.end_headers()
                handler.wfile.write(b"retry: 750\n\n")
                filename = os.fsencode(f"{self._kit.settings.current_note_id}.json")
                events = component_events(
                    lambda: [self._current_note_component().model_dump()],
                    lambda timeout: wait_for_note_change(fd, filename, timeout),
                )
                for event, payload in events:
                    frame = f"event: {event}\ndata: {json.dumps(payload)}\n\n" if event else ": heartbeat\n\n"
                    handler.wfile.write(frame.encode("utf-8"))
        except (OSError, ValueError):
            if not started:
                handler.send_error(503)
        finally:
            self._streams.release()

    def stream_debugger(self, handler: BaseHTTPRequestHandler, query: str) -> None:
        if not self._streams.acquire(blocking=False):
            handler.send_error(503)
            return
        handler.close_connection = True
        try:
            upstream = open_upstream(self._inspector, query, handler.headers)
        except OSError:
            self._streams.release()
            handler.send_error(502)
            return
        try:
            with upstream:
                carry(handler.connection, upstream)
        except OSError:
            pass                                # one end left; the page reconnects from its own cursor
        finally:
            self._streams.release()

    def get(self, host: str, path: str, query: str) -> Reply:
        if not self.allows_host(host):
            return reply({"error": "unknown host"}, 421)
        if path in FILES:
            name, kind = FILES[path]
            body = (STATIC / name).read_bytes()
            if path == "/":
                # Static JS is read from disk even by the old process. Advertise the route only here.
                marker = (f'<meta name="dad-home-images" content="{GALLERY_ROUTE}">'
                          f'<meta name="dad-home-picture-viewer" content="{VIEWER_ROUTE}">').encode("ascii")
                body = body.replace(b"</head>", marker + b"\n</head>", 1)
            return Reply(200, kind, body)
        if path in SHARED_MODULES:
            try:
                return Reply(200, "text/javascript", SHARED_MODULES[path].read_bytes())
            except FileNotFoundError:
                return reply({"error": "shared module unavailable"}, 404)
        if path == CURRENT_NOTE_DATA:
            return reply(self._current_note_component().model_dump())
        if path == "/current-note":
            return self._current_note()
        if path == CATALOG_ROUTE:
            try:
                folders = selectable_folders(equipment_folders(self._image_root))
                selection = self._viewer_state.read()
                return reply({"folders": [folder.model_dump(exclude_none=True) for folder in folders],
                              "selection": selection.model_dump() if selection else None})
            except (OSError, ValidationError):
                return reply({"error": "Equipment folders are unavailable."}, 503)
        if path.startswith(PICTURE_PREFIX):
            image = picture_bytes(self._image_root, path.removeprefix(PICTURE_PREFIX))
            return Reply(200, *image) if image else reply({"error": "not found"}, 404)
        if path == GALLERY_ROUTE:
            return Reply(200, "text/html; charset=utf-8", gallery(self._image_root, STATIC / "images.html"))
        if path.startswith(IMAGE_PREFIX):
            image = image_bytes(self._image_root, path.removeprefix(IMAGE_PREFIX))
            return Reply(200, *image) if image else reply({"error": "not found"}, 404)
        if path == "/dad/api/notes":
            return reply([n.model_dump() for n in self._kit.notes.list()])
        if path == "/dad/api/plan":
            return reply([i.model_dump() for i in self._kit.plan.list()])
        if path == "/dad/api/activity":
            return self._activity(parse_qs(query))
        if path.startswith("/dad/api/page/"):
            return self._page(path.rsplit("/", 1)[1], parse_qs(query).get("trace") == ["1"])
        if path in ("/api/adw-debugger/feed", "/api/adw-debugger/run"):
            return self._proxy(self._feed, path, query)
        if path.startswith("/vendor/adw-run-sequence/"):
            return self._proxy(self._inspector, path, query)
        if path.startswith("/od/"):
            return self._object_debugger(path[3:], query)
        return reply({"error": "not found"}, 404)

    def _current_note_component(self) -> CurrentNoteSnapshot:
        return current_note(self._kit.notes.read, self._kit.settings.current_note_id)

    def _current_note(self) -> Reply:
        snapshot = self._current_note_component()
        data = snapshot.data
        title = escape(data.title) if data else ""
        text = escape(data.text) if data else ""
        page = (STATIC / "current-note.html").read_text(encoding="utf-8").format(
            title=title, text=text, revision=escape(snapshot.revision), note_hidden="" if data else " hidden",
            missing_hidden=" hidden" if data else "")
        return Reply(200, "text/html; charset=utf-8", page.encode("utf-8"))

    def post(self, host: str, marked: bool, path: str, body: bytes) -> Reply:
        if not self.allows_host(host) or not marked:
            return reply({"error": "refused"}, 403)
        if path == "/dad/api/transcribe":
            return self._transcribe(body)
        name = path.removeprefix("/dad/api/op/")
        if name not in OPERATIONS or len(body) > MAX_JSON:
            return reply({"error": "not an operation of this app"}, 404)
        try:
            args = json.loads(body or b"{}")
        except ValueError:
            return reply({"error": "not JSON"}, 400)
        if not isinstance(args, dict):
            return reply({"error": "not an object"}, 400)
        return reply(self._adws.run(name, args).model_dump())

    def _activity(self, query: dict[str, list[str]]) -> Reply:
        task, after = query.get("task", [""])[0], query.get("after", [""])[0]
        try:
            read = self._kit.activity.read(task, int(after) if after else None)
        except ValueError as error:
            return reply({"error": str(error)[:200]}, 400)
        if query.get("trace") == ["1"]:         # opening a row is a run; the polls that follow are not
            return reply(self._adws.run("activity", {"task": task}).model_dump())
        return reply(Answer(ok=True, line="read", data=read).model_dump())

    def _page(self, name: str, trace: bool) -> Reply:
        source = self._kit.sources.get(name)
        if source is None:
            return reply({"error": "no such page"}, 404)
        if trace:                               # opening a page or pressing Refresh is a run; auto-refresh is not
            return reply(self._adws.run(name, {}).model_dump())
        return reply(Answer(ok=True, line="read", data=source.read().model_dump()).model_dump())

    def _transcribe(self, audio: bytes) -> Reply:
        if not 0 < len(audio) <= MAX_AUDIO:
            return reply({"error": "no recording, or too large"}, 400)
        folder = self._kit.settings.audio
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{secrets.token_hex(8)}.audio"
        path.write_bytes(audio)
        answer = self._adws.run("transcribe", {"audio": path.name})
        if answer.ok:
            path.unlink(missing_ok=True)        # a failed one is kept, so the words are not lost
        else:
            answer.line += f" (the recording is kept as {path.name})"
        return reply(answer.model_dump())

    def _object_debugger(self, path: str, query: str) -> Reply:
        answer = self._proxy(self._inspector, path, query)
        if path == "/object-debugger.html" and answer.status == 200:
            return Reply(200, answer.content_type,
                         answer.body.replace(b'data_source_location=""', b'data_source_location="/od"'))
        return answer

    @staticmethod
    def _proxy(base: str, path: str, query: str) -> Reply:
        try:
            with urllib.request.urlopen(base + path + (f"?{query}" if query else ""), timeout=15) as upstream:
                return Reply(upstream.status, upstream.headers.get("Content-Type", "application/octet-stream"),
                             upstream.read())
        except urllib.error.HTTPError as error:
            return Reply(error.code, "application/json", error.read())
        except OSError as error:
            return reply({"ok": False, "error": f"a service on this computer did not answer: {error}"}, 502)


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:               # noqa: N802
            url = urlsplit(self.path)
            host = self.headers.get("Host", "")
            if url.path in (COMPONENT_STREAM, CURRENT_NOTE_DATA, CATALOG_ROUTE) and app.allows_host(host):
                if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
                    return self._send(reply({"error": "refused"}, 403))
                if url.path == COMPONENT_STREAM:
                    return app.stream_components(self)
            if url.path == LIVE_ROUTE and app.allows_host(host):
                return app.stream_debugger(self, url.query)
            self._guarded(lambda: app.get(host, url.path, url.query))

        def do_POST(self) -> None:              # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_AUDIO:
                return self._send(reply({"error": "too large"}, 413))
            body = self.rfile.read(length)
            self._guarded(lambda: app.post(self.headers.get("Host", ""), self.headers.get("X-Dad-Home") == "1",
                                           urlsplit(self.path).path, body))

        def _guarded(self, answer) -> None:
            try:
                result = answer()
            except Exception as error:          # noqa: BLE001 -- one broken route reports; the app stays up
                result = reply({"error": f"{type(error).__name__}: {error}"[:300]}, 500)
            self._send(result)

        def _send(self, result: Reply) -> None:
            self.send_response(result.status)
            self.send_header("Content-Type", result.content_type)
            self.send_header("Content-Length", str(len(result.body)))
            self.send_header("Cache-Control", "no-store")
            path = urlsplit(self.path).path
            is_gallery = path == GALLERY_ROUTE or path.startswith(IMAGE_PREFIX)
            is_viewer = path in (VIEWER_ROUTE, CATALOG_ROUTE) or path.startswith(PICTURE_PREFIX)
            if path == CURRENT_NOTE_DATA or is_gallery or is_viewer:
                self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if path == VIEWER_ROUTE:
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; "
                                 "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            if is_gallery:
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; img-src 'self'; style-src 'self'; frame-ancestors 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(result.body)

        def log_message(self, *args: object) -> None:
            pass

    return Handler


def serve(hosts: Container[str]) -> None:
    kit = build()
    app = App(kit, AdwSubprocessRunner(), hosts)
    ThreadingHTTPServer(("127.0.0.1", kit.settings.port), make_handler(app)).serve_forever()
