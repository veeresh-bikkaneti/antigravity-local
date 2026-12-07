"""Home Chat pure logic: persona validation, chat requests, the on/off switch. Stdlib only, no I/O.

A chat persona gets no tools and no file access: build_chat_request never adds a tools key.
"""
import re

_ID_RE = re.compile(r"[^a-z0-9]+")

# Limits: one family PC and one local model, so every input and every stored thing has a ceiling.
MAX_NAME = 60
MAX_SYSTEM_PROMPT = 2000
MAX_MODEL = 100
MAX_MESSAGE = 4000
MAX_PERSONAS = 20
HISTORY_WINDOW = 40  # newest messages sent to the model with each request
STORED_HISTORY = 200  # newest messages kept on disk per persona
MAX_REPLY_TOKENS = 2048  # the model stops here, so one request cannot run for ever


class NoSuchPersona(KeyError):
    """No persona folder with that id. Only this one means 404; any other KeyError is bad stored data."""


class ModelError(Exception):
    """The model did not answer. The text is safe to show; it never carries the server address or the reply."""


RESERVED_NAMES = frozenset({"con", "prn", "aux", "nul"}
                           | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)})


def is_reserved_name(name):
    """True for a Windows device name (CON, com1, ...) in any letter case, or with an extension (CON.txt)."""
    return str(name).lower().split(".", 1)[0] in RESERVED_NAMES


def persona_id(name, existing=()):
    """A stable slug id for a display name, suffixed -2, -3, ... when taken or a Windows device name."""
    base = _ID_RE.sub("-", name.strip().lower()).strip("-") or "persona"
    taken = set(existing)
    if base not in taken and not is_reserved_name(base):
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


def validate_persona(name, system_prompt="", model=""):
    """The cleaned persona fields. A blank name is refused."""
    cleaned = {"name": _text(name, "name").strip(), "system_prompt": _text(system_prompt, "instructions"),
               "model": _text(model, "model").strip()}
    if not cleaned["name"]:
        raise ValueError("a persona needs a name")
    for key, limit in (("name", MAX_NAME), ("system_prompt", MAX_SYSTEM_PROMPT), ("model", MAX_MODEL)):
        if len(cleaned[key]) > limit:
            raise ValueError(f"{key.replace('_', ' ')} is too long (the limit is {limit} characters)")
    return cleaned


def _text(value, label):
    """A field that must be text. A number, list or object from a request is refused, not coerced."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    return value


def validate_message(message):
    """The cleaned chat message. Blank, not text, or over the limit is refused."""
    text = _text(message, "message").strip()
    if not text:
        raise ValueError("type a message first")
    if len(text) > MAX_MESSAGE:
        raise ValueError(f"message is too long (the limit is {MAX_MESSAGE} characters)")
    return text


def build_chat_request(persona, history, message):
    """The model request for one message: system prompt, recent history, the new message. No tools, a reply cap."""
    messages = []
    if persona.get("system_prompt"):
        messages.append({"role": "system", "content": persona["system_prompt"]})
    messages.extend({"role": row["role"], "content": row["content"]} for row in list(history)[-HISTORY_WINDOW:])
    messages.append({"role": "user", "content": message})
    return {"model": persona.get("model") or "", "messages": messages, "max_tokens": MAX_REPLY_TOKENS}


def chat_enabled(flag=False, env=None):
    """Home Chat is off by default: only an explicit flag or AGL_HOME_CHAT=1/true turns it on."""
    if flag:
        return True
    return (env or {}).get("AGL_HOME_CHAT", "").strip().lower() in ("1", "true", "yes")
