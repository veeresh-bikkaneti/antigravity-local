"""Home Chat page, the Fridge design: the code is read as text (no browser in unit tests), so each test names
the exact thing it guards. The real behaviour was also driven in a headless browser; see the PR."""
import re
import unittest
from pathlib import Path

from agl.core import home_chat as core

WEB = Path(__file__).resolve().parents[1] / "agl" / "ui" / "homeport_web"


def _js():
    return (WEB / "components" / "home-chat.js").read_text(encoding="utf-8")


def _css():
    return (WEB / "styles" / "home-chat.css").read_text(encoding="utf-8")


def _const(name):
    found = re.search(rf"^const {name} = (\d+);", _js(), re.MULTILINE)
    assert found, f"{name} is not declared in home-chat.js"
    return int(found.group(1))


class TestBudgetBarMatchesTheServer(unittest.TestCase):
    def test_the_page_constants_equal_the_core_limits(self):
        self.assertEqual(_const("MAX_FACTS"), core.MAX_FACTS)
        self.assertEqual(_const("FACTS_BUDGET"), core.MAX_FACTS_CHARS)

    def test_the_per_fact_overhead_the_bar_assumes_is_the_one_core_uses(self):
        # Facts of 97 characters cost 100 each, so exactly 20 fit in 2,000; at 98 they cost 101 and only 19 fit.
        # An overhead of 2 would give 20 for both, and an overhead of 4 would give 19 for both.
        def sent(length):
            facts = ["a" * length] * 25
            system = core.build_chat_request({}, [], "hi", facts=facts)["messages"][0]["content"]
            return sum(1 for line in system.splitlines() if line.startswith("- "))
        self.assertEqual(_const("FACT_OVERHEAD"), 3)
        self.assertEqual(sent(97), 20)
        self.assertEqual(sent(98), 19)


class TestFridgeUi(unittest.TestCase):
    def test_the_stop_button_starts_off_and_send_is_off_while_a_reply_is_on_its_way(self):
        js = _js()
        self.assertIn("stopBtn.disabled = true;", js)
        self.assertIn("refs.send.disabled = on;", js)
        self.assertIn("refs.stop.disabled = !on;", js)
        self.assertIn("if (busy) return;", js)

    def test_the_reset_question_starts_hidden_and_keep_it_closes_it(self):
        js = _js()
        self.assertIn("confirmBox.hidden = true;", js)
        self.assertIn('keepBtn.addEventListener("click", () => { confirmBox.hidden = true; });', js)
        self.assertIn(".home-chat [hidden] { display: none !important; }", _css())  # a flex box must still hide

    def test_picking_a_persona_ignores_a_reply_still_on_its_way(self):
        js = _js()
        select = js.split("function select(id) {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("controller = null;", select)
        self.assertIn("setBusy(false);", select)
        self.assertIn("if (controller === mine) { controller = null; setBusy(false); }", js)

    def test_a_saved_chat_is_shown_when_a_persona_is_picked_and_only_for_the_one_still_picked(self):
        js = _js()
        detail = js.split("async function loadDetail() {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("if (mine !== current) return;", detail)
        self.assertIn("for (const row of data.history || []) addLine(", detail)

    def test_cards_and_notes_are_drawn_as_text(self):
        js = _js()
        self.assertIn('el("span", "chat-card-sub", p.system_prompt || "No instructions yet.")', js)
        self.assertIn('el("span", "chat-fact", String(text))', js)
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function"):
            self.assertNotIn(bad, js)

    def test_enter_sends_a_message_and_saves_a_fact(self):
        js = _js()
        self.assertIn("onEnter(msg, send);", js)
        self.assertIn("onEnter(fact, rememberFact);", js)

    def test_every_control_has_a_name_a_screen_reader_can_read(self):
        js = _js()
        for label in ('"Message"', '"New fact"', '"Forget this note"', "New persona name",
                      "Instructions for this persona", "Preferred model (optional)"):
            self.assertIn(label, js)
        self.assertIn('log.setAttribute("role", "log");', js)
        self.assertIn('confirmBox.setAttribute("role", "alert");', js)
        self.assertIn('card.setAttribute("aria-pressed"', js)


class TestFridgeCss(unittest.TestCase):
    def test_colors_come_from_the_tokens_never_from_hex_values(self):
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", _css()), [])

    def test_the_layout_stacks_on_a_narrow_screen_and_buttons_are_big_enough_to_tap(self):
        css = _css()
        self.assertIn("@media (max-width: 760px)", css)
        self.assertIn("min-height: 44px", css)

    def test_every_class_the_page_builds_has_a_rule(self):
        classes = set(re.findall(r'el\("[a-z0-9]+", "([^"]+)"', _js()))
        names = {name for cls in classes for name in cls.split() if name.startswith("chat-")}
        missing = sorted(n for n in names if f".{n}" not in _css() and n not in ("chat-name", "chat-sys", "chat-model", "chat-msg", "chat-fact-input"))
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
