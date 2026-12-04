"""The root modules the shell hands to the app layer (AppPorts `roots`). run.py is the only reader.

agl.app may not import root files, so we collect them here and pass this module in. Ports read each
attribute at call time, so mock.patch.object on the owner module still bites.
"""
import agent_setup
import coding_apps
import download_size
import handoff
import hf_search
import ledger
import model_wizard
import ollama_library
import ollama_models
import probe
import pull_gate
import quant_pick
import runlog
import task_report
import userdata

__all__ = ["agent_setup", "coding_apps", "download_size", "handoff", "hf_search",
           "ledger", "model_wizard", "ollama_library", "ollama_models", "probe", "pull_gate",
           "quant_pick", "runlog", "task_report", "userdata"]
