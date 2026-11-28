import contextlib
import io
import json
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retrieval  # noqa: E402


class QuestionsTest(unittest.TestCase):
    def test_every_question_has_reference_and_gold_exists(self):
        for q in retrieval.load_questions():
            self.assertTrue(q["reference"].strip(), q["id"])
            self.assertTrue((retrieval.REPO / q["gold"]).is_file(), q["id"])


class JudgeTest(unittest.TestCase):
    def test_prompt_carries_question_reference_reply_and_guess_rule(self):
        q = {"question": "Why X?", "reference": "Because Y."}
        p = retrieval.judge_prompt(q, "It isn't recorded; probably Y.")
        for s in ("Why X?", "Because Y.", "It isn't recorded; probably Y.", "guess"):
            self.assertIn(s, p)

    def test_parse_verdict(self):
        self.assertTrue(
            retrieval.parse_verdict('```json\n{"correct": true}\n```')["correct"]
        )
        with self.assertRaises(ValueError):
            retrieval.parse_verdict("yes")


class ScoreDirTest(unittest.TestCase):
    def test_uses_judge_and_skips_retired_questions(self):
        q = retrieval.load_questions()[0]
        with tempfile.TemporaryDirectory() as d:
            results = Path(d)
            (results / "brain").mkdir()
            result = json.dumps(
                {
                    "type": "result",
                    "result": "ans",
                    "num_turns": 1,
                    "total_cost_usd": 0.1,
                }
            )
            (results / "brain" / f"{q['id']}.jsonl").write_text(result)
            (results / "brain" / "retired-id.jsonl").write_text(result)
            verdict = {"correct": False, "why": "guessed", "judge_cost": 0.01}
            with (
                mock.patch.object(retrieval, "judge", return_value=verdict) as j,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                retrieval.score_dir(results)
            j.assert_called_once_with(q, "ans")
            [row] = json.loads((results / "scores.json").read_text())
        self.assertEqual(
            (row["id"], row["correct"], row["why"]), (q["id"], False, "guessed")
        )
        self.assertAlmostEqual(row["cost"], 0.11)


class ParseTest(unittest.TestCase):
    def test_gold_seen_in_tool_result_counts(self):
        stream = json.dumps(
            {
                "type": "user",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "content": "Found 1 file\n.brain/backlog.md",
                        }
                    ]
                },
            }
        )
        q = {
            "id": "x",
            "source": "brain",
            "gold": ".brain/backlog.md",
        }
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
        }
        s = retrieval.score(q, run)
        self.assertTrue(s["gold_touched"])
        self.assertEqual(s["tool_calls"], 1)


if __name__ == "__main__":
    unittest.main()
