"""antigravity-local's product code: core (pure logic), app (use cases), ui (terminal),
platform (the one HTTP helper, config, subprocess and SQLite). See docs/ARCHITECTURE.md."""

import os

# Windows peeks in the current folder for a program before it looks on PATH, so a cloned repo could
# slip us its own git.exe or pi.cmd. We switch that peek off for this process and its children.
os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
