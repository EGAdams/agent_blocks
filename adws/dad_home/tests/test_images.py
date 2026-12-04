from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from dad_home.kit import Settings, build
from dad_home.web.server import App, make_handler

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRZkAAAAASUVORK5CYII="
)


class ImagesHttpTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.images = self.home / "images"
        self.images.mkdir()
        app = App(build(Settings(self.home)), None, {"localhost"}, image_root=self.images)
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.port = server.server_port

    def request(self, path, method="GET", **headers):
        with closing(HTTPConnection("localhost", self.port, timeout=2)) as connection:
            connection.request(method, path, headers=headers)
            response = connection.getresponse()
            return response.status, response.headers, response.read()

    def test_renders_fresh_gallery_and_opens_full_image(self):
        self.assertIn(b"No images yet.", self.request("/images")[2])
        folder = self.images / "equipment"
        folder.mkdir()
        image = folder / "Mic & <stand>.PNG"
        image.write_bytes(PNG)
        url = "/images/file/equipment/Mic%20%26%20%3Cstand%3E.PNG"
        status, headers, page = self.request("/images")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn(b'href="/images">Refresh images', page)
        self.assertIn(f'href="{url}"><img src="{url}"'.encode(), page)
        self.assertIn(b"Mic &amp; &lt;stand&gt;.PNG", page)
        status, headers, body = self.request(url)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/png")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(body, PNG)
        image.unlink()
        self.assertIn(b"No images yet.", self.request("/images")[2])
        self.assertEqual(self.request(url)[0], 404)

    def test_rejects_escapes_links_non_images_and_nonregular_files(self):
        outside = self.home / "outside.png"
        outside.write_bytes(PNG)
        (self.images / "link.png").symlink_to(outside)
        (self.images / "escape").symlink_to(self.home, target_is_directory=True)
        (self.images / "fake.png").write_text("<script>alert(1)</script>")
        (self.images / "vector.svg").write_text("<svg/>")
        (self.images / "folder.png").mkdir()
        os.mkfifo(self.images / "pipe.png")
        (self.images / "hard.png").hardlink_to(outside)
        for name in ("../outside.png", "%2e%2e/outside.png", "..%2foutside.png", "/outside.png",
                     "escape/outside.png", "link.png", "hard.png", "fake.png", "vector.svg",
                     "folder.png", "pipe.png", "%00.png"):
            with self.subTest(name=name):
                self.assertEqual(self.request(f"/images/file/{name}")[0], 404)
        self.assertIn(b"No images yet.", self.request("/images")[2])
        self.images.rename(self.home / "original")
        self.images.symlink_to(self.home, target_is_directory=True)
        self.assertEqual(self.request("/images/file/outside.png")[0], 404)
        self.assertIn(b"No images yet.", self.request("/images")[2])

    def test_existing_host_check_read_only_route_and_dashboard_link(self):
        (self.images / "one.png").write_bytes(PNG)
        for path in ("/images", "/images/file/one.png"):
            self.assertEqual(self.request(path, Host="foreign.invalid")[0], 421)
            self.assertEqual(self.request(path, method="POST", **{"X-Dad-Home": "1"})[0], 404)
        status, _, script = self.request("/app.js")
        self.assertEqual(status, 200)
        self.assertIn(b'<meta name="dad-home-images" content="/images">', self.request("/")[2])
        self.assertRegex(
            script,
            rb'\.append\(el\("a", \{ href: images.content, textContent: "Images"',
        )


    def test_viewer_page_tab_and_catalog(self):
        equipment = self.images / "church_audio_equipment"
        speaker1 = equipment / "Speaker_1"
        speaker2 = equipment / "Speaker_2"
        speaker1.mkdir(parents=True)
        speaker2.mkdir()
        (speaker1 / "Photo 10.png").write_bytes(PNG)
        (speaker1 / "Photo 2 & stand.png").write_bytes(PNG)
        (speaker1 / "archive.zip").write_bytes(PNG)
        (self.images / "unrelated.png").write_bytes(PNG)
        (equipment / "Link").symlink_to(speaker1, target_is_directory=True)
        direct = "/picture_viewer.html?folder=church_audio_equipment%2FSpeaker_2"
        status, headers, page = self.request(direct)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/html; charset=utf-8")
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        self.assertIn(b'aria-label="Next image"', page)
        self.assertIn(b'dad-home-picture-viewer" content="/picture_viewer.html"', self.request("/")[2])
        self.assertIn(b'textContent: "Picture Viewer"', self.request("/app.js")[2])
        self.assertEqual(self.request("/current-note")[0], 200)

        def read_catalog():
            status, _, body = self.request("/dad/api/picture-viewer")
            self.assertEqual(status, 200)
            return json.loads(body)["folders"]

        self.assertEqual(self.request("/dad/api/picture-viewer", **{"Sec-Fetch-Site": "cross-site"})[0], 403)
        first, second = read_catalog()
        self.assertEqual(first["label"], "Speaker 1")
        self.assertEqual(second["path"], "church_audio_equipment/Speaker_2")
        self.assertEqual(second["images"], [])
        names = [picture["name"] for picture in first["images"]]
        self.assertEqual(names, ["Photo 2 & stand.png", "Photo 10.png"])
        url = first["images"][0]["url"]
        self.assertIn("Photo%202%20%26%20stand.png", url)
        status, headers, body = self.request(url)
        self.assertEqual((status, headers["Content-Type"], body), (200, "image/png", PNG))
        (speaker2 / "New.png").write_bytes(PNG)
        self.assertEqual(read_catalog()[1]["images"][0]["name"], "New.png")

        for path in ("/picture_viewer.html", "/dad/api/picture-viewer", url):
            self.assertEqual(self.request(path, Host="foreign.invalid")[0], 421)
        for name in ("%2e%2e/unrelated.png", "Speaker_1/%2e%2e%2fPhoto.png",
                     "Speaker_1/archive.zip", "Link/Photo%2010.png", "unrelated.png"):
            self.assertEqual(self.request("/dad/picture-viewer/file/" + name)[0], 404)
        equipment.rename(self.images / "moved")
        self.assertEqual(self.request("/dad/api/picture-viewer")[0], 503)
