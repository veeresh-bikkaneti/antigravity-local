"""The Graphify half of `memory.py sync`: run `graphify update .` and say how it went. Standard library only.

update() returns (outcome, text): "ok", "failed" (text is the reason), or "missing" (graphify is not installed).
"""
from agl.platform import process


def update(cwd):
    """Run graphify in cwd, waiting at most 60 seconds."""
    try:
        proc = process.run(["graphify", "update", "."], capture_output=True, text=True, timeout=60, cwd=cwd)
    except FileNotFoundError:
        return "missing", ""
    except process.TimeoutExpired:
        return "failed", "timed out after 60s"
    if proc.returncode == 0:
        return "ok", ""
    return "failed", proc.stderr.strip() or proc.stdout.strip()
