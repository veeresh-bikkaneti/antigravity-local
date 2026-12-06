"""Home Chat pure logic: persona validation, chat requests, the network gate. Stdlib only, no I/O.

A chat persona gets no tools and no file access: build_chat_request never adds a tools key.
"""
import hmac
import re

LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]"}
_ID_RE = re.compile(r"[^a-z0-9]+")


def persona_id(name, existing=()):
    """A stable slug id for a display name, suffixed -2, -3, ... when taken."""
    base = _ID_RE.sub("-", name.strip().lower()).strip("-") or "persona"
    taken = set(existing)
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def validate_persona(name, system_prompt="", model=""):
    """The cleaned persona fields. A blank name is refused."""
    cleaned = {"name": (name or "").strip(), "system_prompt": system_prompt or "", "model": model or ""}
    if not cleaned["name"]:
        raise ValueError("a persona needs a name")
    return cleaned


def build_chat_request(persona, history, message):
    """The model request for one message: system prompt, prior history, the new message. No tools."""
    messages = []
    if persona.get("system_prompt"):
        messages.append({"role": "system", "content": persona["system_prompt"]})
    messages.extend({"role": row["role"], "content": row["content"]} for row in history)
    messages.append({"role": "user", "content": message})
    return {"model": persona.get("model") or "", "messages": messages}


def is_loopback(host):
    """True for loopback bind hosts, with any :port stripped."""
    text = (host or "").strip()
    if text.startswith("["):
        text = text.split("]")[0] + "]"
    else:
        text = text.rsplit(":", 1)[0] if text.count(":") == 1 else text
    return text in LOOPBACK


def check_bind(host, pin):
    """Refuse a non-loopback bind without an access gate (PIN). Loopback is always allowed."""
    if is_loopback(host):
        return True
    if not pin:
        raise ValueError(
            f"refusing to bind {host}: other devices could open Home Chat. "
            "Set an access PIN (for example --home-chat-pin) or keep the default 127.0.0.1 bind.")
    return True


def check_pin(provided, expected):
    """True when no PIN is set, or the provided PIN matches in constant time."""
    if not expected:
        return True
    return hmac.compare_digest((provided or "").encode("utf-8"), expected.encode("utf-8"))


def chat_enabled(flag=False, env=None):
    """Home Chat is off by default: only an explicit flag or AGL_HOME_CHAT=1/true turns it on."""
    if flag:
        return True
    return (env or {}).get("AGL_HOME_CHAT", "").strip().lower() in ("1", "true", "yes")
