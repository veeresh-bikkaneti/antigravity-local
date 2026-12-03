"""Homeport tiles and the log tail, pure core. Read-only facts in, plain words out. A tile with no data is left out."""
from agl.core import checkpoint, context_guard

LOG_LINES = 50
BAND_WORDS = {"red": "The window is small for agent work.", "amber": "The window is fine for short tasks.",
              "green": "The window is roomy."}


def progress(text):
    """{"done", "next"} read from a checkpoint's text, or None when it has neither."""
    _updated, sections = checkpoint.parse(text or "")
    empty = checkpoint.NONE_YET[2:]
    done = [item for item in sections["Done"] if item != empty]
    upcoming = [item for item in sections["Next"] if item != empty]
    return {"done": len(done), "next": upcoming[0] if upcoming else None} if done or upcoming else None


def agent_rows(texts, pass_port):
    """One row per configured agent: {"name", "wired"}. `texts` maps a name to its config files' text (or None)."""
    wanted = f"127.0.0.1:{pass_port}/"
    return [{"name": name, "wired": bool(pass_port) and any(wanted in (t or "") for t in found)}
            for name, found in texts.items() if any('"ollama"' in (t or "") for t in found)]


def _window(tokens):
    band = context_guard.band(tokens)
    return {"title": "Window", "text": BAND_WORDS[band], "raw": f"{tokens} tokens", "band": band}


def _checkpoint(found):
    upcoming = found["next"] or "not reported"
    return {"title": "Checkpoint", "text": "Progress saved in this project.",
            "raw": f"{found['done']} done; next: {upcoming}"}


def _agents(rows):
    shown = [dict(r, line=f"{r['name']}: {'uses' if r['wired'] else 'does not use'} the pass-through") for r in rows]
    return {"title": "Agents", "text": "Agents set up for a local model.", "raw": "; ".join(r["line"] for r in shown),
            "rows": shown}


def model_rows(installed):
    """The installed models, each with the one line the Models tab and drawer show."""
    return [dict(m, line=f"{m['name']} ({m.get('fit') or 'fit not reported'})") for m in installed]


def build(snapshot):
    """{"window", "checkpoint", "agents"}, each only when its data was read."""
    makers = (("window", _window), ("checkpoint", _checkpoint), ("agents", _agents))
    return {key: make(snapshot[key]) for key, make in makers if snapshot.get(key)}


def log_tail(path, text, home):
    """{"path", "lines"}: the last lines of the log, with the home folder shown as ~ in both."""
    def hide(value):
        if home:
            for form in (home, home.replace(chr(92), "/")):
                value = value.replace(form, "~")
        return value

    shown = hide(path).replace(chr(92), "/")
    return {"path": shown, "heading": f"Log file: {shown}", "lines": [hide(line) for line in (text or "").splitlines()[-LOG_LINES:]]}
