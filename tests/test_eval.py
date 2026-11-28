import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".brain/evals/retrieval"))
import retrieval  # noqa: E402


class CorrectTest(unittest.TestCase):
    def test_all_groups_must_match(self):
        expect = [["drift"], ["every repo", "one place"]]
        self.assertTrue(retrieval.correct("Copies DRIFT; fix it in one place.", expect))
        self.assertFalse(retrieval.correct("Copies drift.", expect))

    def test_question_patterns_compile_and_gold_exists(self):
        for q in retrieval.load_questions():
            for group in q["expect"]:
                for p in group:
                    re.compile(p)
            self.assertTrue((retrieval.REPO / q["gold"]).is_file(), q["id"])


class ParseTest(unittest.TestCase):
    def test_gold_seen_in_tool_result_counts(self):
        stream = json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "content": "Found 1 file\n.brain/backlog.md"}]}})
        q = {"id": "x", "source": "brain", "gold": ".brain/backlog.md", "expect": [["x"]]}
        self.assertTrue(retrieval.score(q, retrieval.parse(stream))["gold_touched"])

    def test_extracts_answer_tools_usage(self):
        stream = "\n".join(
            json.dumps(e)
            for e in [
                {"type": "system"},
                {
                    "type": "assistant",
                    "message": {
                        "content": [
                            {"type": "text", "text": "x"},
                            {
                                "type": "tool_use",
                                "input": {"file_path": "/s/.brain/backlog.md"},
                            },
                        ]
                    },
                },
                {
                    "type": "result",
                    "result": "Ten.",
                    "num_turns": 2,
                    "total_cost_usd": 0.01,
                },
            ]
        )
        run = retrieval.parse(stream + "\nnot json")
        self.assertEqual((run["answer"], run["turns"], run["cost"]), ("Ten.", 2, 0.01))
        q = {
            "id": "x",
            "source": "brain",
            "gold": ".brain/backlog.md",
            "expect": [["ten"]],
        }
        s = retrieval.score(q, run)
        self.assertTrue(s["correct"] and s["gold_touched"])
        self.assertEqual(s["tool_calls"], 1)


if __name__ == "__main__":
    unittest.main()
