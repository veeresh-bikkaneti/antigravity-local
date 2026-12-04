"""Relay hooks: counts reach on_done, a hook that raises does not break the reply, Tail stays bounded,
serve() scans past a taken port, and relay.py prints the port it got. Fake Ollama is a 127.0.0.1 port-0 server."""

import json
import socket
import sys
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import relay  # noqa: E402
from agl.core import relay_trim, requests  # noqa: E402
from agl.platform import relay_server  # noqa: E402

FINAL = {"done": True, "prompt_eval_count": 7, "eval_count": 3, "prompt_eval_cached_count": 2,
         "prompt_eval_duration": 1_000_000_000, "eval_duration": 2_000_000_000}


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        self.wfile.write(b'{"message":{"content":"hi"},"done":false}\n')
        self.wfile.write((json.dumps(FINAL) + "\n").encode())


def _wait_for(check, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not check():
        time.sleep(0.01)
    return check()


def _serve(hooks=None, scan=0, port=0, upstream="http://127.0.0.1:9"):
    kwargs = dict(trim=relay_trim.trim, patch_show=relay_trim.patch_show, chat_paths=relay_trim.CHAT_PATHS,
                  loopback_host=relay_trim.loopback_host, log=lambda *a: None, scan=scan, **(hooks or {}))
    return relay_server.serve(port, upstream, 8192, **kwargs)


class Hooks(unittest.TestCase):
    def setUp(self):
        self.ollama = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=self.ollama.serve_forever, daemon=True).start()
        self.upstream = f"http://127.0.0.1:{self.ollama.server_address[1]}"
        self.seen_req, self.seen_done = [], []

    def tearDown(self):
        self.ollama.shutdown()
        self.ollama.server_close()

    def _chat(self, port, body=b'{"model":"demo:7b","messages":[]}'):
        conn = HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("POST", "/api/chat", body=body,
                     headers={"Content-Type": "application/json", "User-Agent": "aider/0.5"})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data

    def test_on_done_gets_the_counts(self):
        server, port = _serve(hooks={"on_request": lambda m: self.seen_req.append(m),
                                     "on_done": lambda m, f: self.seen_done.append((m, f))},
                              upstream=self.upstream)
        try:
            status, data = self._chat(port)
            self.assertTrue(_wait_for(lambda: self.seen_done))
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(status, 200)
        self.assertIn(b'"hi"', data)
        meta, final = self.seen_done[0]
        self.assertEqual(self.seen_req[0]["model"], "demo:7b")
        self.assertEqual(meta["agent"], "aider")
        self.assertEqual(final["prompt_eval_count"], 7)
        self.assertEqual(final["eval_count"], 3)
        self.assertEqual(final["prompt_eval_cached_count"], 2)
        self.assertEqual(final["prompt_eval_duration"], 1_000_000_000)
        self.assertEqual(final["eval_duration"], 2_000_000_000)

    def test_a_hook_that_raises_does_not_break_the_reply(self):
        def boom(meta, final):
            raise RuntimeError("hook failed")
        server, port = _serve(hooks={"on_request": boom, "on_done": boom}, upstream=self.upstream)
        try:
            status, data = self._chat(port)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(status, 200)
        self.assertIn(b'"hi"', data)


class BigOllama(FakeOllama):
    """A long NDJSON reply, written slowly, so a client that hangs up is noticed by the relay's next write."""

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        try:
            for _ in range(400):
                self.wfile.write(b'{"message":{"content":"' + b"x" * 4000 + b'"},"done":false}\n')
                time.sleep(0.005)
            self.wfile.write(b'{"done":true}\n')  # a whole Ollama reply ends this way; without it, it is a Cut
        except OSError:
            pass


class CutClient(unittest.TestCase):
    def test_a_client_that_hangs_up_early_makes_a_cut_row(self):
        upstream = ThreadingHTTPServer(("127.0.0.1", 0), BigOllama)
        threading.Thread(target=upstream.serve_forever, daemon=True).start()
        self.addCleanup(upstream.server_close)
        self.addCleanup(upstream.shutdown)
        done = []
        server, port = _serve({"on_done": lambda meta, final: done.append((meta, final))},
                              upstream=f"http://127.0.0.1:{upstream.server_address[1]}")
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        body = b'{"model":"demo:7b","messages":[]}'
        client = socket.create_connection(("127.0.0.1", port), timeout=5)
        client.sendall(b"POST /api/chat HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                       b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        client.recv(256)
        client.close()
        self.assertTrue(_wait_for(lambda: done, timeout=10.0), "on_done never fired")
        meta, final = done[0]
        self.assertTrue(meta["cut"])
        self.assertEqual(requests.row_for(meta, final)["status"], "Cut")


class Tail(unittest.TestCase):
    def test_tail_stays_bounded(self):
        tail = relay_server.Tail(limit=100)
        for _ in range(50):
            tail.feed(b"x" * 1000)
        tail.feed(b'{"done":true}\n')
        self.assertLessEqual(len(tail.data), 100)
        self.assertTrue(tail.data.endswith(b'{"done":true}\n'))


class Scan(unittest.TestCase):
    def _taken(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return sock, sock.getsockname()[1]

    def test_serve_scans_past_a_taken_port(self):
        sock, taken = self._taken()
        try:
            server, port = _serve(scan=2, port=taken)
            try:
                self.assertNotEqual(port, taken)
            finally:
                server.shutdown()
                server.server_close()
        finally:
            sock.close()

    def test_serve_raises_when_no_port_is_free(self):
        sock, taken = self._taken()
        try:
            with self.assertRaises(OSError):
                _serve(scan=0, port=taken)
        finally:
            sock.close()

    def test_relay_main_prints_the_port_it_got(self):
        sock, taken = self._taken()
        lines = []
        try:
            code = relay.main(["--port", str(taken), "--upstream", "http://127.0.0.1:9"],
                              out=lines.append, wait=lambda: None)
        finally:
            sock.close()
        self.assertEqual(code, 0)
        shown = [line for line in lines if line.startswith("Relay on http://127.0.0.1:")]
        self.assertTrue(shown, lines)
        self.assertNotIn(f"127.0.0.1:{taken}", shown[0])


if __name__ == "__main__":
    unittest.main()
