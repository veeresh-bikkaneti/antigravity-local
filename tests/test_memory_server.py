"""The memory web server's pure router (RC-04 and RC-18): Host rule, Origin on writes, reply headers.

route() takes plain values and fake callables, so no socket and no process is needed.
"""
import unittest

from agl.core import relay_trim
from agl.platform import memory_server

PORT = 8123


def site(diagram=None):
    return memory_server.Site(
        health=lambda: {"status": "ok", "backend": "pure_python_tfidf", "documents": 2},
        search=lambda q, limit: [{"path": "README.md", "content": q}],
        diagram=diagram or (lambda name: None),
        index=lambda: "<h1>Homeport Memory</h1>",
        max_limit=20,
    )


def go(method="GET", target="/healthz", host=f"127.0.0.1:{PORT}", headers=None, body=None, diagram=None):
    return memory_server.route(method, target, host, headers or {}, body,
                               site=site(diagram), loopback_host=relay_trim.loopback_host)


class HostRule(unittest.TestCase):
    def test_a_foreign_host_gets_403(self):
        status, _, _ = go(host="evil.example")
        self.assertEqual(status, 403)

    def test_a_foreign_host_cannot_read_the_search_api(self):
        status, _, body = go(target="/api/search?q=secret", host="evil.example")
        self.assertEqual(status, 403)
        self.assertNotIn(b"secret", body)

    def test_loopback_with_a_port_still_serves(self):
        self.assertEqual(go(host=f"127.0.0.1:{PORT}")[0], 200)

    def test_localhost_still_serves_the_search_page(self):
        self.assertEqual(go(target="/", host="localhost:8000")[0], 200)


class OriginRule(unittest.TestCase):
    def test_a_cross_site_post_is_refused(self):
        status, _, _ = go("POST", "/api/search", headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_a_cross_site_delete_is_refused(self):
        status, _, _ = go("DELETE", "/api/search", headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_a_same_origin_write_gets_405_because_there_are_no_write_routes(self):
        status, headers, _ = go("POST", "/api/search", headers={"Origin": f"http://127.0.0.1:{PORT}"})
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "GET, HEAD")


class ReplyHeaders(unittest.TestCase):
    def test_every_reply_says_no_store_no_referrer_and_no_framing(self):
        _, headers, _ = go(target="/api/search?q=x")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])

    def test_a_diagram_is_sandboxed_so_it_cannot_read_the_api_as_this_origin(self):
        status, headers, body = go(target="/diagrams/flow.html", diagram=lambda name: b"<p>flow</p>")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"<p>flow</p>")
        self.assertIn("sandbox", headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
