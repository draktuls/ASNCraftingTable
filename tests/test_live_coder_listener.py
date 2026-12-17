"""Exercise the Live command-line listener and its local HTTP interface."""
from contextlib import contextmanager
from email.message import Message
from pathlib import Path
from queue import Empty, Queue
import re
import socket
import subprocess
import sys
from threading import Thread
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import live_coder


SCRIPT = Path(__file__).resolve().parents[1] / "src" / "live_coder.py"
urlopen = build_opener(ProxyHandler({})).open


@contextmanager
def listener(*args):
    process = subprocess.Popen([sys.executable, str(SCRIPT), "--no-browser", *args],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = Queue()
    reader = Thread(target=lambda: lines.put(process.stdout.readline()), daemon=True)
    reader.start()
    try:
        try:
            line = lines.get(timeout=20)
        except Empty:
            raise AssertionError("Live listener did not start within 20 seconds") from None
        match = re.search(r"http://[^\s]+/", line)
        if not match:
            raise AssertionError(f"Live listener failed to start: {line!r}")
        yield match.group(0)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
        reader.join(timeout=1)
        process.stdout.close()


class LiveListenerTests(unittest.TestCase):
    def test_network_client_with_matching_destination_and_origin(self):
        handler = live_coder.Handler.__new__(live_coder.Handler)
        handler.server = mock.Mock(server_port=8765)
        handler.connection = mock.Mock()
        handler.connection.getsockname.return_value = ("192.0.2.10", 8765)
        handler.client_address = ("192.0.2.20", 50000)
        handler.headers = Message()
        handler.headers["Host"] = "192.0.2.10:8765"
        handler.headers["Origin"] = "http://192.0.2.10:8765"
        handler._json = mock.Mock()
        self.assertTrue(handler._local_request())
        handler._json.assert_not_called()
        handler.headers.replace_header("Host", "192.0.2.11:8765")
        self.assertFalse(handler._local_request())
        handler._json.assert_called_once_with(403, {"error": "Invalid host"})

    def assert_ui_available(self, base):
        with urlopen(base + "api/health", timeout=10) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'"ok"', response.read())
        with urlopen(base, timeout=10) as response:
            self.assertEqual(response.status, 200)
            page = response.read()
            self.assertIn(b"<title>ASN Crafting Table</title>", page)
            self.assertIn(b'href="/crafting-table.svg"', page)
            self.assertIn(b'src="/crafting-table.svg"', page)
            self.assertIn("img-src 'self'", response.headers["Content-Security-Policy"])
        with urlopen(base + "crafting-table.svg", timeout=10) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "image/svg+xml")
            self.assertIn(b"<svg ", response.read())
            self.assertEqual(response.headers["Server"].strip(), "ASN-Crafting-Table/1")
        with urlopen(base + "app.js", timeout=10) as response:
            self.assertEqual(response.status, 200)
            self.assertTrue(response.read())
        request = Request(base + "api/health", headers={"Origin": "http://example.invalid"})
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 403)

    def test_default_host_and_ephemeral_port(self):
        with listener("--port", "0") as base:
            self.assertRegex(base, r"^http://127\.0\.0\.1:[1-9][0-9]*/$")
            self.assert_ui_available(base)

    def test_configured_host_and_ip_alias(self):
        for option in ("--host", "--ip"):
            with self.subTest(option=option), listener(option, "127.0.0.2", "--port", "0") as base:
                self.assertRegex(base, r"^http://127\.0\.0\.2:[1-9][0-9]*/$")
                self.assert_ui_available(base)

    def test_localhost_and_ipv4_mapped_host_normalize(self):
        for value, expected in (("localhost", "127.0.0.1"),
                                ("::ffff:127.0.0.2", "127.0.0.2")):
            with self.subTest(value=value), listener("--host", value, "--port", "0") as base:
                self.assertTrue(base.startswith(f"http://{expected}:"))
                self.assert_ui_available(base)

    def test_wildcard_advertises_usable_loopback_url(self):
        with listener("--host", "0.0.0.0", "--port", "0") as base:
            self.assertRegex(base, r"^http://127\.0\.0\.1:[1-9][0-9]*/$")
            self.assert_ui_available(base)
            self.assert_ui_available(base.replace("127.0.0.1", "127.0.0.2"))

    def test_ipv6_loopback_when_available(self):
        try:
            with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as probe:
                probe.bind(("::1", 0))
        except OSError:
            self.skipTest("IPv6 loopback is unavailable")
        with listener("--host", "::1", "--port", "0") as base:
            self.assertRegex(base, r"^http://\[::1\]:[1-9][0-9]*/$")
            self.assert_ui_available(base)

    def test_invalid_ip_is_rejected(self):
        for address in ("invalid", "999.999.999.999"):
            with self.subTest(address=address):
                result = subprocess.run([sys.executable, str(SCRIPT), "--ip", address],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--host", result.stderr)

    def test_invalid_port_is_rejected(self):
        for port in ("-1", "65536", "invalid"):
            with self.subTest(port=port):
                result = subprocess.run([sys.executable, str(SCRIPT), "--port", port],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertIn("--port", result.stderr)


if __name__ == "__main__":
    unittest.main()
