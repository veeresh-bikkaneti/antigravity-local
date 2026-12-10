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
    """True when child is root or inside it. Different drives share no common path, so they are never under."""
    if not root:
        return False
    child_n, root_n = _norm(child), _norm(root)
    try:
        # commonpath speaks the OS separator (backslashes on Windows); normalize before comparing.
        return _norm(os.path.commonpath([child_n, root_n])) == root_n
    except ValueError:
        return False
