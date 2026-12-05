"""The thin-shell yardstick shared by the root script shape tests.

A root shell reads arguments, builds ports and calls one app function. If it outgrows these
numbers, some logic probably wants a new home under agl/.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_LINES = 120  # inferred target
MAX_FUNCTION_LINES = 15


def shape_problems(name):
    """What is too big in the root file `name`, as readable sentences. Empty means thin."""
    source = (ROOT / name).read_text(encoding="utf-8")
    lines = len(source.splitlines())
    problems = [f"{name} is {lines} lines, limit {MAX_LINES}"] if lines > MAX_LINES else []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            size = node.end_lineno - node.lineno + 1
            if size > MAX_FUNCTION_LINES:
                problems.append(f"{node.name} is {size} lines, limit {MAX_FUNCTION_LINES}")
    return problems
