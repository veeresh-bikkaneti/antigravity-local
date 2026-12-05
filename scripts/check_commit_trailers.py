"""Fail if any commit in a range has an AI co-author trailer, a Generated-with AI line, or an
author email outside the allowlist.
Usage:
  python scripts/check_commit_trailers.py [range]              # trailers only (default)
  python scripts/check_commit_trailers.py --authors [range]    # author emails only
  python scripts/check_commit_trailers.py --all [range]        # both
Default range: origin/main..HEAD. Exit 1 naming each bad commit.
Trailer names: .githooks/ai-vendor-patterns.txt (same file the commit-msg hook reads).
Author allowlist: .githooks/allowed-commit-emails.txt.
Past author mistake: PR tips as resume.qasdet@gmail.com (or Claude/Muse) leave the PR BLOCKED
under require_extra_approval_for_unattributed_changes after tests already passed.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERN_FILE = ROOT / ".githooks" / "ai-vendor-patterns.txt"
ALLOW_FILE = ROOT / ".githooks" / "allowed-commit-emails.txt"


def vendor_patterns():
    lines = [ln.strip() for ln in PATTERN_FILE.read_text(encoding="utf-8").splitlines()]
    return [ln for ln in lines if ln and not ln.startswith("#")]


def allowed_emails(path=ALLOW_FILE):
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()]
    return {ln.lower() for ln in lines if ln and not ln.startswith("#")}


def bad_lines(message, patterns=None):
    """Lines of a commit message that name an AI tool in a Co-Authored-By trailer or a Generated-with line.
    Lines starting with # are git comments and are ignored."""
    patterns = vendor_patterns() if patterns is None else patterns
    if not patterns:
        return []
    # Whole words only ("Raider" is not "aider"), and "generated with" only at the start of a line
    # (after optional non-letters, so the robot-emoji form still matches). Keep in step with .githooks/commit-msg.
    word = rf"(?<![A-Za-z0-9_])({'|'.join(patterns)})(?![A-Za-z0-9_])"
    rule = re.compile(rf"^\s*co-authored-by:.*{word}|^\W*generated with\W.*{word}", re.IGNORECASE)
    return [ln for ln in message.splitlines() if not ln.lstrip().startswith("#") and rule.search(ln)]


def git(repo, *args):
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def bad_authors(repo, rng, allow=None):
    """Return (sha, subject, email) for each commit in rng whose author email is not allowed."""
    allow = allowed_emails() if allow is None else {e.lower() for e in allow}
    bad = []
    for sha in git(repo, "rev-list", rng).split():
        email = git(repo, "log", "-1", "--format=%ae", sha).strip()
        if email.lower() not in allow:
            subject = git(repo, "log", "-1", "--format=%s", sha).strip()
            bad.append((sha, subject, email))
    return bad


def check_trailers(repo, rng):
    failures = []
    for sha in git(repo, "rev-list", rng).split():
        for line in bad_lines(git(repo, "log", "-1", "--format=%B", sha)):
            failures.append(f"{sha[:7]} {git(repo, 'log', '-1', '--format=%s', sha).strip()!r}: {line.strip()}")
    for f in failures:
        print("AI trailer in commit:", f)
    if failures:
        print("Reword those commits (new commits on top do not help: the old message stays in the range).")
        return 1
    print(f"commit trailers ok ({rng})")
    return 0


def check_authors(repo, rng):
    allow = allowed_emails()
    if not allow:
        print(f"allowlist empty: {ALLOW_FILE}")
        return 2
    failures = bad_authors(repo, rng, allow)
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


def main(argv, repo=ROOT):
    mode = "trailers"
    args = list(argv)
    if args and args[0] in ("--authors", "--all", "--trailers"):
        mode = args.pop(0).lstrip("-")
    rng = args[0] if args else "origin/main..HEAD"
    if mode == "authors":
        return check_authors(repo, rng)
    if mode == "all":
        # Run both; prefer the worse exit code.
        return max(check_trailers(repo, rng), check_authors(repo, rng))
    return check_trailers(repo, rng)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
