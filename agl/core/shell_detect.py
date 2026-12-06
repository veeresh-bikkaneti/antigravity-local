"""Which Windows shell is this, and what are its exact commands? Pure core: no I/O.

PowerShell shows itself through PSModulePath in the environment; without it a Windows
terminal is treated as Command Prompt. The two shells need different launch and activate
commands, and mixing them fails silently (a .ps1 typed in Command Prompt does nothing).
"""


def windows_shell(platform, environ):
    """(shell name, launch command, activate command) on Windows, else None."""
    if not str(platform or "").startswith("win"):
        return None
    if (environ or {}).get("PSModulePath"):
        return ("PowerShell", ".\\run.bat", ".\\venv\\Scripts\\Activate.ps1")
    return ("Command Prompt", "run.bat", "venv\\Scripts\\activate.bat")
