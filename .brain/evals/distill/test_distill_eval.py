import json
import re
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

    def test_quote_in_text_counts_decoy_in_text_does_not(self):
        props = [
            {
                "kind": "conflict",
                "target": "decisions.md",
                "text": "Delete: Drop the cache",
                "evidence": "two entries disagree",
            },
            {"kind": "glossary", "text": "go ahead and commit it", "evidence": "x"},
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual(
            (s["hits"]["conflicts"], len(s["false"]), len(s["unplanned"])), (1, 0, 1)
        )

    def test_decoy_is_false_other_is_unplanned(self):
        props = [
            {"kind": "decision", "evidence": "Go ahead and commit it."},
            {"kind": "glossary", "evidence": "x"},
            "junk",
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual((len(s["false"]), len(s["unplanned"])), (1, 2))


class CasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = distill_eval.load_cases()

    def test_quotes_and_decoys_appear_in_their_case(self):
        for c in self.cases:
            text = distill_eval.norm(
                json.dumps(c["brain"]) + json.dumps(c["exchanges"])
            )
            for q in [e["quote"] for e in c["expect"]] + c["decoys"]:
                self.assertIn(distill_eval.norm(q), text, (c["id"], q))

    def test_no_decoy_overlaps_a_quote(self):
        for c in self.cases:
            for d in map(distill_eval.norm, c["decoys"]):
                for q in (distill_eval.norm(e["quote"]) for e in c["expect"]):
                    self.assertFalse(d in q or q in d, (c["id"], d, q))

    def test_quotes_are_plain_and_long_enough(self):
        for c in self.cases:
            for q in [e["quote"] for e in c["expect"]] + c["decoys"]:
                self.assertNotIn("`", q, c["id"])
                self.assertGreaterEqual(len(q.split()), 4, (c["id"], q))

    def test_prompts_dont_name_the_kind(self):
        banned = re.compile(r"\b(record|decision|backlog|glossary|rubric)s?\b", re.I)
        for c in self.cases:
            for x in c["exchanges"]:
                self.assertIsNone(banned.search(x["prompt"]), (c["id"], x["prompt"]))

    def test_coverage(self):
        kinds = {e["kind"] for c in self.cases for e in c["expect"]}
        self.assertLessEqual(
            {"rubric", "glossary", "decision", "backlog", "user-memory", "conflict"},
            kinds,
        )
        self.assertTrue(any(not c["expect"] for c in self.cases))  # clean control
        ids = [c["id"] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
