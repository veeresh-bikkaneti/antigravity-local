"""serve.py: free-port binding, API contract, and path-traversal safety."""
import base64
import hashlib
import json
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import memory  # noqa: E402
import serve  # noqa: E402

DEAD_OLLAMA = "http://127.0.0.1:9"


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def get_with_headers(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def sha256_source(text):
    """The CSP source expression for an inline element's exact text: 'sha256-<base64 digest>'."""
    return "'sha256-" + base64.b64encode(hashlib.sha256(text).digest()).decode("ascii") + "'"


class ServeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "docs" / "diagrams").mkdir(parents=True)
        (root / "docs" / "diagrams" / "a.html").write_text("<h1>diagram</h1>", encoding="utf-8")
        (root / "README.md").write_text("# Zebra\n\nzebra memory fabric hybrid retrieval notes for testing\n", encoding="utf-8")
        (root / "secret.txt").write_text("TOP SECRET", encoding="utf-8")
        self._saved = (memory.REPO_ROOT, memory.WIKI_DIR, serve.DIAGRAMS)
        memory.REPO_ROOT, memory.WIKI_DIR, serve.DIAGRAMS = root, root / ".wiki", root / "docs" / "diagrams"
        self.servers = []
        self.base = self.start()

    def start(self):
        s = serve.build_server("127.0.0.1", 0, Path(self.tmp.name) / f"i{len(self.servers)}.sqlite", DEAD_OLLAMA)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.servers.append(s)
        return f"http://127.0.0.1:{s.server_address[1]}"

    def tearDown(self):
        for s in self.servers:
            s.shutdown(); s.server_close()
        memory.REPO_ROOT, memory.WIKI_DIR, serve.DIAGRAMS = self._saved
        self.tmp.cleanup()

    def test_port_zero_gets_a_real_free_port_and_two_servers_differ(self):
        other = self.start()
        self.assertNotEqual(self.base, other)
        self.assertGreater(int(self.base.rsplit(":", 1)[1]), 0)

    def test_healthz(self):
        code, body = get(self.base + "/healthz")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

    def test_search_finds_indexed_doc(self):
        code, body = get(self.base + "/api/search?q=zebra+fabric&limit=3")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["results"][0]["path"], "README.md")

    def test_search_rejects_empty_and_oversized_query(self):
        self.assertEqual(get(self.base + "/api/search?q=")[0], 400)
        self.assertEqual(get(self.base + "/api/search?q=" + "a" * 501)[0], 400)

    def test_limit_is_clamped(self):
        code, body = get(self.base + "/api/search?q=zebra&limit=99999")
        self.assertEqual(code, 200)
        self.assertLessEqual(len(json.loads(body)["results"]), 20)
        self.assertEqual(get(self.base + "/api/search?q=zebra&limit=abc")[0], 400)

    def test_diagram_served_and_traversal_blocked(self):
        self.assertEqual(get(self.base + "/diagrams/a.html")[0], 200)
        for evil in ("/diagrams/..%2f..%2fsecret.txt", "/diagrams/../secret.txt",
                     "/diagrams/%2e%2e/secret.txt", "/diagrams/a.html%00", "/diagrams/secret.txt"):
            code, body = get(self.base + evil)
            self.assertIn(code, (400, 404), evil)
            self.assertNotIn(b"TOP SECRET", body, evil)

    def test_index_page_and_unknown_route(self):
        code, body = get(self.base + "/")
        self.assertEqual(code, 200)
        self.assertIn(b"<form", body)
        self.assertEqual(get(self.base + "/nope")[0], 404)

    def test_index_page_says_it_is_memory_search_not_chat_and_links_homeport(self):
        _, body = get(self.base + "/")
        text = body.decode("utf-8")
        self.assertIn("<title>Memory search</title>", text)
        self.assertIn("This is not chat.", text)
        self.assertIn('href="http://127.0.0.1:11436/"', text)
        self.assertLess(text.index("This is not chat."), text.index("<form"))  # visible above the box

    def test_search_page_csp_allows_exactly_its_own_script_and_style(self):
        code, headers, body = get_with_headers(self.base + "/")
        self.assertEqual(code, 200)
        csp = headers["Content-Security-Policy"]
        directives = {d.split()[0]: d.split()[1:] for d in csp.split(";") if d.strip()}
        script = re.search(rb"<script>(.*?)</script>", body, re.S).group(1)
        style = re.search(rb"<style>(.*?)</style>", body, re.S).group(1)
        self.assertEqual(directives["script-src"], [sha256_source(script)])
        self.assertEqual(directives["style-src"], [sha256_source(style)])
        self.assertNotIn("'unsafe-inline'", csp)
        self.assertIn("'self'", directives["connect-src"])  # the page's fetch of /api/search stays allowed

    def test_search_still_works_under_the_page_csp(self):
        code, headers, _ = get_with_headers(self.base + "/api/search?q=zebra&limit=1")
        self.assertEqual(code, 200)
        self.assertNotIn("script-src", headers["Content-Security-Policy"])

    def test_a_diagram_keeps_its_sandbox_header(self):
        code, headers, _ = get_with_headers(self.base + "/diagrams/a.html")
        self.assertEqual(code, 200)
        self.assertIn("sandbox allow-scripts", headers["Content-Security-Policy"])

    def test_explicit_port_already_in_use_fails_fast(self):
        taken = self.servers[0].server_address[1]
        with self.assertRaises(OSError):
            serve.build_server("127.0.0.1", taken, Path(self.tmp.name) / "dup.sqlite", DEAD_OLLAMA)


if __name__ == "__main__":
    unittest.main()
