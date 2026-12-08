"""Guard: every doc-internal pointer must resolve to a real file.

Scans README.md, ZERO_TO_CODING.md and the docs/ notes listed in SCANNED for
two kinds of pointers:

1. Markdown links like [text](target) where target is a relative path. The
   target, with any #anchor stripped, must exist next to the linking file.
2. Backtick-quoted paths that clearly point at files in this repo. They must
   exist, relative to the repo root.

The backtick rule is deliberately narrow, because the same docs also name
files that the reader, the setup or the agent creates at run time:

- a span with spaces, angle brackets or glob characters is a command or a
  pattern, not a file reference;
- a leading / is a path on the published site, not in the repo;
- a first path segment starting with a dot (.agl/, .claude-tmp/, ./... ) or
  named venv or workspace is a local, ignored or run-generated folder, so
  its contents cannot be checked against the repo (the setup demo
  regenerates workspace/index.html on every run);
- a bare filename is only checked inside docs/ notes, and only when it ends
  in .md. The README and the guide name run-time artifacts (HANDOFF.md,
  seed.md) and files the reader writes (calculator.py), so a bare name there
  is too fuzzy to check;
- fenced code blocks are blanked out first: their paths belong to example
  commands and shell output.

A scanned doc that does not exist is skipped silently, so the guard also
works on checkouts that ship only part of the doc set.
"""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SCANNED = (
    "README.md",
    "ZERO_TO_CODING.md",
    "docs/START-HERE.md",
    "docs/HOMEPORT.md",
    "docs/FIRST_RUN_WINDOWS.md",
)

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
TICK = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"```.*?```", re.DOTALL)

WEB_LINK_PREFIXES = ("http://", "https://", "#", "mailto:")
FILE_EXTS = (".bat", ".sh", ".ps1", ".py", ".md", ".mp4", ".jpg", ".html")
DOC_NOTE_BARE_EXTS = (".md",)  # bare filenames are only trusted in docs/ notes
FUZZY_CHARS = " \t*?[]<>|"
RUNTIME_DIRS = ("venv", "workspace")  # created by setup and runs, never committed


def _blank_fences(text):
    """Replace fenced code blocks with newlines, keeping line numbers true."""

    def blank(match):
        return "\n" * match.group(0).count("\n")

    return FENCE.sub(blank, text)


def dead_pointers(name, text):
    """Return (line, description) pairs for pointers in text that do not resolve.

    name is the repo-relative file name the text belongs to; text is its
    content, with fences already blanked.
    """
    path = REPO / name
    in_docs_note = path.parent != REPO
    problems = []

    def line_of(match):
        return text.count("\n", 0, match.start()) + 1

    for match in LINK.finditer(text):
        target = match.group(1)
        if target.lower().startswith(WEB_LINK_PREFIXES) or "://" in target:
            continue
        base = target.split("#", 1)[0]
        if base and not (path.parent / base).exists():
            problems.append((line_of(match), f"markdown link [{target}](...) has no target file"))

    for match in TICK.finditer(text):
        raw = match.group(1)
        if any(ch in FUZZY_CHARS for ch in raw):
            continue
        checked = raw.replace("\\", "/")
        if checked.startswith("/") or not checked.lower().endswith(FILE_EXTS):
            continue
        segments = checked.split("/")
        if len(segments) == 1:
            if not in_docs_note or not checked.lower().endswith(DOC_NOTE_BARE_EXTS):
                continue
            candidates = (path.parent / checked, REPO / checked)
        else:
            head = segments[0]
            if head.startswith(".") or head in RUNTIME_DIRS:
                continue
            candidates = (REPO / checked,)
        if not any(candidate.exists() for candidate in candidates):
            problems.append((line_of(match), f"backtick path `{raw}` does not exist in the repo"))

    return problems


class DocPointerGuard(unittest.TestCase):
    def test_scanned_docs_have_no_dead_internal_pointers(self):
        problems = []
        for name in SCANNED:
            path = REPO / name
            if not path.is_file():
                continue
            text = _blank_fences(path.read_text(encoding="utf-8"))
            problems.extend(f"{name}:{line}: {what}" for line, what in dead_pointers(name, text))
        self.assertFalse(
            problems,
            "dead doc-internal pointers found:\n  " + "\n  ".join(problems),
        )


if __name__ == "__main__":
    unittest.main()
