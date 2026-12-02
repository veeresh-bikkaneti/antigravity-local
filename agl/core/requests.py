"""Request-log maths for Homeport: speed, reuse, the view rows, the timeline bars and the inspector numbers.

Pure functions on plain dicts. Rows arrive oldest first (the order Tracker.recent and load give).
"""

KEYS = ("t", "agent", "endpoint", "model", "prompt", "reused", "answer", "read_s", "write_s", "status")


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def speed(row):
    """Answer tokens per second, or None when the token count or the seconds are missing."""
    tokens, secs = _num(row.get("answer")), _num(row.get("write_s"))
    if tokens is None or not secs:
        return None
    return round(tokens / secs, 1)


def reuse_pct(row):
    """Percent of the prompt that came from the cache, or None when the prompt size is unknown."""
    prompt, reused = _num(row.get("prompt")), _num(row.get("reused"))
    if not prompt or reused is None:
        return None
    return round(100 * reused / prompt, 1)


def _view(row):
    view = {key: row.get(key) for key in KEYS}
    view["speed"] = speed(row)
    view["reuse_pct"] = reuse_pct(row)
    return view


def view_rows(rows, limit=20):
    """The newest `limit` rows as view dicts, newest first."""
    newest = list(rows or [])[::-1]
    return [_view(row) for row in newest[:limit]]


def timeline_bars(rows, n=30):
    """Bar heights 0-100 for the newest `n` rows, scaled to the largest answer among them, oldest first."""
    picked = list(rows or [])[-n:] if n > 0 else []
    counts = [_num(row.get("answer")) or 0.0 for row in picked]
    peak = max(counts, default=0.0)
    if peak <= 0:
        return [0 for _ in counts]
    return [round(100 * count / peak) for count in counts]


def inspector(row):
    """The numbers for one request, None where a number is missing."""
    return {
        "prompt": _num(row.get("prompt")),
        "answer": _num(row.get("answer")),
        "reused": _num(row.get("reused")),
        "read_s": _num(row.get("read_s")),
        "write_s": _num(row.get("write_s")),
        "speed": speed(row),
        "reuse_pct": reuse_pct(row),
    }
