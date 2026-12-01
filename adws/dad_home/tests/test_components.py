"""Current Note stream reads the selected note after atomic store writes."""
import json
import os
import select
import tempfile
import unittest
from dataclasses import replace
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from dad_home.kit import Settings, build
from dad_home.stores import FileNoteStore
from dad_home.web.components import component_events, current_note, wait_for_note_change, watch_notes

from dad_home.web.server import App, SHARED_MODULES, make_handler


class ComponentStreamTest(unittest.TestCase):
    def test_snapshot_updates_and_resync(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = home / "notes"
            writer = FileNoteStore(folder)
            selected = writer.create("Selected", "<b>Initial</b>")
            other = writer.create("Other", "Private unrelated text")
            config = replace(Settings(home), current_note_id=selected.note_id)
            kit = build(config)

            filename = os.fsencode(f"{selected.note_id}.json")

            def read_components() -> list[dict]:
                return [current_note(kit.notes.read, selected.note_id).model_dump()]

            with watch_notes(folder) as fd:
                events = component_events(
                    read_components, lambda timeout: wait_for_note_change(fd, filename, timeout),
                )
                self.assertEqual(next(events), ("snapshot", {"version": 1, "components": [{
                    "id": "current-note", "revision": selected.revision,
                    "data": {"title": selected.title, "text": selected.text},
                }]}))
                writer.save(other.model_copy(update={"text": "Still unrelated"}))
                changed = writer.save(selected.model_copy(update={"text": "Updated\n<&>"}))
                self.assertTrue(select.select([fd], [], [], 0.75)[0])
                self.assertEqual(next(events), ("update", {"version": 1, "components": [{
                    "id": "current-note", "revision": changed.revision,
                    "data": {"title": changed.title, "text": changed.text},
                }]}))

            writer.trash(changed.note_id, changed.revision)
            with watch_notes(folder) as fd:
                events = component_events(
                    read_components, lambda timeout: wait_for_note_change(fd, filename, timeout),
                )
                self.assertEqual(next(events), ("snapshot", {"version": 1, "components": [{
                    "id": "current-note", "revision": "missing", "data": None,
                }]}))
                writer.restore(changed.note_id)
                self.assertEqual(next(events)[1]["components"][0]["revision"], changed.revision)

    def test_stream_accepts_independent_component_and_change_sources(self):
        components = iter([
            [{"id": "first", "revision": "1"}, {"id": "second", "revision": "1"}],
            [{"id": "first", "revision": "1"}, {"id": "second", "revision": "2"}],
        ])
        events = component_events(lambda: next(components), lambda timeout: True)
        self.assertEqual(next(events), ("snapshot", {"version": 1, "components": [
            {"id": "first", "revision": "1"}, {"id": "second", "revision": "1"},
        ]}))
        self.assertEqual(next(events), ("update", {"version": 1, "components": [
            {"id": "second", "revision": "2"},
        ]}))

class CurrentNoteHttpTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        self.writer = FileNoteStore(home / "notes")
        self.note = self.writer.create("<title>", "<script>text</script>")
        self.writer.create("Other", "Unrelated")
        kit = build(replace(Settings(home), current_note_id=self.note.note_id))
        app = App(kit, None, {"localhost"})
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.port = server.server_port

    def get(self, path, **headers):
        connection = HTTPConnection("localhost", self.port, timeout=2)
        self.addCleanup(connection.close)
        connection.request("GET", path, headers=headers)
        return connection.getresponse()

    def test_note_snapshot_is_fresh_selected_only_and_reports_unavailable(self):
        page = self.get("/current-note").read()
        self.assertIn(b"&lt;script&gt;text&lt;/script&gt;", page)
        self.assertIn(f'data-revision="{self.note.revision}"'.encode(), page)
        self.assertIn(b'<script type="module" src="/current-note.js">', page)
        route = "/dad/api/current-note"
        response = self.get(route)
        self.assertEqual(response.getheader("Cross-Origin-Resource-Policy"), "same-origin")
        self.assertEqual(json.load(response)["data"], {"title": "<title>", "text": "<script>text</script>"})
        changed = self.writer.save(self.note.model_copy(update={"text": "new"}))
        self.assertEqual(json.load(self.get(route))["data"]["text"], "new")
        self.writer.trash(changed.note_id, changed.revision)
        self.assertIsNone(json.load(self.get(route))["data"])
        page = self.get("/current-note").read()
        self.assertIn(b"The selected note is unavailable.", page)
        self.assertIn(b'data-revision="missing"', page)

    def test_snapshot_and_stream_are_host_and_same_origin_guarded(self):
        for route in ("/dad/api/current-note", "/dad/api/components"):
            with self.subTest(route=route):
                self.assertEqual(self.get(route, Host="foreign.invalid").status, 421)
                self.assertEqual(self.get(route, **{"Sec-Fetch-Site": "cross-site"}).status, 403)

    def test_serves_only_allowlisted_shared_modules(self):
        for route, source in SHARED_MODULES.items():
            with self.subTest(route=route):
                response = self.get(route)
                self.assertEqual(response.getheader("Content-Type"), "text/javascript")
                self.assertEqual(response.read(), source.read_bytes())
                self.assertEqual(self.get(route, Host="foreign.invalid").status, 421)
        self.assertEqual(self.get("/dad/shared/monitor/not-implemented.js").status, 200)
        for route in ("/dad/shared/monitor/monitors/display/monitor-view-updater.js",
                      "/dad/shared/monitor/../snapshot_manifest.json"):
            self.assertEqual(self.get(route).status, 404)
