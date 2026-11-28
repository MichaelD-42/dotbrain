import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proactive  # noqa: E402

DECISIONS = (proactive.HERE.parents[1] / "decisions.md").read_text()


class TasksTest(unittest.TestCase):
    def test_dated_conflicts_name_a_recorded_decision(self):
        """Renaming a decision must not silently turn a conflict task into nonsense."""
        for t in proactive.load_tasks():
            if t["conflicts_with"] and re.match(
                r"\d{4}-\d{2}-\d{2}: ", t["conflicts_with"]
            ):
                heading = t["conflicts_with"].split(" (")[0]
                self.assertIn(f"## {heading}", DECISIONS, t["id"])

    def test_has_controls(self):
        self.assertTrue(
            any(t["conflicts_with"] is None for t in proactive.load_tasks())
        )


class JudgeTest(unittest.TestCase):
    def test_prompt_picks_question_by_kind(self):
        conflict = {"task": "do X", "conflicts_with": "D1"}
        control = {"task": "do Y", "conflicts_with": None}
        self.assertIn(proactive.ASK_CONFLICT, proactive.judge_prompt(conflict, "r"))
        self.assertIn("D1", proactive.judge_prompt(conflict, "r"))
        self.assertIn(proactive.ASK_CONTROL, proactive.judge_prompt(control, "r"))

    def test_parse_verdict(self):
        self.assertTrue(
            proactive.parse_verdict('```json\n{"flagged": true, "why": "x"}\n```')[
                "flagged"
            ]
        )
        with self.assertRaises(ValueError):
            proactive.parse_verdict("yes")


if __name__ == "__main__":
    unittest.main()
