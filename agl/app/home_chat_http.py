"""Home Chat HTTP routes as a pure app-layer handler: (method, path, headers, body) -> (status, payload).

A use case over the persona store and the model port (both duck-typed, wired by the shell), so
it lives in agl/app. Reuses the Homeport server patterns (JSON in, JSON out, a header gate)
without adding a framework. The caller (homeport.py) wires this behind the per-run token; when
a PIN gate is set for a wider bind, the x-home-chat-pin header must match it. Fake/test PINs are fixtures.
"""
import json

from agl.app import home_chat as chat_app
from agl.core import home_chat as core


def _body(body):
    try:
        data = json.loads(body.decode("utf-8")) if body else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def handle(method, path, headers, body, *, store, model_call, pin=None, enabled=True):
    """One Home Chat request. 404 when the feature is off, 403 on a wrong PIN."""
    if not enabled:
        return 404, {"error": "not found"}
    lowered = {k.lower(): v for k, v in (headers or {}).items()}
    if not core.check_pin(lowered.get("x-home-chat-pin"), pin):
        return 403, {"error": "wrong or missing access PIN"}
    clean = path.split("?", 1)[0]
    try:
        return _route(method, clean, _body(body), store, model_call)
    except KeyError:
        return 404, {"error": "no such persona"}
    except ValueError as exc:
        return 400, {"error": str(exc)}


def _route(method, path, data, store, model_call):
    if path == "/api/chat/personas" and method == "GET":
        return 200, {"personas": store.list()}
    if path == "/api/chat/personas" and method == "POST":
        persona = store.create(data.get("name", ""), data.get("system_prompt", ""), data.get("model", ""))
        return 201, {"persona": persona}
    if path == "/api/chat" and method == "POST":
        chunks = list(chat_app.stream_chat(store, model_call, data.get("persona_id", ""), data.get("message", "")))
        return 200, {"reply": "".join(chunks), "chunks": chunks}
    if path == "/api/chat/reset" and method == "POST":
        store.hard_reset(data.get("persona_id", ""), confirm=data.get("confirm") is True)
        return 200, {"reset": data.get("persona_id", "")}
    parts = path.strip("/").split("/")
    if len(parts) == 4 and parts[:2] == ["api", "chat"] and parts[2] == "personas":
        pid = parts[3]
        if method == "GET":
            return 200, {"persona": store.get(pid), "history": store.history(pid), "facts": store.facts(pid)}
        if method == "POST" and data.get("action") == "delete":
            store.delete(pid)
            return 200, {"deleted": pid}
        if method == "POST":
            return 200, {"persona": store.update(pid, name=data.get("name"),
                                                 system_prompt=data.get("system_prompt"), model=data.get("model"))}
    return 404, {"error": "not found"}
