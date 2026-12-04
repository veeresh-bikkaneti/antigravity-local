"""The pure read side of the fail ledger: the latest entry for a model decides."""
from agl.core import menu


def latest(model_ref, entries):
    want = menu._norm(str(model_ref))
    found = None
    for item in entries or []:
        if menu._norm(item["modelRef"]) == want:
            found = item  # later lines win
    return found


def status(model_ref, entries):
    """'pass', 'fail' or 'unproven'. The latest entry for the model decides."""
    item = latest(model_ref, entries)
    return item["verdict"] if item else "unproven"
