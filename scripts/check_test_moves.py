"""R13 guard for refactors: versus BASE_REF, every removed or changed line under tests/ must be an
import line, a patch()/patch.object() target line, or a call that only followed its function to a
new module (run.main() became shell.main(), everything else untouched, in the same hunk).
Added lines are free.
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


def imported_names(source):
    """Every name an import statement binds in this source. Unparsable source binds nothing."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    return {alias.asname or alias.name.split(".")[0]
            for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names}


def without_module_paths(line, modules):
    """The line with `module.` paths taken off its calls. Other objects keep their names."""
    def strip(match):
        path = match.group(2)
        return "" if path and path.split(".")[0] in modules else match.group(0)
    return STRING_OR_CALL_PATH.sub(strip, line)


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
            names[path] |= imported_names(line.strip())
    return names


def unexplained(removed, added, modules):
    """Removed lines of one hunk that no rule allows. Each added line can excuse only one."""
    spare = [without_module_paths(line, modules) for line in added]
    left = []
    for line in removed:
        if IMPORT.match(line) or "patch(" in line or "patch.object(" in line:
            continue
        moved = without_module_paths(line, modules)
        if moved in spare:
            spare.remove(moved)
        else:
            left.append(line)
    return left


def offenders(diff, read=read_tree):
    """(how many removed lines were checked, the ones to complain about as "path: line")."""
    found = hunks(diff)
    modules = modules_by_file(found, read)
    checked, complaints = 0, []
    for path, removed, added in found:
        removed = [line for line in removed if line.strip()]  # blank lines carry no assertion
        checked += len(removed)
        complaints += [f"{path}: {line}" for line in unexplained(removed, added, modules[path])]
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

    checked, complaints = offenders(proc.stdout)
    if complaints:
        print("\n".join(complaints))
        sys.exit(1)
    print(f"test moves ok ({checked} removed lines checked)")
    sys.exit(0)


if __name__ == "__main__":
    main()
