"""C2 relay: pure decisions for the local relay that sits between a coding app and Ollama. No I/O.

When a chat request is bigger than the real window, keep the system messages, the first user message (the goal)
and the latest messages, and drop the oldest middle turns. An assistant turn and the tool results after it go
together, so a tool call is never left without its result. The relay also reports the real window in /api/show,
so the app budgets for the window that is loaded, not the model's trained maximum (inferred root cause, C2 doc).
"""

import json
import re

CHARS_PER_TOKEN = 4  # the same rough count as agl.core.checkpoint.tokens
RESERVE = 1024       # room left for the answer
KEEP_LAST = 6        # the latest messages are always kept
CHAT_PATHS = ("/api/chat", "/v1/chat/completions")
NOTE = ("({n} earlier messages were trimmed to fit the {window}-token window. "
        "Read .agl/checkpoint.md for the plan and what is done.)")


def tokens(value):
    """A rough token count of a message list or a request body."""
    return len(json.dumps(value, ensure_ascii=False)) // CHARS_PER_TOKEN


def _units(middle):
    """Group the middle messages so a tool result always stays with the turn before it."""
    units = []
    for msg in middle:
        if units and isinstance(msg, dict) and msg.get("role") == "tool":
            units[-1].append(msg)
        else:
            units.append([msg])
    return units


def _split(messages):
    """(head, middle, tail): head is every leading system message plus the first user message."""
    head_end = 0
    while head_end < len(messages) and isinstance(messages[head_end], dict) \
            and messages[head_end].get("role") == "system":
        head_end += 1
    if head_end < len(messages):
        head_end += 1  # the goal: the first message that is not a system message
    while head_end < len(messages) and isinstance(messages[head_end], dict) \
            and messages[head_end].get("role") == "tool":
        head_end += 1  # tool results right after the goal stay with it
    tail_start = max(head_end, len(messages) - KEEP_LAST)
    while tail_start > head_end and isinstance(messages[tail_start], dict) \
            and messages[tail_start].get("role") == "tool":
        tail_start -= 1  # never start the tail on a tool result
    return messages[:head_end], messages[head_end:tail_start], messages[tail_start:]


def trim(body, window, *, reserve=RESERVE):
    """(new_body, dropped). `body` is a parsed chat request. Returns it unchanged when it fits or has no messages."""
    messages = body.get("messages") if isinstance(body, dict) else None
    limit = window - reserve
    if not isinstance(messages, list) or tokens(body) <= limit:
        return body, 0
    head, middle, tail = _split(messages)
    units = _units(middle)
    dropped = 0
    note = {"role": "system", "content": ""}
    while units:
        dropped += len(units.pop(0))
        note["content"] = NOTE.format(n=dropped, window=window)
        kept = head + [note] + [m for u in units for m in u] + tail
        if tokens({**body, "messages": kept}) <= limit:
            break
    if not dropped:
        return body, 0
    return {**body, "messages": head + [note] + [m for u in units for m in u] + tail}, dropped


LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")


def loopback_host(value):
    """True when a Host header names this machine. Any other name may be a DNS-rebinding page in a browser."""
    host = (value or "").strip().lower()
    if host.startswith("["):
        host = host[1:].split("]", 1)[0]  # [::1]:11435
    elif host.count(":") == 1:
        host = host.split(":", 1)[0]  # localhost:11435
    return host in LOOPBACK_HOSTS


# What a coding app may ask through the relay. Anything else stays on Ollama's own port. Where each path is
# used is listed in docs/TECH_DEBT.md (row RC-23).
_READ = ("/", "/api/tags", "/api/version", "/api/ps", "/v1/models")
ALLOWED = {
    "GET": _READ,
    "HEAD": _READ,
    "POST": CHAT_PATHS + ("/api/generate", "/api/show", "/api/embed", "/api/embeddings", "/v1/completions",
                          "/v1/embeddings", "/v1/messages"),
}
MODEL_PREFIX = "/v1/models/"  # GET one model: the id may itself hold slashes (hf.co/user/repo:quant)
SIMPLE_TYPES = ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data")
_LOCAL_ORIGIN = re.compile(r"http://(127\.0\.0\.1|localhost|\[::1\])(:[0-9]{1,5})?", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x20\x7f]")


def _cross_site(headers):
    """True when a browser says this request comes from a page that is not on this machine."""
    origin = headers.get("Origin")
    if origin is not None:  # a loopback page wins: browsers call localhost and 127.0.0.1 different sites
        return not _LOCAL_ORIGIN.fullmatch(origin.strip())
    return (headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site"


def _bad_target(target):
    """True when the request target could change who we talk to once it is appended to the upstream URL."""
    return not target.startswith("/") or target.startswith("//") or bool(_CONTROL.search(target))


def _listed(method, path):
    if path in ALLOWED.get(method, ()):
        return True
    return method in ("GET", "HEAD") and path.startswith(MODEL_PREFIX) and ".." not in path


def _simple_type(method, headers):
    kind = (headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
    return method == "POST" and kind in SIMPLE_TYPES


def refusal(method, target, headers):
    """(status, reason) when the relay must not forward this request, else None. Decided before the body is read."""
    if _cross_site(headers):
        return 403, "The relay does not answer web pages from other sites"
    if _bad_target(target):
        return 400, "The relay needs a plain path that starts with one slash"
    if not _listed(method, target.split("?", 1)[0]):
        return 403, "The relay does not forward this request: use Ollama's own port for model management"
    if _simple_type(method, headers):
        return 415, "Send the body as application/json"
    return None


_STREAM_DONE_PATHS = ("/v1/chat/completions", "/v1/completions")


class Ending:
    """Watches a streamed reply for its last line: "done": true (Ollama) or data: [DONE] (OpenAI style).
    Other reply types have no such line, so they are never reported as missing one."""

    LINE_MAX = 4 * 1024 * 1024  # a final /api/generate line carries the whole context; longer is not kept

    def __init__(self, path, content_type):
        kind = (content_type or "").lower()
        self.check = None
        if "x-ndjson" in kind:
            self.check = self._native
        elif "event-stream" in kind and path in _STREAM_DONE_PATHS:
            self.check = self._openai
        self.line = b""
        self.seen = False

    @staticmethod
    def _native(line):
        if b'"done"' not in line:
            return False
        try:
            obj = json.loads(line)
        except ValueError:
            return False
        return isinstance(obj, dict) and obj.get("done") is True

    @staticmethod
    def _openai(line):
        return line.startswith(b"data:") and line[5:].strip() == b"[DONE]"

    def feed(self, chunk):
        if self.check is None or self.seen:
            return
        *lines, rest = (self.line + chunk).split(b"\n")
        self.seen = any(self.check(line.strip()) or self._long_done(line) for line in lines)
        self.line = rest[:self.LINE_MAX]

    def _long_done(self, line):
        """A whole line longer than what is kept cannot be parsed: look for the flag in the kept start."""
        return self.check == self._native and len(line) >= self.LINE_MAX and b'"done":true' in line

    def missing(self):
        """True when this reply should have ended with a final line and did not."""
        return self.check is not None and not (self.seen or self.check(self.line.strip()))


def patch_show(reply, window):
    """An /api/show reply with every `*.context_length` in model_info capped at the real window."""
    info = reply.get("model_info") if isinstance(reply, dict) else None
    if not isinstance(info, dict):
        return reply
    fixed = {k: (min(v, window) if k.endswith(".context_length") and isinstance(v, int) else v)
             for k, v in info.items()}
    return {**reply, "model_info": fixed}
