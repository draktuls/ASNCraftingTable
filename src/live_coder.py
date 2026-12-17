"""ASN Crafting Table GUI for LTE, NB-IoT, 5G NR and UMTS RRC UPER codecs."""
from __future__ import annotations

import json
import hashlib
import argparse
import ipaddress
from pathlib import Path
import socket
import sys
import threading
from collections import OrderedDict
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = 8765
MAX_BODY = 2 * 1024 * 1024
CODEC_LOCK = threading.Lock()
WEB_ASSETS = {"index.html", "style.css", "app.js", "crafting-table.svg"}
API_CACHE_MAX_BYTES = 16 * 1024 * 1024
API_CACHE_MAX_ENTRIES = 24
_API_RESPONSE_CACHE = OrderedDict()
_API_RESPONSE_CACHE_BYTES = 0


def parse_host(value):
    """Accept an IP literal or the localhost convenience name."""
    if value.lower() == "localhost":
        return HOST
    try:
        address = ipaddress.ip_address(value)
        if getattr(address, "scope_id", None):
            raise ValueError("Scoped IPv6 addresses are not supported")
        return str(socket_ip(str(address)))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("host must be an IPv4 or IPv6 address or localhost") from exc


def url_host(address):
    return f"[{address}]" if ":" in address else address


def socket_ip(value):
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


class IPv6HTTPServer(ThreadingHTTPServer):
    address_family = socket.AF_INET6


def create_server(host, port):
    server_class = IPv6HTTPServer if ":" in host else ThreadingHTTPServer
    return server_class((host, port), Handler)


def browser_url(host, port):
    address = ipaddress.ip_address(host)
    if address.is_unspecified:
        host = "::1" if address.version == 6 else HOST
    return f"http://{url_host(host)}:{port}/"


def _clear_api_response_cache():
    global _API_RESPONSE_CACHE_BYTES
    with CODEC_LOCK:
        _API_RESPONSE_CACHE.clear()
        _API_RESPONSE_CACHE_BYTES = 0


def app_root() -> Path:
    # PyInstaller extracts bundled resources to _MEIPASS for the process lifetime.
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / "src" / "live_coder_web"


class Handler(BaseHTTPRequestHandler):
    server_version = "ASN-Crafting-Table/1"
    sys_version = ""

    def log_message(self, fmt, *args):
        print("[local-gui] " + (fmt % args))

    def _send(self, status: int, payload: bytes, content_type: str, *, cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status: int, value):
        self._send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _local_request(self):
        port = self.server.server_port
        # The accepted socket identifies the destination address even when
        # listening on a wildcard. Restrict Host to that address to prevent
        # DNS rebinding, and allow localhost only for loopback connections.
        local = socket_ip(self.connection.getsockname()[0])
        client = socket_ip(self.client_address[0])
        if local.is_loopback and not client.is_loopback:
            self._json(403, {"error": "Local connections only"})
            return False
        names = {url_host(str(local))}
        if local.is_loopback:
            names.add("localhost")
        hosts = {f"{name}:{port}" for name in names}
        if port == 80:
            hosts.update(names)
        host_headers = self.headers.get_all("Host", [])
        if len(host_headers) != 1 or host_headers[0].lower() not in hosts:
            self._json(403, {"error": "Invalid host"})
            return False
        origins = self.headers.get_all("Origin", [])
        if origins and (len(origins) != 1 or origins[0].lower() != f"http://{host_headers[0].lower()}"):
            self._json(403, {"error": "Cross-origin requests are not allowed"})
            return False
        return True

    def do_GET(self):
        if not self._local_request():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            return self._json(200, {"status": "ok"})
        if path == "/api/types":
            from live_coder_codec import types
            release = parse_qs(parsed.query).get("schema_release", ["r19"])[0]
            try:
                with CODEC_LOCK:
                    inventory = types(release)
                return self._json(200, {"types": inventory})
            except Exception as exc:
                return self._json(400, {"error": str(exc)[:800]})
        if path == "/api/examples":
            from live_coder_examples import search_examples
            try:
                query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=6)
                result = search_examples(
                    query=query.get("query", [""])[0],
                    schema_release=query.get("schema_release", [None])[0],
                    offset=int(query.get("offset", ["0"])[0]),
                    limit=int(query.get("limit", ["100"])[0]),
                )
                return self._json(200, result)
            except Exception as exc:
                return self._json(400, {"error": str(exc)[:800] or "Invalid example search"})
        if path == "/api/example":
            from live_coder_examples import load_example
            try:
                query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=2)
                identifiers = query.get("id", [])
                if len(identifiers) != 1:
                    raise ValueError("id is required exactly once")
                return self._json(200, load_example(identifiers[0]))
            except KeyError:
                return self._json(404, {"error": "Example not found"})
            except Exception as exc:
                return self._json(400, {"error": str(exc)[:800] or "Invalid example request"})
        if path == "/":
            path = "/index.html"
        # Serve only the expected static front-end assets.
        if path.lstrip("/") not in WEB_ASSETS:
            return self._send(404, b"Not found", "text/plain; charset=utf-8")
        root = app_root().resolve()
        candidate = (root / path.lstrip("/")).resolve()
        if root not in candidate.parents or not candidate.is_file():
            return self._send(404, b"Not found", "text/plain; charset=utf-8")
        mime = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}.get(candidate.suffix.lower(), "application/octet-stream")
        try:
            return self._send(200, candidate.read_bytes(), mime)
        except OSError:
            return self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        global _API_RESPONSE_CACHE_BYTES
        if not self._local_request():
            return
        if self.path not in ("/api/encode", "/api/decode", "/api/edit"):
            return self._json(404, {"error": "Unknown endpoint"})
        if self.headers.get_content_type() != "application/json":
            return self._json(415, {"error": "Content-Type must be application/json"})
        try:
            size = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            size = -1
        if size < 0 or size > MAX_BODY:
            return self._json(413, {"error": "Request body must be between 0 and 2 MiB"})
        try:
            raw_body = self.rfile.read(size)
            data = json.loads(raw_body.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
        except Exception as exc:
            return self._json(400, {"error": str(exc)[:800] or "Invalid request"})

        key_material = self.path.encode("ascii") + b"\0" + raw_body
        digest = hashlib.sha256(key_material).hexdigest()
        # CODEC_LOCK already serializes pycrate work. Holding it from lookup
        # through response creation also coalesces identical requests.
        with CODEC_LOCK:
            cached = _API_RESPONSE_CACHE.get(digest)
            if cached is not None:
                _API_RESPONSE_CACHE.move_to_end(digest)
                payload = cached[0]
                error = None
            else:
                try:
                    result = self._process_codec_request(data)
                    payload = json.dumps(result, ensure_ascii=False,
                                         separators=(",", ":")).encode("utf-8")
                    error = None
                except Exception as exc:
                    payload = None
                    error = str(exc)[:800] or "Invalid request"
                if error is None:
                    entry_size = len(digest) + len(payload)
                    if (len(key_material) <= API_CACHE_MAX_BYTES and
                            entry_size <= API_CACHE_MAX_BYTES):
                        while _API_RESPONSE_CACHE and (
                                _API_RESPONSE_CACHE_BYTES + entry_size > API_CACHE_MAX_BYTES or
                                len(_API_RESPONSE_CACHE) >= API_CACHE_MAX_ENTRIES):
                            _, (_, removed_size) = _API_RESPONSE_CACHE.popitem(last=False)
                            _API_RESPONSE_CACHE_BYTES -= removed_size
                        _API_RESPONSE_CACHE[digest] = (payload, entry_size)
                        _API_RESPONSE_CACHE_BYTES += entry_size
        if error is not None:
            return self._json(400, {"error": error})
        return self._send(200, payload, "application/json; charset=utf-8")

    def _process_codec_request(self, data):
        from live_coder_codec import encode, decode
        release = data.get("schema_release", "r19")
        if not isinstance(release, str):
            raise ValueError("schema_release must be a string")
        for key in ("type", "module"):
            if key in data and data[key] is not None and not isinstance(data[key], str):
                raise ValueError(f"{key} must be a string")
        if self.path == "/api/encode":
            if not isinstance(data.get("text"), str):
                raise ValueError("text must be a string")
            return encode(data.get("text", ""), type_name=data.get("type"), module=data.get("module"), schema_release=release)
        if self.path == "/api/decode":
            if not isinstance(data.get("hex"), str):
                raise ValueError("hex must be a string")
            if not isinstance(data.get("type"), str) or not data["type"]:
                raise ValueError("type is required for decoding")
            return decode(data.get("hex", ""), type_name=data.get("type"), module=data.get("module"), schema_release=release)
        from live_coder_codec import edit
        has_text = "text" in data
        has_hex = "hex" in data
        if has_text == has_hex:
            raise ValueError("provide exactly one of text or hex")
        if has_text and not isinstance(data["text"], str):
            raise ValueError("text must be a string")
        if has_hex and not isinstance(data["hex"], str):
            raise ValueError("hex must be a string")
        type_name = data.get("type") or None
        if has_hex and not type_name:
            raise ValueError("type is required when editing hexadecimal input")
        if not isinstance(data.get("path"), str) or not data["path"]:
            raise ValueError("path must be a non-empty string")
        if not isinstance(data.get("value"), str):
            raise ValueError("value must be a string")
        return edit(
            text=data.get("text"), hex_text=data.get("hex"),
            type_name=type_name, module=data.get("module"),
            schema_release=release, path=data["path"], value=data["value"],
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", "--ip", type=parse_host, default=HOST,
                        help="bind IPv4 or IPv6 address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=PORT, help="TCP port (0 selects an ephemeral port)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    try:
        server = create_server(args.host, args.port)
    except OSError as exc:
        print(f"Could not start ASN Crafting Table on {url_host(args.host)}:{args.port}: {exc}")
        return 2
    url = browser_url(args.host, server.server_port)
    server.daemon_threads = True
    print(f"ASN Crafting Table is running at {url}", flush=True)
    if ipaddress.ip_address(args.host).is_unspecified:
        remote_host = "[<server-ipv6>]" if ":" in args.host else "<server-ip>"
        print(f"Listening on all interfaces. From another device open http://{remote_host}:{server.server_port}/", flush=True)
    if not ipaddress.ip_address(args.host).is_loopback:
        print("Network access is enabled. Use a trusted network. Close this window to stop it.", flush=True)
    else:
        print("This app processes data on this computer only. Close this window to stop it.", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
