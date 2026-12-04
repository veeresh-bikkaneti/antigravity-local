"""C2: after the client drops a streamed reply, the request is counted out and the next one works."""

import socket
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

from test_relay_hooks import BigOllama, _serve, _wait_for

import homeport
from agl.core import usage


class AfterACut(unittest.TestCase):
    def test_counter_returns_to_zero_state_to_idle_and_the_next_request_is_served(self):
        upstream = ThreadingHTTPServer(("127.0.0.1", 0), BigOllama)
        threading.Thread(target=upstream.serve_forever, daemon=True).start()
        self.addCleanup(upstream.server_close)
        self.addCleanup(upstream.shutdown)
        tracker = homeport.homeport_log.Tracker()
        rows = []
        with mock.patch.object(homeport.homeport_log, "append", lambda row: rows.append(row) or row):
            on_request, on_done = homeport._hooks(tracker)
            server, port = _serve({"on_request": on_request, "on_done": on_done},
                                  upstream=f"http://127.0.0.1:{upstream.server_address[1]}")
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            body = b'{"model":"demo:7b","messages":[]}'
            request = (b"POST /api/chat HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                       b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)

            client = socket.create_connection(("127.0.0.1", port), timeout=5)
            client.sendall(request)
            client.recv(256)
            client.close()
            self.assertTrue(_wait_for(lambda: rows, timeout=10.0), "the cut request was never logged")
            self.assertEqual(rows[0]["status"], "Cut")
            self.assertTrue(_wait_for(lambda: tracker.in_flight == 0))
            self.assertEqual(usage.state(True, {"name": "demo:7b"}, tracker.in_flight), "IDLE")

            with socket.create_connection(("127.0.0.1", port), timeout=10) as again:
                again.sendall(request)
                reply = b""
                while chunk := again.recv(65536):
                    reply += chunk
            self.assertIn(b" 200 ", reply[:40])
            self.assertTrue(_wait_for(lambda: len(rows) == 2, timeout=10.0))
            self.assertEqual(rows[1]["status"], "Done")
            self.assertEqual(tracker.in_flight, 0)


if __name__ == "__main__":
    unittest.main()
