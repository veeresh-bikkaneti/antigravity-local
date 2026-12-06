"""Home Chat model adapter: one chat-completions call to the local model server (Ollama).

Reuses agl.platform.ollama.chat_json and the existing base-URL config; no new config, no tools.
"""
from agl.platform import config, ollama


def ollama_model_call(request, base_url=None):
    """Send the no-tools request dict and return the reply text ("" when the reply has no text)."""
    base = (base_url or config.ollama_api_base()).rstrip("/")
    data = ollama.chat_json(f"{base}/v1/chat/completions", request)
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return ""
