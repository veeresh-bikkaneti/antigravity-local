"""The two Windows shells and their exact commands. Pure core: no I/O, no environment reads.

We do not guess which shell the user is in. PSModulePath is set system-wide on Windows, so
Command Prompt users see it too and a guess lands them on the wrong commands. The two shells need
different launch and activate commands, and mixing them fails silently (a .ps1 typed in Command
Prompt does nothing). So the caller shows both, one line each.
"""

_SHELLS = (
    ("PowerShell", ".\\run.bat", ".\\venv\\Scripts\\Activate.ps1"),
    ("Command Prompt", "run.bat", "venv\\Scripts\\activate.bat"),
)


def windows_shells(platform):
    """((name, launch, activate), ...) for PowerShell and Command Prompt on Windows, else None."""
    if not str(platform or "").startswith("win"):
        return None
    return _SHELLS
