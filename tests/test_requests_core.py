"""Request-log maths (agl.core.requests): speed, reuse, view rows, timeline bars and inspector numbers."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agl.core import requests  # noqa: E402


def row(**extra):
    base = {"t": "2026-12-02T10:00:00+00:00", "agent": "aider", "endpoint": "/api/chat", "model": "m:1b",
            "prompt": 200, "reused": 50, "answer": 80, "read_s": 1.0, "write_s": 4.0, "status": "Done"}
    base.update(extra)
    return base


class Speed(unittest.TestCase):
    def test_tokens_per_second(self):
        self.assertEqual(requests.speed(row()), 20.0)

    def test_none_when_a_number_is_missing_or_zero(self):
        self.assertIsNone(requests.speed(row(answer=None)))
        self.assertIsNone(requests.speed(row(write_s=0)))
        self.assertIsNone(requests.speed(row(write_s=None)))


class ReusePct(unittest.TestCase):
    def test_share_of_the_prompt_from_cache(self):
        self.assertEqual(requests.reuse_pct(row()), 25.0)

    def test_none_when_the_prompt_is_unknown(self):
        self.assertIsNone(requests.reuse_pct(row(prompt=None)))
        self.assertIsNone(requests.reuse_pct(row(prompt=0)))


class ViewRows(unittest.TestCase):
    def test_newest_first_with_speed_and_reuse(self):
        rows = [row(model="old"), row(model="new", answer=None)]
        views = requests.view_rows(rows)
        self.assertEqual([v["model"] for v in views], ["new", "old"])
        self.assertIsNone(views[0]["speed"])
        self.assertEqual(views[1]["speed"], 20.0)
        self.assertEqual(views[1]["reuse_pct"], 25.0)

    def test_limit_keeps_the_newest_rows(self):
        rows = [row(model=f"m{i}") for i in range(5)]
        self.assertEqual([v["model"] for v in requests.view_rows(rows, limit=2)], ["m4", "m3"])

    def test_empty_input_gives_an_empty_list(self):
        self.assertEqual(requests.view_rows(None), [])


class TimelineBars(unittest.TestCase):
    def test_heights_scale_to_the_largest_answer(self):
        rows = [row(answer=10), row(answer=40), row(answer=None)]
        self.assertEqual(requests.timeline_bars(rows), [25, 100, 0])

    def test_only_the_newest_n_rows_are_drawn(self):
        rows = [row(answer=i + 1) for i in range(10)]
        bars = requests.timeline_bars(rows, n=3)
        self.assertEqual(bars, [80, 90, 100])

    def test_all_zero_when_no_answers(self):
        self.assertEqual(requests.timeline_bars([row(answer=None)]), [0])
        self.assertEqual(requests.timeline_bars([]), [])


class Inspector(unittest.TestCase):
    def test_the_numbers_for_one_request(self):
        self.assertEqual(requests.inspector(row()), {
            "prompt": 200.0, "answer": 80.0, "reused": 50.0, "read_s": 1.0, "write_s": 4.0,
            "speed": 20.0, "reuse_pct": 25.0})

    def test_missing_numbers_stay_none(self):
        numbers = requests.inspector({"status": "Cut"})
        self.assertIsNone(numbers["prompt"])
        self.assertIsNone(numbers["speed"])


if __name__ == "__main__":
    unittest.main()
