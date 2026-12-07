"""Home Chat pure logic: persona validation, chat requests, the on/off switch. Stdlib only, no I/O.

A chat persona gets no tools and no file access: build_chat_request never adds a tools key.
"""
import re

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


def chat_enabled(flag=False, env=None):
    """Home Chat is off by default: only an explicit flag or AGL_HOME_CHAT=1/true turns it on."""
    if flag:
        return True
    return (env or {}).get("AGL_HOME_CHAT", "").strip().lower() in ("1", "true", "yes")
