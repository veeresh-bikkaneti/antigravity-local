"""Relay hardening: refused requests never reach Ollama, and a reply that stops early says Cut.

No sockets and no processes: the handler is built with __new__ and fed fake headers and byte buffers,
and agl.platform.http.open_url is patched.
"""
import io
import json
import sys
import threading
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agl.core import menu, relay_trim, requests  # noqa: E402
from agl.platform import http, relay_server  # noqa: E402

HTTP_CUT = http.ANSWERED_ERRORS[1]  # the parent of IncompleteRead
DONE_LINE = b'{"message":{"content":"hi"},"done":true}\n'


class Reply:
    """A fake upstream reply: hands out its chunks, then ends or raises."""

    def __init__(self, chunks=(DONE_LINE,), content_type="application/x-ndjson", error=None, length=None):
        self.chunks, self.error, self.length, self.status = list(chunks), error, length, 200
        self.headers = {"Content-Type": content_type}

    def read1(self, size=-1):
        if self.chunks:
            return self.chunks.pop(0)
        if self.error:
            raise self.error
        return b""

    def read(self, size=-1):
        return self.read1(size)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def run(method="POST", path="/api/chat", headers=None, body=b"{}", reply=None, window=8192, cls_attrs=None, rfile=None):
    """(status, upstream_mock, log_meta) for one request through a handler that never touches a socket."""
    done = []
    attrs = {"upstream": "http://127.0.0.1:11434", "window": window, "chat_paths": relay_trim.CHAT_PATHS,
             "trim": staticmethod(relay_trim.trim), "patch_show": staticmethod(relay_trim.patch_show),
             "loopback_host": staticmethod(relay_trim.loopback_host), "log": staticmethod(lambda *a: None),
             "on_done": staticmethod(lambda meta, final: done.append(meta)), **(cls_attrs or {})}
    handler = object.__new__(type("Fake", (relay_server.Relay,), attrs))
    handler.headers = Message()
    sent = {"Host": "127.0.0.1:11435", "Content-Type": "application/json",
            "Content-Length": str(len(body)), **(headers or {})}
    for key, value in sent.items():
        if value is not None:
            handler.headers[key] = value
    handler.path, handler.command, handler.request_version = path, method, "HTTP/1.1"
    handler.requestline = f"{method} {path} HTTP/1.1"
    handler.rfile, handler.wfile = rfile or io.BytesIO(body), io.BytesIO()
    with mock.patch.object(http, "open_url", return_value=reply or Reply()) as upstream:
        getattr(handler, "do_" + method)()
    status = int(handler.wfile.getvalue().split(b" ", 2)[1])
    return status, upstream, (done[0] if done else None)


class CrossSite(unittest.TestCase):
    def refused(self, want, **kw):
        status, upstream, _ = run(**kw)
        self.assertEqual((status, upstream.call_count), (want, 0), kw)

    def test_a_foreign_origin_with_a_simple_type_is_refused(self):
        status, upstream, _ = run(headers={"Origin": "https://evil.example", "Content-Type": "text/plain"})
        self.assertIn(status, (403, 415))
        self.assertEqual(upstream.call_count, 0)

    def test_foreign_origins_and_cross_site_fetches_are_refused(self):
        for origin in ("https://evil.example", "null", "http://127.0.0.1.evil.example", "http://localhost@evil.example"):
            self.refused(403, headers={"Origin": origin})
        self.refused(403, method="GET", path="/api/tags", body=b"", headers={"Sec-Fetch-Site": "cross-site"})

    def test_a_loopback_origin_wins_over_cross_site(self):
        status, upstream, _ = run(headers={"Origin": "http://localhost:3000", "Sec-Fetch-Site": "cross-site"})
        self.assertEqual((status, upstream.call_count), (200, 1))
        self.refused(403, headers={"Origin": "https://evil.example", "Sec-Fetch-Site": "same-origin"})

    def test_browser_simple_types_are_refused_on_post(self):
        for kind in ("text/plain;charset=UTF-8", "application/x-www-form-urlencoded", "Multipart/Form-Data; boundary=x"):
            self.refused(415, headers={"Content-Type": kind})

    def test_no_origin_and_loopback_origins_go_through(self):
        for origin in (None, "http://127.0.0.1:11436", "http://localhost:3000", "http://[::1]:8000"):
            status, upstream, _ = run(headers={"Origin": origin})
            self.assertEqual((status, upstream.call_count), (200, 1), origin)


class PathAndAllowlist(unittest.TestCase):
    def test_paths_that_could_name_another_host_are_400(self):
        for path in ("@evil.example/x", "//evil.example/x", "/api/tags\r\nX: y", "api/tags", ""):
            status, upstream, _ = run(method="GET", path=path, body=b"")
            self.assertEqual((status, upstream.call_count), (400, 0), repr(path))

    def test_the_upstream_open_cannot_follow_a_redirect_to_another_host(self):
        marker = object()
        with mock.patch.object(http, "same_host_opener", return_value=marker):
            _, upstream, _ = run()
        self.assertIs(upstream.call_args.kwargs["opener"], marker)

    def test_model_management_and_delete_are_403(self):
        cases = [("POST", p) for p in ("/api/delete", "/api/pull", "/api/create", "/api/copy", "/api/push",
                                       "/api/blobs/sha256:ab", "/v1/models/../../api/delete")]
        cases += [("DELETE", "/api/delete"), ("DELETE", "/api/chat"), ("GET", "/v1/models/../../x")]
        for method, path in cases:
            status, upstream, _ = run(method=method, path=path)
            self.assertEqual((status, upstream.call_count), (403, 0), (method, path))

    def test_every_listed_path_still_forwards(self):
        cases = [(m, p) for m, paths in relay_trim.ALLOWED.items() for p in paths]
        cases += [("GET", "/v1/models/hf.co/user/repo:q4"), ("GET", "/api/tags?x=1")]
        for method, path in cases:
            status, upstream, _ = run(method=method, path=path, body=b"{}" if method == "POST" else b"")
            self.assertEqual((status, upstream.call_count), (200, 1), (method, path))


class BodyAndSlots(unittest.TestCase):
    def test_a_bad_content_length_is_400(self):
        for value in ("abc", "-1", "1.5", "+3", "²"):
            status, upstream, _ = run(headers={"Content-Length": value})
            self.assertEqual((status, upstream.call_count), (400, 0), value)

    def test_an_oversize_body_is_413(self):
        for value in (str(relay_server.MAX_BODY + 1), "9" * 5000):
            status, upstream, _ = run(headers={"Content-Length": value})
            self.assertEqual((status, upstream.call_count), (413, 0))

    def test_a_full_relay_answers_503_and_frees_its_slot(self):
        slots = threading.BoundedSemaphore(1)
        self.assertEqual(run(cls_attrs={"slots": slots})[0], 200)
        slots.acquire()
        status, upstream, _ = run(cls_attrs={"slots": slots})
        self.assertEqual((status, upstream.call_count), (503, 0))

    def test_a_refused_body_is_read_before_the_answer(self):
        full = threading.BoundedSemaphore(1)
        full.acquire()
        body = b"x" * 20000
        for want, attrs, limit in ((503, {"slots": full}, relay_server.MAX_BODY), (413, {}, 100)):
            rfile = io.BytesIO(body)
            with mock.patch.object(relay_server, "MAX_BODY", limit):
                status, _, _ = run(body=body, rfile=rfile, cls_attrs=attrs)
            self.assertEqual((status, rfile.tell()), (want, len(body) if want == 503 else 100), want)

    def test_a_stalled_client_does_not_hold_a_slot_forever(self):
        self.assertEqual(relay_server.Relay.timeout, relay_server.TIMEOUT)


class CutVersusDone(unittest.TestCase):
    def cut(self, reply, path="/api/chat"):
        return bool(run(path=path, reply=reply)[2].get("cut"))

    def test_native_stream_without_done_is_cut(self):
        self.assertTrue(self.cut(Reply([b'{"message":{"content":"h"},"done":false}\n'])))
        self.assertTrue(self.cut(Reply([b'{"message":{"tool_calls":[{"arguments":{"done":true}}]},"done":false}\n'])))

    def test_native_stream_with_a_long_final_line_is_done(self):
        final = json.dumps({"done": True, "context": [12345] * 40000}).encode()
        chunks = [final[i:i + 8192] for i in range(0, len(final), 8192)]
        self.assertFalse(self.cut(Reply(chunks), path="/api/generate"))

    def test_a_final_line_over_the_kept_size_is_done_only_once_it_ends(self):
        parts = [b'{"done":true,"context":[', b"1," * 100, b"1]}", bytes([10])]
        with mock.patch.object(relay_trim.Ending, "LINE_MAX", 64):
            self.assertFalse(self.cut(Reply(parts), path="/api/generate"))
            self.assertTrue(self.cut(Reply(parts[:2]), path="/api/generate"))

    def test_openai_stream_needs_its_done_line(self):
        part = b'data: {"choices":[]}\n\n'
        kind = "text/event-stream"
        self.assertTrue(self.cut(Reply([part], kind), "/v1/chat/completions"))
        self.assertFalse(self.cut(Reply([part, b"data: [DO", b"NE]\n\n"], kind), "/v1/chat/completions"))
        self.assertFalse(self.cut(Reply([b"event: message_stop\n\n"], kind), "/v1/messages"))

    def test_a_failed_upstream_read_is_cut(self):
        for error in (HTTP_CUT("short"), TimeoutError(), OSError("gone")):
            self.assertTrue(self.cut(Reply([b"{"], "application/json", error=error)), error)
        self.assertTrue(self.cut(Reply([b"{"], "application/json", length=40)))
        status, _, meta = run(path="/api/show", reply=Reply([], "application/json", error=TimeoutError()))
        self.assertEqual((status, meta["cut"]), (502, True))


class LiveWindow(unittest.TestCase):
    def test_a_callable_window_is_read_on_every_request(self):
        seen, windows = [], iter([8192, 16384])

        def trim(body, window):
            seen.append(window)
            return body, 0

        window = staticmethod(lambda: next(windows))
        for _ in range(2):
            run(window=window, cls_attrs={"trim": staticmethod(trim)})
        self.assertEqual(seen, [8192, 16384])

    def test_serve_binds_a_callable_and_show_reports_its_current_value(self):
        values = [8192, 16384]
        with mock.patch.object(relay_server, "_bind") as bind, mock.patch.object(relay_server.threading, "Thread"):
            relay_server.serve(0, "http://127.0.0.1:1", lambda: values.pop(0), trim=relay_trim.trim,
                               patch_show=relay_trim.patch_show, chat_paths=(), loopback_host=bool)
        bound = bind.call_args.args[2]
        handler = object.__new__(bound)
        raw = b'{"model_info":{"a.context_length":131072}}'
        got = [json.loads(handler._shown(raw))["model_info"]["a.context_length"] for _ in range(2)]
        self.assertEqual(got, [8192, 16384])


class PortReuse(unittest.TestCase):
    def test_port_reuse_is_off_on_windows_only(self):
        for name, want in (("nt", False), ("posix", True)):
            server = object.__new__(relay_server._Server)
            with mock.patch.object(relay_server.ThreadingHTTPServer, "server_bind"), \
                    mock.patch.object(relay_server.os, "name", name):
                server.server_bind()
            self.assertIs(server.allow_reuse_address, want, name)


class Headroom(unittest.TestCase):
    def test_without_the_attribute_the_real_headroom_applies(self):
        from agl.app import pick

        class Wizard:
            CATALOG = [("big:20b", 20.0, "n")]
            fit_label = staticmethod(menu.fit_label)
            _norm = staticmethod(str)

        class Details:
            lookup = staticmethod(lambda details, name: {"caps": None, "size_gb": 20.0, "modified_at": None})

        class Caps:
            ollama_badges = staticmethod(lambda caps: None)
            kind_from_ollama = staticmethod(lambda caps: "text")

        class Sizes:
            resolve = staticmethod(lambda tag, list_gb=None: None)

        class Ports:
            model_wizard, ollama_models, capabilities, download_size = Wizard, Details, Caps, Sizes
            ledger = type("L", (), {"status": staticmethod(lambda name, entries: None)})
            hardware_tier_model = staticmethod(lambda vram, ram: None)
            get_model_capability_score = staticmethod(lambda tag: 1.0)

        gpu = menu.fit_label(1.0, 16.0, 64.0, headroom=menu.FIT_HEADROOM)
        pool = pick._installed_candidates(["big:20b"], {}, {"vram_gb": 16.0, "ram_gb": 64.0}, [], ports=Ports)
        self.assertNotEqual(pool[0]["fit"], gpu)
        rows = pick._upgrade_candidates([], {"vram_gb": 16.0, "ram_gb": 64.0}, 16.0, 64.0, ports=Ports)
        self.assertEqual(len(rows), 1)
        self.assertNotEqual(rows[0]["fit"], gpu)


if __name__ == "__main__":
    unittest.main()
