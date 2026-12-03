"""agl.core.requests: row_for keeps no prompt or answer text, agent_name maps User-Agent strings, /v1 usage is read."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agl.core import requests  # noqa: E402

SECRET = "SECRET PROMPT"


def _meta(**extra):
    base = {"path": "/api/chat", "model": "demo:7b", "start": 0.0, "first": 1.0, "end": 3.0,
            "agent": "aider", "cut": False, "http_status": 200}
    base.update(extra)
    return base


class RowFor(unittest.TestCase):
    def test_no_prompt_or_answer_text_reaches_a_row(self):
        meta = _meta(prompt_text=SECRET, messages=[{"content": SECRET}])
        final = {"done": True, "response": SECRET, "message": {"content": SECRET}, "eval_count": 3}
        row = requests.row_for(meta, final)
        self.assertNotIn(SECRET, json.dumps(row))
        self.assertNotIn("prompt_text", row)

    def test_native_counts_are_read(self):
        final = {"prompt_eval_count": 7, "prompt_eval_cached_count": 2, "eval_count": 3,
                 "prompt_eval_duration": 1_500_000_000, "eval_duration": 2_000_000_000}
        row = requests.row_for(_meta(), final)
        self.assertEqual((row["prompt"], row["reused"], row["answer"]), (7, 2, 3))
        self.assertEqual((row["read_s"], row["write_s"]), (1.5, 2.0))
        self.assertEqual(row["status"], "Done")

    def test_v1_usage_is_read(self):
        final = {"usage": {"prompt_tokens": 10, "completion_tokens": 4, "prompt_tokens_details": {"cached_tokens": 2}}}
        row = requests.row_for(_meta(path="/v1/chat/completions"), final)
        self.assertEqual((row["prompt"], row["reused"], row["answer"]), (10, 2, 4))

    def test_v1_reply_without_usage_gives_none_counts(self):
        row = requests.row_for(_meta(path="/v1/chat/completions"), {"choices": []})
        self.assertIsNone(row["prompt"])
        self.assertIsNone(row["reused"])
        self.assertIsNone(row["answer"])

    def test_cut_and_error_statuses(self):
        self.assertEqual(requests.row_for(_meta(cut=True))["status"], "Cut")
        self.assertEqual(requests.row_for(_meta(http_status=500))["status"], "Error")


class AgentName(unittest.TestCase):
    def test_known_agents_map(self):
        self.assertEqual(requests.agent_name("aider/0.50.1 Python/3.12"), "aider")
        self.assertEqual(requests.agent_name("GitHubCopilotChat/0.22.4"), "copilot")
        self.assertEqual(requests.agent_name("claude-cli/1.0.3 (external, cli)"), "claude-code")

    def test_unknown_and_empty_are_other(self):
        self.assertEqual(requests.agent_name("Mozilla/5.0 (Windows NT 10.0)"), "other")
        self.assertEqual(requests.agent_name(""), "other")
        self.assertEqual(requests.agent_name(None), "other")


if __name__ == "__main__":
    unittest.main()
