"""The scrum board's dashboard math, run for real under Node with fixed data (skipped where Node is missing)."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from real_tool import real_tool  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (ROOT / "site" / "scripts").as_uri()  # a file:// URL, which Node needs for imports on Windows
NODE = shutil.which("node")

PROBE = """
import { parseIteration, tideTable, goalChannels } from "%(s)s/board-charts.mjs";
import { parseCards, parseGoals, parseSections, render, STATUSES } from "%(s)s/build-board.mjs";
import { readFileSync } from "node:fs";
const out = {};
const inline = (x) => x;
out.iter = [parseIteration("Dec 9 to Dec 10, 2026"), parseIteration("Dec 28 to Jan 3, 2027"), parseIteration("Dec 9 to 10, 2026")];
const iteration = { start: "2026-12-09", end: "2026-12-10" };
const now = new Date("2026-12-10T12:00:00Z");
// 3 merges on Dec 9, 1 on Dec 10, 1 on Nov 14, and one outside the 42-day window (Oct 1).
const dates = ["2026-12-09", "2026-12-09", "2026-12-09", "2026-12-10", "2026-11-14", "2026-10-01"];
out.tide = tideTable({ merges: { dates }, now, iteration });
out.shallow = tideTable({ merges: { dates: null, why: "this checkout is shallow" }, now, iteration });
const goals = [{ id: "G1", name: "One", when: "Next", note: "n", hue: 10 }, { id: "G2", name: "Two", when: "Next", note: "n", hue: 20 }, { id: "G3", name: "Three", when: "Next", note: "n", hue: 30 }];
const card = (id, goal, status, lane = "Product") => ({ id, goal, status, lane });
const cards = [card("A-1", "G1", "Done"), card("A-2", "G1", "Done"), card("A-3", "G2", "Done"), card("A-4", "G2", "Backlog"), card("A-5", "G3", "Backlog")];
out.goals = goalChannels({ goals, cards, statuses: STATUSES, inline });
const kanban = readFileSync("%(r)s/docs/KANBAN.md", "utf8");
const bad = (fn) => { try { fn(); return null; } catch (e) { return e.message; } };
const sections = parseSections(kanban);
out.errors = [
  bad(() => parseIteration("someday")),
  bad(() => parseGoals({ bullets: ["G1: A | Sometime | x"] })),
  bad(() => parseCards({ rows: [["A-1", "Product", "Build", "Done", "S", "Epic", "-", "t", "p"]] }, goals)),
  bad(() => parseCards({ rows: [["A-1", "Product", "Build", "Done", "S", "Bug", "G9", "t", "p"]] }, goals)),
];
const edit = (fn) => bad(() => render({ kanban: fn(kanban), ledger: "", merges: { dates }, now }));
const row = (k) => k.split("\\n").find((l) => l.startsWith("| D-04 |"));
out.hostile = {
  pipe: edit((k) => k.replace(row(k), row(k).replace("Home Chat page says", "Home Chat | page says"))),
  noColon: edit((k) => k.replace("- Unit tests: 2,000+", "- Unit tests 2,000+")),
  noDecisions: edit((k) => k.replace("## Decisions", "## Notes")),
};
const evil = render({ kanban: kanban.replace("**Tester prompts**", "<img src=x onerror=alert(1)> **Tester prompts**"), ledger: "", merges: { dates }, now });
out.escaped = { raw: evil.includes("<img src=x"), shown: evil.includes("&lt;img src=x") };
const html = render({ kanban, ledger: "", merges: { dates }, now });
out.page = { goalCount: (html.match(/class="goal"/g) || []).length, cardCount: (html.match(/class="cardlet"/g) || []).length, tide: html.includes('class="tide"'), types: html.includes('data-type="Bug"') };
console.log(JSON.stringify(out));
""" % {"s": SCRIPTS, "r": ROOT.as_posix()}


@real_tool
@unittest.skipUnless(NODE, "node is not installed")
class BoardRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run([NODE, "--input-type=module", "-e", PROBE], capture_output=True, text=True, timeout=60)
        if run.returncode:
            raise AssertionError(run.stderr)
        cls.out = json.loads(run.stdout)

    def test_iteration_dates_parse_including_a_year_boundary(self):
        one, crossing, short = self.out["iter"]
        self.assertEqual(one, {"start": "2026-12-09", "end": "2026-12-10"})
        self.assertEqual(crossing, {"start": "2026-12-28", "end": "2027-01-03"})
        self.assertEqual(short, {"start": "2026-12-09", "end": "2026-12-10"})

    def test_tide_table_counts_real_merge_dates_in_the_window_only(self):
        tide = self.out["tide"]
        self.assertEqual(tide.count('class="day"'), 42)
        self.assertIn("Dec 9: 3 pull requests merged", tide)
        self.assertIn("Dec 10: 1 pull request merged", tide)
        self.assertIn("Nov 14: 1 pull request merged", tide)
        self.assertIn("5 pull requests merged in 6 weeks", tide)  # Oct 1 is outside the window
        self.assertIn("busiest day 3 on Dec 9", tide)
        self.assertIn("4 in this iteration", tide)
        self.assertEqual(tide.count("data-iter"), 2)  # Dec 9 and Dec 10

    def test_tide_table_says_so_instead_of_drawing_when_history_is_missing(self):
        self.assertIn("full git history", self.out["shallow"])
        self.assertIn("shallow", self.out["shallow"])
        self.assertNotIn('class="day"', self.out["shallow"])

    def test_goal_channels_report_docked_under_way_and_moored(self):
        goals = self.out["goals"]
        self.assertIn('data-state="docked"', goals)  # G1: both cards done
        self.assertIn('data-state="under-way"', goals)  # G2: one of two done
        self.assertIn('data-state="moored"', goals)  # G3: nothing started
        self.assertIn("G1 One: 2 of 2 cards done", goals)
        self.assertIn("G2 Two: 1 of 2 cards done", goals)

    def test_bad_iteration_goal_type_or_goal_reference_fails_the_build(self):
        iteration, goal, kind, ref = self.out["errors"]
        self.assertIn("Dec 9 to Dec 10, 2026", iteration)
        self.assertIn("This iteration, Next", goal)
        self.assertIn("type must be one of", kind)
        self.assertIn('unknown goal "G9"', ref)

    def test_the_real_markdown_renders_every_goal_and_card(self):
        page = self.out["page"]
        text = (ROOT / "docs" / "KANBAN.md").read_text(encoding="utf-8")
        self.assertEqual(page["goalCount"], len(re.findall(r"^- G\d+:", text, flags=re.M)))
        self.assertEqual(page["cardCount"], text.count("\n| D-") + text.count("\n| R-") + text.count("\n| N-") + text.count("\n| B-"))
        self.assertTrue(page["tide"])
        self.assertTrue(page["types"])

    def test_hand_edit_mistakes_fail_the_build_instead_of_rendering_wrong(self):
        hostile = self.out["hostile"]
        self.assertIn("expected 9", hostile["pipe"])  # a | in card text used to shift text into the Proof cell
        self.assertIn('needs a "Label: value" colon', hostile["noColon"])
        self.assertIn('missing the "## decisions" section', hostile["noDecisions"])

    def test_raw_html_in_the_markdown_is_shown_as_text_never_rendered(self):
        self.assertFalse(self.out["escaped"]["raw"])
        self.assertTrue(self.out["escaped"]["shown"])

    def test_the_decision_log_is_on_the_page(self):
        text = (ROOT / "docs" / "KANBAN.md").read_text(encoding="utf-8")
        section = text[text.index("## Decisions"):text.index("## Goals")]
        self.assertGreaterEqual(len(re.findall(r"^- .+\|.+\|.+$", section, flags=re.M)), 3)  # decision | why | revisit

    def test_unit_job_installs_the_site_deps_so_this_test_can_import_marked(self):
        wf = (ROOT / ".github" / "workflows" / "docker.yml").read_text(encoding="utf-8")
        self.assertLess(wf.index("npm ci"), wf.index("python -m unittest discover"))

    def test_pages_workflow_checks_out_full_history_for_the_tide_table(self):
        wf = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("fetch-depth: 0", wf)


if __name__ == "__main__":
    unittest.main()
