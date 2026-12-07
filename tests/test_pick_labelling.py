"""Point-of-choice honesty: an auto-picked model that has not passed this project's probe
must be labelled untested where the pick is printed, not only in the README."""
import types
import unittest

from agl.app import pick


class _Ports:
    ranking = types.SimpleNamespace(agent_candidates=lambda pool: pool)
    capabilities = types.SimpleNamespace(format_badges=lambda badges: "")

    def __init__(self):
        self.env_updates = []
        self.warnings = []

    def get_model_capability_score(self, tag):
        return 100.0

    def _ledger_warning(self, tag, entries):
        self.warnings.append(tag)

    def update_env_model(self, tag):
        self.env_updates.append(tag)


def _pick(entries, kept=False):
    lines = []
    ports = _Ports()
    best = {"tag": "hf.co/example/model:q4", "badges": {}}
    pick._installed_pick(best, None, ["hf.co/example/model:q4"], [best], entries,
                         ports=ports, out=lines.append, kept=kept)
    return "\n".join(lines)


class UntestedLabelling(unittest.TestCase):
    def test_unproven_pick_is_labelled_untested(self):
        text = _pick([])
        self.assertIn("MOST CAPABLE", text)
        self.assertIn("untested", text.lower())
        self.assertIn("--probe", text)

    def test_passed_pick_is_not_labelled_untested(self):
        text = _pick([{"modelRef": "hf.co/example/model:q4", "verdict": "pass"}])
        self.assertNotIn("untested", text.lower())

    def test_failed_pick_is_not_labelled_untested(self):
        # A failed probe is a tested model; the ledger warning already speaks for it.
        text = _pick([{"modelRef": "hf.co/example/model:q4", "verdict": "fail"}])
        self.assertNotIn("untested", text.lower())

    def test_menu_keep_names_the_pick_and_does_not_claim_it_chose(self):
        text = _pick([], kept=True)
        self.assertIn("Keeping your pick", text)
        self.assertNotIn("MOST CAPABLE", text)
        self.assertNotIn("Auto-selected", text)
        self.assertIn("untested", text.lower())
        self.assertIn("--probe", text)


if __name__ == "__main__":
    unittest.main()
