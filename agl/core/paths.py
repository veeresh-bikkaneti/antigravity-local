"""Path containment: is one path the same as, or inside, another?

Pure string work (stdlib only, no filesystem reads). The system-folder guard and the uninstall
guard both ask this question, so both get the same answer. Both sides are normalized first:
forward slashes, no trailing slash, and folded case, so a backslash, a slash or a different
case in a folder name never changes the result. Case folding happens on every OS, as it always
has here.
"""
import os


def _norm(path):
    """One comparable form for a path: forward slashes, no trailing slash, folded case."""
    return os.path.normpath(str(path).replace("\\", "/")).replace("\\", "/").rstrip("/").casefold()


def is_under(child, root):
    r"""True when child is root or inside it. Different drives share no path, so they are never under.

    A drive root ("C:\") or the filesystem root ("/") contains everything below it; a sibling
    that only shares a name prefix (C:\Windows.old next to C:\Windows) is not inside.
    """
    if not root:
        return False
    child_n, root_n = _norm(child), _norm(root)
    return child_n == root_n or child_n.startswith(root_n + "/")
