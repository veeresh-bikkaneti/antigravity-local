"""The e2e run reads the server's output as UTF-8: run.py prints box-drawing characters, and the Windows
locale codec (cp1252) cannot decode them. No real process is started."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402


class ServerOutputEncoding(unittest.TestCase):
    def test_the_server_is_started_with_utf8_text_output(self):
        with mock.patch.object(e2e.subprocess, "Popen") as popen:
            e2e.start_server(Path("somewhere"))
        kwargs = popen.call_args.kwargs
        self.assertEqual(kwargs.get("encoding"), "utf-8")
        self.assertEqual(kwargs.get("errors"), "replace")
        self.assertNotIn("text", kwargs)

    def test_echoing_a_line_survives_a_console_that_cannot_show_it(self):
        import contextlib
        import io
        console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        with contextlib.redirect_stdout(console):
            e2e.echo("   | ◆ server line")
        console.flush()


if __name__ == "__main__":
    unittest.main()
