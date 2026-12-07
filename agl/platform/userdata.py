"""Where this tool keeps its own small files (the fail ledger, the Hugging Face cache) on the user's machine.

One place, one override: HOMEPORT_HOME wins, then ANTIGRAVITY_LOCAL_HOME (the name before the
rename, still honored). Else ~/.homeport, unless ~/.antigravity-local already exists from an
install made before the rename, in which case that folder keeps being used so nothing is orphaned.
Callers pass `home=` or `env=` so tests never touch the real one. The folder is not created here;
writers make it on first use.
"""
import os
from pathlib import Path


def data_dir(home=None, env=None):
    env = os.environ if env is None else env
    for key in ("HOMEPORT_HOME", "ANTIGRAVITY_LOCAL_HOME"):
        custom = (env.get(key) or "").strip()
        if custom:
            return Path(custom)
    base = Path(home or os.path.expanduser("~"))
    old = base / ".antigravity-local"
    return old if old.is_dir() else base / ".homeport"
