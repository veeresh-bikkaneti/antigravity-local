"""Home Chat use case: one persona chats through an injected model-call port. No I/O of its own.

The model port is a callable taking the request dict from agl.core.home_chat.build_chat_request
(which never carries tools) and returning text, or an iterable of text chunks for streaming.
"""
from agl.core import home_chat as core


def _run(store, model_call, persona_id, message):
    """(clean message, model result). Only this persona's own folder is read; nothing else reaches the model."""
    message = core.validate_message(message)
    persona = store.get(persona_id)
    request = core.build_chat_request(persona, store.history(persona_id), message,
                                      facts=store.facts(persona_id))
    return message, model_call(request)


def remember(store, persona_id, fact):
    """Save one fact the persona should know about the user. Returns the persona's facts."""
    return store.add_fact(persona_id, fact)


def forget(store, persona_id, index):
    """Remove one fact by its index. Returns the facts left."""
    return store.forget_fact(persona_id, index)


def chat(store, model_call, persona_id, message):
    """Send one message, record both sides in this persona's history, return the reply text."""
    message, result = _run(store, model_call, persona_id, message)
    reply = result if isinstance(result, str) else "".join(result)
    store.append_history(persona_id, "user", message)
    store.append_history(persona_id, "assistant", reply)
    return reply


def stream_chat(store, model_call, persona_id, message):
    """Yield reply chunks as they come; history is recorded once the stream finishes."""
    message, result = _run(store, model_call, persona_id, message)
    parts = []
    for chunk in (result if not isinstance(result, str) else [result]):
        parts.append(chunk)
        yield chunk
    store.append_history(persona_id, "user", message)
    store.append_history(persona_id, "assistant", "".join(parts))
