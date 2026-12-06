"""The one default Ollama endpoint. Core keeps it (no I/O); agl.platform.config re-exports it, so the value is
written once for the whole repo and core never imports platform."""

OLLAMA_BASE_URL = "http://127.0.0.1:11434"  # the default Ollama host
