"""Fail if any commit author email in a range is outside the allowlist.
Usage: python scripts/check_commit_authors.py [range]  (default: origin/main..HEAD). Exit 1 naming each bad commit.
The allowlist lives in .githooks/allowed-commit-emails.txt.
Past mistake this catches: PR tip commits authored as resume.qasdet@gmail.com (or Claude/Muse), which trip
GitHub's require_extra_approval_for_unattributed_changes and block merge until rewritten.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOW_FILE = ROOT / ".githooks" / "allowed-commit-emails.txt"


def allowed_emails(path=ALLOW_FILE):
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    return {ln.lower() for ln in lines if ln and not ln.startswith("#")}


def git(repo, *args):
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if out.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def bad_commits(repo, rng, allow=None):
    """Return (sha, subject, email) for each commit in rng whose author email is not allowed."""
    allow = allowed_emails() if allow is None else {e.lower() for e in allow}
    bad = []
    for sha in git(repo, "rev-list", rng).split():
        email = git(repo, "log", "-1", "--format=%ae", sha).strip()
        if email.lower() not in allow:
            subject = git(repo, "log", "-1", "--format=%s", sha).strip()
            bad.append((sha, subject, email))
    return bad


def main(argv, repo=ROOT):
    rng = argv[0] if argv else "origin/main..HEAD"
    allow = allowed_emails()
    if not allow:
        print(f"allowlist empty: {ALLOW_FILE}")
        return 2
    failures = bad_commits(repo, rng, allow)
    for sha, subject, email in failures:
        print(f"unallowed author email in commit: {sha[:7]} {subject!r}: {email}")
    if failures:
        print(
            "Reword or rewrite those commits with an allowlisted author "
            f"(see {ALLOW_FILE.name}). New commits on top do not help: the old author stays in the range."
        )
        return 1
    print(f"commit authors ok ({rng})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
