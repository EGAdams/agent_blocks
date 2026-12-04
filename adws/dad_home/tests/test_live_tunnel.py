"""The debugger's live route reaches the inspector, with the browser's Host and Origin unchanged."""
import socket
import tempfile
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from dad_home.kit import Settings, build
from dad_home.web.server import App, make_handler


class LiveTunnelTest(unittest.TestCase):
    def setUp(self):
        self.inspector = socket.create_server(("127.0.0.1", 0))
        self.inspector.settimeout(5)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        kit = build(Settings(Path(folder.name)))
        app = App(kit, None, {"dad.test"}, f"http://127.0.0.1:{self.inspector.getsockname()[1]}")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.inspector.close)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, host):
        client = socket.create_connection(self.server.server_address, timeout=5)
        self.addCleanup(client.close)
        client.sendall((f"GET /od/api/live?after_seq=7 HTTP/1.1\r\nHost: {host}\r\nOrigin: https://{host}\r\n"
                        "Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: a2V5\r\nCookie: secret\r\n\r\n").encode())
        return client

    def test_bytes_pass_both_ways(self):
        client = self.ask("dad.test")
        upstream, _ = self.inspector.accept()
        with upstream:
            upstream.settimeout(5)
            head = upstream.recv(4096).decode()
            self.assertTrue(head.startswith("GET /api/live?after_seq=7 HTTP/1.1\r\n"), head)
            self.assertIn("Host: dad.test\r\n", head)
            self.assertIn("Origin: https://dad.test\r\n", head)
            self.assertNotIn("Cookie", head)
            upstream.sendall(b"HTTP/1.1 101 ok\r\n\r\nevent")
            self.assertTrue(client.recv(4096).endswith(b"event"))
            client.sendall(b"ack")
            self.assertEqual(upstream.recv(16), b"ack")

    def test_unknown_host_never_reaches_the_inspector(self):
        self.assertIn(b"421", self.ask("evil.test").recv(64))
        self.inspector.settimeout(0.3)
        with self.assertRaises(TimeoutError):
            self.inspector.accept()


if __name__ == "__main__":
    unittest.main()
