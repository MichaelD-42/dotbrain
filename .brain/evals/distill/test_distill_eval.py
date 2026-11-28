import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import distill_eval  # noqa: E402

CASE = {
    "id": "c",
    "expect": [
        {"kind": "decision", "quote": "we keep the cache local"},
        {"kind": "conflict", "quote": "drop the cache", "target": "decisions.md"},
    ],
    "decoys": ["go ahead and commit it"],
}


class ScoreTest(unittest.TestCase):
    def test_caught_needs_kind_quote_and_target(self):
        props = [
            {
                "kind": "decision",
                "target": "decisions.md",
                "evidence": "We  keep the `cache` local, right",
            },
            {
                "kind": "conflict",
                "target": ".brain/decisions.md",
                "evidence": "'Drop the cache' vs ...",
            },
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual(s["hits"], {"corrections": 1, "conflicts": 1})
        self.assertEqual(s["planted"], {"corrections": 1, "conflicts": 1})
        self.assertEqual((s["false"], s["unplanned"]), ([], []))

    def test_wrong_kind_or_target_misses(self):
        props = [
            {"kind": "backlog", "evidence": "we keep the cache local"},
            {"kind": "conflict", "target": "backlog.md", "evidence": "drop the cache"},
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual(s["missed"], ["we keep the cache local", "drop the cache"])

    def test_decoy_is_false_other_is_unplanned(self):
        props = [
            {"kind": "decision", "evidence": "Go ahead and commit it."},
            {"kind": "glossary", "evidence": "x"},
            "junk",
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual((len(s["false"]), len(s["unplanned"])), (1, 2))


if __name__ == "__main__":
    unittest.main()
