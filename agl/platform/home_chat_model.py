"""Home Chat model adapter: one chat-completions call to the local model server (Ollama).

Reuses agl.platform.ollama.chat_json and the existing base-URL config; no new config, no tools.
"""
import http.client
import ipaddress
import logging
import os
from urllib.parse import urlsplit

from agl.core import home_chat as core
from agl.platform import config, ollama

log = logging.getLogger(__name__)

TIMEOUT_S = 180  # a cold, partly offloaded model can take minutes to load


def is_loopback_base(base):
    """True when the base URL names this PC only: localhost, 127.0.0.0/8 or ::1. Anything else, or no host, is False."""
    try:
        host = (urlsplit(base).hostname or "").lower()
    except ValueError:
        return False
    if host == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_loopback


def ollama_model_call(request, base_url=None, environ=None):
    """Send the no-tools request dict and return the reply text ("" when the reply has no text).

    A persona with no model of its own uses LOCAL_LLM_MODEL, like the rest of the tool. With neither,
    Ollama would answer "model is required", so say what to do instead."""
    env = os.environ if environ is None else environ
    model = (request.get("model") or env.get("LOCAL_LLM_MODEL") or "").strip()
    if not model:
        raise core.ModelError("this persona has no model yet: type one in the Preferred model box, or set LOCAL_LLM_MODEL")
    request = {**request, "model": model}
    base = (base_url or config.ollama_api_base()).rstrip("/")
    if not is_loopback_base(base):
        # Saved facts travel in this request, so they never leave this PC. The reason is logged without any
        # fact; the client gets a generic message with no address in it.
        log.warning("Home Chat refused a model server that is not on this PC (host %r); "
                    "set OLLAMA_API_BASE to localhost or 127.0.0.1", urlsplit(base).hostname)
        raise core.ModelError("Home Chat only talks to a model on this PC; the model address is not local")
    try:
        data = ollama.chat_json(f"{base}/v1/chat/completions", request, timeout=TIMEOUT_S)
    except (OSError, ValueError, http.client.HTTPException):
        raise core.ModelError("the model did not answer; check that it is running") from None
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return ""
