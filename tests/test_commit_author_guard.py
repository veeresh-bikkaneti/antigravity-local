"""A commit by an unlisted author must fail locally (the pre-push hook), not only in CI."""
import contextlib
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from real_tool import real_tool  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@real_tool
class PastAuthorMistakeFailsLocally(unittest.TestCase):
    """PRs #131, #132, #133 and #143 shipped commits authored as Claude <noreply@anthropic.com>, which is not on
    .githooks/allowed-commit-emails.txt. Build that exact mistake in a throwaway repo and prove the check names it."""

    def test_past_mistake_author_fails_and_allowlisted_author_passes(self):
        spec = importlib.util.spec_from_file_location(
            "check_commit_trailers", ROOT / "scripts" / "check_commit_trailers.py")
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        hook = (ROOT / ".githooks" / "pre-push").read_text(encoding="utf-8")
        self.assertIn("scripts/check_commit_trailers.py --authors origin/main..HEAD", hook)

        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            def commit(name, email, subject):
                r = subprocess.run(
                    ["git", "-C", d, "-c", f"user.name={name}", "-c", f"user.email={email}", "-c", "commit.gpgsign=false",
                     "commit", "-q", "--allow-empty", "-m", subject],
                    capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)

            def short_sha(rev):
                return subprocess.run(["git", "-C", d, "rev-parse", "--short=7", rev],
                                      capture_output=True, text=True).stdout.strip()

            subprocess.run(["git", "-C", d, "init", "-q"], check=True)
            commit("veeresh", "veeresh.esh@gmail.com", "base")
            commit("Claude", "noreply@anthropic.com", "feat: past mistake")
            bad_sha = short_sha("HEAD")
            commit("veeresh", "57240576+veeresh-bikkaneti@users.noreply.github.com", "feat: allowlisted")
            good_sha = short_sha("HEAD")

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                bad = script.main(["--authors", "HEAD~2..HEAD"], repo=Path(d))
                good = script.main(["--authors", "HEAD~1..HEAD"], repo=Path(d))
        self.assertEqual(bad, 1)
        self.assertEqual(good, 0)
        text = out.getvalue()
        self.assertIn(bad_sha, text)
        self.assertIn("noreply@anthropic.com", text)
        self.assertNotIn(good_sha, text)


if __name__ == "__main__":
    unittest.main()
