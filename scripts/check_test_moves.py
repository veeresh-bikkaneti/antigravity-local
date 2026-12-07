"""R13 guard for refactors: versus BASE_REF, every removed or changed line under tests/ must be an
import line, a patch()/patch.object() target line, an @unittest.expectedFailure mark (taking it
off only makes the test stricter), or a call that only followed its function to a new module
(run.main() became shell.main(), everything else untouched, in the same hunk). Only a path that is
a module all the way down is ignored: an object or class inside a module keeps its name.
Two more narrow allowances. An added line may put an empty call on a subscript that stood alone
(`args[2]` became `args[2]()` because the code now passes a callable); the value it is compared with
must be untouched. And in one harness script, tests/e2e.py, a removed line passes only if it is a
bare print/echo statement, or its text (whitespace ignored) comes back among the lines the diff adds
to that same file (a pure move or extraction). Anything else removed there is flagged. Added lines
are free.
Usage: python scripts/check_test_moves.py BASE_REF. Exit 1 listing the offending lines.
The diff is two-dot, BASE_REF versus the working tree, so point it at a branch point rather than a
branch that moves while you work.
"""
import ast, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMPORT = re.compile(r"^\s*(import\s|from\s+\S+\s+import\b)")
# A string literal (group 1, left alone) or the dotted path in front of a called name (group 2).
STRING_OR_CALL_PATH = re.compile(
    r"""("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?<![\w.])((?:[A-Za-z_]\w*\.)+)(?=[A-Za-z_]\w*\()""")
# Group 1 is a string literal (left alone); otherwise an empty call glued to a subscript: `args[2]()`.
STRING_OR_SUBSCRIPT_CALL = re.compile(
    r"""("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?<=\])\(\)""")
HARNESS = "tests/e2e.py"  # the only script that gets the harness allowance
PRINT_STATEMENT = re.compile(r"^\s*(print|echo)\(.*\)\s*$")  # a bare print/echo call on one line


def imported_names(source):
    """{name in this file: the dotted name it stands for}. Unparsable source binds nothing."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                names[alias.asname or top] = alias.name if alias.asname else top
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def without_module_paths(line, names, is_module):
    """The line with `module.` paths taken off its calls. Other objects keep their names."""
    def strip(match):
        path = match.group(2)
        if not path:
            return match.group(0)
        first, *rest = path.rstrip(".").split(".")
        if first not in names or not is_module(".".join([names[first], *rest])):
            return match.group(0)
        return ""
    return STRING_OR_CALL_PATH.sub(strip, line)


def without_subscript_call(line):
    """The line with `()` taken off a subscript (`args[2]()` reads as `args[2]`). Strings keep their text."""
    return STRING_OR_SUBSCRIPT_CALL.sub(lambda match: match.group(1) or "", line)


def squash(line):
    """A line with all whitespace taken out, so a re-indented or re-wrapped copy still matches."""
    return re.sub(r"\s+", "", line)


def harness_unexplained(left, added):
    """Of the lines removed from tests/e2e.py, those that are neither a print/echo nor added back.
    `added` is every line the diff adds to that file that no other rule used. Each can excuse only one."""
    spare = [squash(line) for line in added]
    kept = []
    for line in left:
        if PRINT_STATEMENT.match(line):
            continue
        if squash(line) in spare:
            spare.remove(squash(line))
        else:
            kept.append(line)
    return kept


def repo_modules(base):
    """A test for "this dotted name is a repo module", now or at the base ref (moves delete)."""
    proc = subprocess.run(["git", "ls-tree", "-r", "--name-only", base],
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    files = set(proc.stdout.splitlines())
    files |= {p.relative_to(ROOT).as_posix() for p in (ROOT / "agl").rglob("*.py")}
    files |= {p.name for p in ROOT.glob("*.py")}
    names = set()
    for file in files:
        if file.endswith(".py"):
            parts = file[:-3].removesuffix("/__init__").split("/")
            names |= {".".join(parts[:n]) for n in range(1, len(parts) + 1)}
    return names.__contains__


def read_tree(path):
    """A file as it is in the working tree, or nothing when it is gone."""
    file = ROOT / path
    return file.read_text(encoding="utf-8") if file.is_file() else ""


def hunks(diff):
    """(path, removed lines, added lines) for every hunk of a -U0 diff."""
    path, found, inside = "tests", [], False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            path, inside = line.split(" b/", 1)[-1], False
        elif line.startswith("@@"):
            found.append((path, [], []))
            inside = True
        elif inside and line.startswith("-"):
            found[-1][1].append(line[1:])
        elif inside and line.startswith("+"):
            found[-1][2].append(line[1:])
    return found


def modules_by_file(found, read):
    """The imported names of each changed file: what it imports now, plus the imports it lost."""
    names = {}
    for path, removed, _ in found:
        if path not in names:
            names[path] = imported_names(read(path))
        for line in removed:
            names[path] = {**imported_names(line.strip()), **names[path]}
    return names


def unexplained(removed, added, names, is_module):
    """(removed lines of one hunk that no rule allows, the added lines that excused none of them).
    Each added line can excuse only one removed line."""
    spare = [without_subscript_call(without_module_paths(line, names, is_module)) for line in added]
    free = list(added)
    left = []
    for line in removed:
        if IMPORT.match(line) or "patch(" in line or "patch.object(" in line:
            continue
        if line.strip() == "@unittest.expectedFailure":
            continue
        moved = without_module_paths(line, names, is_module)
        if moved in spare:
            free.pop(spare.index(moved))
            spare.remove(moved)
        else:
            left.append(line)
    return left, free


def offenders(diff, read, is_module):
    """(how many removed lines were checked, the ones to complain about as "path: line")."""
    found = hunks(diff)
    names = modules_by_file(found, read)
    checked, complaints = 0, []
    harness_free = []
    pending = []
    for path, removed, added in found:
        removed = [line for line in removed if line.strip()]  # blank lines carry no assertion
        checked += len(removed)
        left, free = unexplained(removed, added, names[path], is_module)
        if path == HARNESS:
            harness_free += free
            pending += left
        else:
            complaints += [f"{path}: {line}" for line in left]
    complaints += [f"{HARNESS}: {line}" for line in harness_unexplained(pending, harness_free)]
    return checked, complaints


def main():
    if len(sys.argv) != 2:
        print("usage: python scripts/check_test_moves.py BASE_REF")
        sys.exit(2)
    proc = subprocess.run(["git", "diff", "-U0", "--no-color", sys.argv[1], "--", "tests"],
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if proc.returncode != 0:
        print(proc.stderr.strip() or f"git diff versus {sys.argv[1]} failed")
        sys.exit(2)

    checked, complaints = offenders(proc.stdout, read_tree, repo_modules(sys.argv[1]))
    if complaints:
        print("\n".join(complaints))
        sys.exit(1)
    print(f"test moves ok ({checked} removed lines checked)")
    sys.exit(0)


if __name__ == "__main__":
    main()
