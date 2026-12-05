"""Will the agent's fixed prompt and tools fit the context window? Pure core: no I/O.

A rough count (about 4 characters per token, same as the checkpoint code). The SDK adds its own
instructions and built-in file tools on top of ours; SDK_OVERHEAD_TOKENS stands in for them.
"""

import inspect

from agl.core.checkpoint import tokens

SDK_OVERHEAD_TOKENS = (
    3000  # inferred, not measured: the SDK's own harness prompt and built-in tools
)


def tool_tokens(tool):
    """Rough size of one tool's schema: its name, signature and docstring."""
    try:
        signature = str(inspect.signature(tool))
    except (TypeError, ValueError):
        signature = ""
    return tokens(f"{getattr(tool, '__name__', '')}{signature}{inspect.getdoc(tool) or ''}")


def fixed_tokens(system_prompt, tools=()):
    """Tokens the agent spends before the user types anything."""
    return tokens(system_prompt) + sum(tool_tokens(tool) for tool in tools) + SDK_OVERHEAD_TOKENS


def fit_warning(fixed, window):
    """One plain line when the fixed part will not fit, or leaves less than half the window. None when fine
    or when the window is unknown."""
    if not isinstance(window, int) or isinstance(window, bool) or window <= 0:
        return None
    if fixed >= window:
        return (
            f"The agent's built-in instructions and tools (about {fixed:,} tokens) do not fit in your "
            f"{window:,} token window, so it will likely fail or forget. Pick a bigger window or another model."
        )
    if fixed * 2 > window:
        return (
            f"The agent's built-in instructions and tools use about {fixed:,} of your {window:,} token window, "
            "so long chats will run out of room. Use /steps for long tasks, or pick a bigger window."
        )
    return None
