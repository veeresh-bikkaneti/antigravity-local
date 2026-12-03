"""POST /api/run guards (route is pure, no sockets) and the Ollama unload and preload calls (fake opener)."""

import json
import unittest

from agl.core import relay_trim
from agl.platform import homeport_server as hs
from agl.platform import ollama

TOKEN = "tok-123"
HOST = "127.0.0.1:11436"
CALLS = []


def _run(line, confirm):
    CALLS.append((line, confirm))
    return {"msg": "ok"}


def _post(body=b'{"line": "unload", "confirm": false}', *, host=HOST, path="/api/run", **overrides):
    headers = {"Content-Type": "application/json", "Origin": f"http://{host}", "X-Homeport-Token": TOKEN,
               "Content-Length": str(len(body))}
    headers.update(overrides)
    headers = {k: v for k, v in headers.items() if v is not None}
    return hs.route("POST", path, host, headers, body, handlers={"run": _run}, assets={}, token=TOKEN,
                    loopback_host=relay_trim.loopback_host)


class RunEndpoint(unittest.TestCase):
    def setUp(self):
        CALLS.clear()

    def test_a_good_post_reaches_the_handler_and_returns_its_answer(self):
        status, headers, body = _post(b'{"line": "switch alpha", "confirm": true}')
        self.assertEqual((status, json.loads(body)), (200, {"msg": "ok"}))
        self.assertEqual(CALLS, [("switch alpha", True)])
        self.assertEqual(headers["Content-Type"], "application/json")

    def test_confirm_is_true_only_for_a_real_true(self):
        _post(b'{"line": "unload", "confirm": "yes"}')
        self.assertEqual(CALLS, [("unload", False)])

    def test_every_refusal_never_reaches_the_handler(self):
        cases = {"no token": {"X-Homeport-Token": None}, "wrong token": {"X-Homeport-Token": "nope"},
                 "foreign origin": {"Origin": "http://evil.example"}, "no origin": {"Origin": None},
                 "text type": {"Content-Type": "text/plain"}, "form type": {"Content-Type": "application/x-www-form-urlencoded"}}
        for name, overrides in cases.items():
            with self.subTest(name):
                self.assertEqual(_post(**overrides)[0], 403)
        self.assertEqual(CALLS, [])

    def test_a_json_type_with_a_charset_is_fine(self):
        self.assertEqual(_post(**{"Content-Type": "application/json; charset=utf-8"})[0], 200)

    def test_a_body_over_four_kb_is_413_and_never_runs(self):
        body = b'{"line": "' + b"x" * 5000 + b'"}'
        self.assertEqual(_post(body)[0], 413)
        self.assertEqual(CALLS, [])

    def test_bad_json_and_a_missing_line_are_400(self):
        for body in (b"not json", b"[]", b'{"confirm": true}', b'{"line": 5}', b""):
            with self.subTest(body=body):
                self.assertEqual(_post(body)[0], 400)

    def test_post_anywhere_else_is_404_and_the_headers_stay_on_a_refusal(self):
        self.assertEqual(_post(path="/api/view")[0], 404)
        _status, headers, _body = _post(**{"X-Homeport-Token": None})
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertFalse([k for k in headers if k.lower().startswith("access-control")])

    def test_a_foreign_host_is_still_403_first(self):
        self.assertEqual(_post(host="evil.example")[0], 403)


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return b'{"done": true}'


class GenerateCalls(unittest.TestCase):
    def _sent(self, call):
        sent = []

        def opener(request, timeout):
            sent.append((request.full_url, json.loads(request.data)))
            return FakeResponse()

        call(opener)
        return sent

    def test_unload_sends_keep_alive_zero_to_generate(self):
        sent = self._sent(lambda op: ollama.unload("m:1b", "http://127.0.0.1:11434/", opener=op))
        self.assertEqual(sent, [("http://127.0.0.1:11434/api/generate", {"model": "m:1b", "keep_alive": 0})])

    def test_preload_sends_the_keep_value_as_given(self):
        forever = self._sent(lambda op: ollama.preload("m:1b", -1, "http://127.0.0.1:11434", opener=op))
        timed = self._sent(lambda op: ollama.preload("m:1b", "5m", "http://127.0.0.1:11434", opener=op))
        self.assertEqual(forever[0][1], {"model": "m:1b", "keep_alive": -1})
        self.assertEqual(timed[0][1], {"model": "m:1b", "keep_alive": "5m"})


if __name__ == "__main__":
    unittest.main()
