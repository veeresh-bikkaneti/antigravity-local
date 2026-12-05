"""The env reads for the base URL. The default host itself is written once, in agl.core.endpoints,
so core can use it too; this module re-exports it."""
import os

from agl.core.endpoints import OLLAMA_BASE_URL

LLM_BASE_URL = OLLAMA_BASE_URL + "/v1"      # the OpenAI-compatible default, derived, never typed out
LOOPBACK_OLLAMA_HOST = "127.0.0.1:11434"    # where a started `ollama serve` listens; agl.app.ports reads this


def llm_base_url(env=os.environ):
    """LOCAL_LLM_BASE_URL, or the derived /v1 default."""
    return env.get("LOCAL_LLM_BASE_URL", LLM_BASE_URL)


def ollama_api_base(env=os.environ):
    """OLLAMA_API_BASE, or the default Ollama host."""
    return env.get("OLLAMA_API_BASE", OLLAMA_BASE_URL)
