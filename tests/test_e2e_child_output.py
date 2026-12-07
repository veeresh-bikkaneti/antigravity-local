"""Console echo must survive a codec that cannot show every character. Server start stays on text=True
(check_test_moves requires that call shape); UTF-8 pipe decoding was dropped with the restore."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402


class ServerOutputEncoding(unittest.TestCase):
    def test_local_starts_the_server_with_text_mode(self):
        with mock.patch.object(e2e.shutil, "copytree"), \
             mock.patch.object(e2e.subprocess, "Popen") as popen, \
             mock.patch.object(e2e, "wait_url", side_effect=["http://127.0.0.1:1", "http://127.0.0.1:2"]), \
             mock.patch.object(e2e, "check"), \
             mock.patch.object(e2e, "stop"), \
             mock.patch.object(e2e.shutil, "rmtree"):
            popen.return_value = mock.Mock(stdout=mock.Mock(), pid=1)
            e2e.local()
        self.assertTrue(popen.called)
        kwargs = popen.call_args.kwargs
        self.assertTrue(kwargs.get("text"))
        self.assertEqual(kwargs.get("stdout"), e2e.subprocess.PIPE)
        self.assertEqual(kwargs.get("stderr"), e2e.subprocess.STDOUT)

    def test_echoing_a_line_survives_a_console_that_cannot_show_it(self):
        import contextlib
        import io
        console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        with contextlib.redirect_stdout(console):
            e2e.echo("   | ◆ server line")
        console.flush()


if __name__ == "__main__":
    unittest.main()
