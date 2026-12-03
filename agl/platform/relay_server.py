"""C2 relay: a small HTTP server on 127.0.0.1 that forwards every request to Ollama, unchanged except two:
chat requests bigger than the window are trimmed, and /api/show reports the real window. Replies stream back
as they arrive, so NDJSON streaming and tool calls pass through intact. It never changes Ollama's own settings.

The decisions arrive as callables (`trim`, `patch_show`) from the root relay.py, so this module holds only I/O.
The request hooks (`on_request`, `on_done`) get plain dicts; agl.core.requests turns them into log rows.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agl.core import requests
from agl.platform import http

HOST = "127.0.0.1"   # loopback only: the relay is never reachable from another machine
TIMEOUT = 600        # a long answer from a big model can take minutes
CHUNK = 8192
TAIL_BYTES = 64 * 1024  # the most of a reply the relay keeps: enough for the final object, never the whole body
PORT_MAX = 65535
SKIP_HEADERS = {"host", "content-length", "connection", "accept-encoding"}


class Tail:
    """The last TAIL_BYTES of a reply. Enough to find the final JSON object, and no more."""

    def __init__(self, limit=TAIL_BYTES):
        self.limit = limit
        self.data = b""

    def feed(self, chunk):
        self.data = (self.data + chunk)[-self.limit:]


class Relay(BaseHTTPRequestHandler):
    """One request. serve() binds upstream, window and the decisions on a subclass."""
    upstream = window = chat_paths = None
    trim = patch_show = loopback_host = log = None  # staticmethods set by serve()
    on_request = on_done = None                     # staticmethods set by serve(), or None

    def log_message(self, *args):  # quiet: our own log line says what matters
        pass

    def _forward(self, method):
        if not self.loopback_host(self.headers.get("Host")):
            self.send_error(403, "The relay answers only requests addressed to localhost or 127.0.0.1")
            return
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            self.send_error(411, "Send a Content-Length: the relay does not read chunked requests")
            return
        size = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(size) if size else None
        path = self.path.split("?", 1)[0]
        meta = requests.meta_for(path, data, self.headers.get("User-Agent"), time.monotonic())
        if data and path in self.chat_paths:
            data = self._trimmed(data)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in SKIP_HEADERS}
        tail = Tail()
        self._notify(self.on_request, meta)
        try:
            self._relay_reply(method, path, headers, data, meta, tail)
        finally:
            meta["end"] = time.monotonic()
            self._notify(self.on_done, meta, requests.last_object(tail.data))

    def _relay_reply(self, method, path, headers, data, meta, tail):
        try:
            resp = http.open_url(self.upstream + self.path, timeout=TIMEOUT, method=method, headers=headers,
                                 data=data)
        except http.ANSWERED_ERRORS as exc:
            resp = exc  # Ollama answered with an error: pass it through as it is
        except http.NETWORK_ERRORS as exc:
            meta["http_status"] = 502
            self.send_error(502, f"Ollama did not answer at {self.upstream}: {exc.__class__.__name__}")
            return
        with resp:
            status = getattr(resp, "status", None) or getattr(resp, "code", 502)
            meta["http_status"] = status
            if path == "/api/show" and status == 200:
                body = resp.read()
                tail.feed(body)
                meta["first"] = time.monotonic()
                self._client_may_close(meta, self._send, status, resp.headers, self._shown(body))
                return
            self._client_may_close(meta, self._stream, resp, status, tail, meta)

    def _client_may_close(self, meta, fn, *args):
        """A client that hangs up early is a Cut, not an error. Upstream failures still raise."""
        try:
            fn(*args)
        except ConnectionError:
            meta["cut"] = True

    def _stream(self, resp, status, tail, meta):
        self.send_response(status)
        for k, v in resp.headers.items():
            if k.lower() not in ("content-length", "connection", "transfer-encoding"):
                self.send_header(k, v)
        self.send_header("Connection", "close")
        self.end_headers()
        while True:
            chunk = resp.read1(CHUNK) if hasattr(resp, "read1") else resp.read(CHUNK)
            if not chunk:
                break
            if meta["first"] is None:
                meta["first"] = time.monotonic()
            tail.feed(chunk)
            self.wfile.write(chunk)
            self.wfile.flush()

    def _notify(self, hook, *args):
        if hook is None:
            return
        try:
            hook(*args)
        except Exception as exc:  # a broken log must never break the pass-through
            self.log(f"[relay] hook failed: {exc.__class__.__name__}")

    def _trimmed(self, data):
        try:
            body = json.loads(data.decode("utf-8"))
        except ValueError:
            return data  # not JSON: forward it as it is and let Ollama answer
        new, dropped = self.trim(body, self.window)
        if not dropped:
            return data
        self.log(f"[relay] trimmed {dropped} older messages to fit the {self.window}-token window")
        return json.dumps(new, ensure_ascii=False).encode("utf-8")

    def _shown(self, raw):
        try:
            return json.dumps(self.patch_show(json.loads(raw.decode("utf-8")), self.window)).encode("utf-8")
        except ValueError:
            return raw

    def _send(self, status, headers, payload):
        self.send_response(status)
        self.send_header("Content-Type", headers.get("Content-Type", "application/json"))
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self._forward("GET")

    def do_POST(self):
        self._forward("POST")

    def do_HEAD(self):
        self._forward("HEAD")

    def do_DELETE(self):
        self._forward("DELETE")


def _bind(port, scan, handler):
    """The first free port from `port` to `port + scan` (capped at the last port). Raises the last OSError when none is free."""
    last = OSError(f"no free port from {port} to {port + scan}")
    for candidate in range(port, min(port + scan, PORT_MAX) + 1):
        try:
            return ThreadingHTTPServer((HOST, candidate), handler)
        except OSError as exc:
            last = exc
    raise last


def serve(port, upstream, window, *, trim, patch_show, chat_paths, loopback_host, log=print,
          on_request=None, on_done=None, scan=0):
    """Start the relay in a daemon thread. Returns (server, port): the port it got, which may be a later one than `port`.

    on_request(meta) fires when a request starts; on_done(meta, final) fires when it ends, with the last JSON
    object of the reply (or None). Call server.shutdown() to stop it.
    """
    bound = type("BoundRelay", (Relay,), {
        "upstream": upstream.rstrip("/"), "window": window, "chat_paths": tuple(chat_paths),
        "trim": staticmethod(trim), "patch_show": staticmethod(patch_show),
        "loopback_host": staticmethod(loopback_host), "log": staticmethod(log),
        "on_request": staticmethod(on_request) if on_request else None,
        "on_done": staticmethod(on_done) if on_done else None})
    server = _bind(port, scan, bound)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]
