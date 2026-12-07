"""One live tool call, to find out whether a model really works as a coding agent on this PC.

The model gets a throw-away folder with seed.md in it (MARKER=<128 random bits>) and two tools, read_file and
write_file. It must read the marker through a tool and write it to output.md through a tool. The marker never
appears in the prompt, in anything we print, or in the ledger: only the model sees it, through read_file.

The logic lives under agl/: the rules in agl/core/probe_rules.py, the file work in agl/platform/probe_files.py and
the run in agl/app/probe.py. This shell wires the Ollama HTTP adapter and keeps the names tests and callers use.
"""
import tempfile  # kept as probe.tempfile: the tests spy on tempfile.mkdtemp, which probe_files calls
import time

from agl.app import probe as probe_app
from agl.core.probe_rules import PROMPT, REASON_CAP, make_result as _result
from agl.platform import ollama as ollama_platform
from agl.platform import probe_files
from agl.platform.probe_files import run_tool as _run_tool


def run_probe(base_url, model, *, opener=None, clock=None, timeout=120, max_calls=8):
    """Run the probe. Returns {"verdict": "pass"|"fail", "reason", "tok_s" (float or None), "calls"}. Never raises.
    An opener left as None resolves inside the platform adapter (chat_json)."""
    def chat(url, body, seconds):
        return ollama_platform.chat_json(url, body, opener=opener, timeout=seconds)

    return probe_app.run_probe(base_url, model, chat=chat, files=probe_files,
                               clock=time.monotonic if clock is None else clock,
                               timeout=timeout, max_calls=max_calls)
