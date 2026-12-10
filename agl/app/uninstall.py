"""Clean uninstall use case: remove Homeport's own runtime state, keep the user's work.

Only Homeport's own files go: the venv, the .env copy, logs, the claim cache, the upgrade
state file and the per-user data folder (plus, through injected callables, the running server
and the Windows Startup entry). workspace/ is never a target: it holds the user's projects.
Things Homeport did not create (the repo folder itself, other tools' files, pulled models)
are listed as exact manual commands instead of being deleted here.
"""
import os
import shutil

from agl.app.bootstrap import _is_under

STATE_NAMES = ("venv", ".env", "logs", ".claim_cache.sqlite", ".antigravity_upgrade_state.json")

MANUAL_LINES = (
    "When you are ready, these last bits are yours to remove by hand:",
    "  The repo folder itself:  rmdir /s /q homeport   (Windows)   or   rm -rf ~/homeport   (macOS / Linux)",
    "  The shared agent home:   rmdir /s /q %USERPROFILE%\\.claude-local   or   rm -rf ~/.claude-local",
    "  A pulled model, per tag: ollama rm qwen2.5-coder:14b",
    "  A global npm package:    npm uninstall -g <package-name>",
)


def uninstall_targets(project_dir, data_dir=None):
    """The paths uninstall removes, in display order. workspace/ is never in this list."""
    targets = [os.path.join(str(project_dir), name) for name in STATE_NAMES]
    if data_dir:
        data = str(data_dir)
        root = os.path.abspath(str(project_dir))
        workspace = os.path.join(root, "workspace")
        # The data dir must sit strictly outside the project. HOMEPORT_HOME can point at
        # any folder (a parent, even the repo itself in another casing); deleting one that
        # holds the project would take workspace/ with it, the one thing uninstall never does.
        if not (_is_under(root, data) or _is_under(workspace, data)):
            targets.append(data)
    return targets


def _remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path) or os.path.islink(path):
        os.remove(path)


def run_uninstall(*, project_dir, data_dir=None, yes=False, input_fn=input, out=print,
                  stop_server=None, remove_startup=None):
    """Preview, confirm (unless yes), then remove. Returns 0 when done, 1 when the user said no."""
    targets = uninstall_targets(project_dir, data_dir)
    out("Homeport uninstall: here is exactly what will be removed:")
    for path in targets:
        out(f"  {path}")
    out(f"  Kept, always: {os.path.join(str(project_dir), 'workspace')} (your project files stay put)")
    if not yes:
        try:
            answer = input_fn("Remove the files above? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            out("Nothing was removed. Run it again whenever you are ready.")
            return 1
    if stop_server is not None:
        stop_server()
    if remove_startup is not None:
        remove_startup()
    for path in targets:
        _remove(path)
    leftovers = [path for path in targets if os.path.exists(path) or os.path.islink(path)]
    if leftovers:
        out("Some of Homeport's own files could not be removed (a running program was holding them).")
        out("Close this terminal and any running Homeport, then remove these by hand:")
        for path in leftovers:
            out(f"  {path}")
    else:
        out("Homeport's own files are gone. Your workspace/ folder was kept.")
    for line in MANUAL_LINES:
        out(line)
    return 0
