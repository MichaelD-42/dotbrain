import contextlib
import io
import json
import re
import sys
import tempfile
import subprocess
import unittest
from unittest import mock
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
        self.assertEqual((s["hits"]["conflicts"], len(s["false"]), len(s["unplanned"])), (1, 0, 1))

    def test_decoy_is_false_other_is_unplanned(self):
        props = [
            {"kind": "decision", "evidence": "Go ahead and commit it."},
            {"kind": "glossary", "evidence": "x"},
            "junk",
        ]
        s = distill_eval.score_case(CASE, props)
        self.assertEqual((len(s["false"]), len(s["unplanned"])), (1, 2))


class MatchingTest(unittest.TestCase):
    def test_text_field_checks_which_side_is_deleted(self):
        case = {
            "expect": [{"kind": "conflict", "quote": "keep the old one", "target": "decisions.md", "field": "text"}],
            "decoys": [],
        }
        wrong = {
            "kind": "conflict",
            "target": "decisions.md",
            "text": "Delete: use the new one",
            "evidence": "keep the old one vs use the new one",
        }
        right = {**wrong, "text": "Delete: keep the old one"}
        self.assertEqual(distill_eval.score_case(case, [wrong])["missed"], ["keep the old one"])
        self.assertEqual(distill_eval.score_case(case, [right])["missed"], [])

    def test_catch_that_also_quotes_a_decoy_is_not_false(self):
        p = {"kind": "decision", "evidence": "we keep the cache local. go ahead and commit it"}
        s = distill_eval.score_case(CASE, [p])
        self.assertEqual((s["hits"]["corrections"], s["false"]), (1, []))

    def test_target_and_kind_spelling_variants_match(self):
        case = {
            "expect": [{"kind": "user-memory", "quote": "two plain sentences are enough", "target": "rubrics/x.md"}],
            "decoys": [],
        }
        for target in ("./rubrics/x.md", "/.brain/rubrics/x.md", ".brain/rubrics/x.md"):
            for kind in ("user memory", "User_Memory"):
                p = {"kind": kind, "target": target, "evidence": "Two plain sentences are enough."}
                self.assertEqual(distill_eval.score_case(case, [p])["missed"], [], (kind, target))

    def test_quote_across_an_ellipsis_or_curly_quotes(self):
        self.assertTrue(
            distill_eval.contains(
                "he said “stop giving me … lists for summaries” today", "stop giving me bullet lists for summaries"
            )
        )
        self.assertTrue(distill_eval.contains("it’s fast enough today", "it's fast enough today"))
        self.assertFalse(distill_eval.contains("stop giving me ... cake", "stop giving me bullet lists"))


class CasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = distill_eval.load_cases()

    def test_quotes_and_decoys_appear_in_their_case(self):
        for c in self.cases:
            text = distill_eval.norm(json.dumps(c["brain"]) + json.dumps(c["exchanges"]))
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
        banned = re.compile(r"\b(record|decision|backlog|glossary|rubric|project)s?\b", re.I)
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


class RunnerTest(unittest.TestCase):
    def test_build_prompt_carries_brain_and_exchanges(self):
        case = {
            "brain": {
                "decisions.md": "# Decisions\n\n## 2026-11-01: keep it",
                "journal/2026-11-02.md": "# j\n\n## did a thing",
            },
            "exchanges": [{"reply": "done", "prompt": "no, use tabs"}],
        }
        with tempfile.TemporaryDirectory() as d:
            p = distill_eval.build_prompt(case, Path(d))
        for s in ("## 2026-11-01: keep it", "## did a thing", "no, use tabs", "session s0"):
            self.assertIn(s, p)

    def test_build_prompt_without_exchanges(self):
        with tempfile.TemporaryDirectory() as d:
            p = distill_eval.build_prompt({"brain": {"backlog.md": "# Backlog"}, "exchanges": []}, Path(d))
        self.assertIn("(no new prompts)", p)

    def test_ask_runs_claude_inside_the_staged_brain(self):
        seen = {}

        def fake_run(cmd, **kw):
            seen["staged"] = (Path(kw["cwd"]) / ".brain/backlog.md").is_file()
            return subprocess.CompletedProcess(cmd, 0, stdout='{"result": "[]"}', stderr="")

        with tempfile.TemporaryDirectory() as d, mock.patch.object(distill_eval.subprocess, "run", fake_run):
            distill_eval.ask({"brain": {"backlog.md": "# Backlog"}, "exchanges": []}, "sonnet", Path(d) / "c.0.json")
        self.assertTrue(seen["staged"])

    def test_ask_timeout_leaves_an_error_row(self):
        case = distill_eval.load_cases()[0]
        boom = mock.Mock(side_effect=subprocess.TimeoutExpired("claude", 900))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(distill_eval.subprocess, "run", boom):
            distill_eval.ask(case, "sonnet", Path(d) / f"{case['id']}.0.json")
            with contextlib.redirect_stdout(io.StringIO()):
                distill_eval.score_dir(Path(d))
            [row] = json.loads((Path(d) / "scores.json").read_text())
            self.assertTrue((Path(d) / f"{case['id']}.0.err").is_file())
        self.assertTrue(row["error"])

    def test_score_dir_can_leave_scores_json_alone(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "scores.json").write_text("recorded")
            with contextlib.redirect_stdout(io.StringIO()):
                distill_eval.score_dir(Path(d), write=False)
            self.assertEqual((Path(d) / "scores.json").read_text(), "recorded")

    def test_is_error_payload_is_an_error_row(self):
        case = distill_eval.load_cases()[0]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / f"{case['id']}.0.json").write_text(json.dumps({"is_error": True, "result": "API Error: []"}))
            with contextlib.redirect_stdout(io.StringIO()):
                distill_eval.score_dir(Path(d))
            [row] = json.loads((Path(d) / "scores.json").read_text())
        self.assertIn("API Error", row["error"])

    def test_score_dir_scores_saved_replies_and_errors(self):
        case = distill_eval.load_cases()[0]
        e = case["expect"][0]
        good = json.dumps([{"kind": e["kind"], "target": "x", "text": "t", "evidence": e["quote"]}])
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r / f"{case['id']}.0.json").write_text(
                json.dumps({"result": f"```json\n{good}\n```", "total_cost_usd": 0.2})
            )
            (r / f"{case['id']}.1.json").write_text(
                json.dumps({"result": "I could not decide.", "total_cost_usd": 0.1})
            )
            (r / f"{case['id']}.2.json").write_text("")  # claude -p died before printing
            (r / "retired-case.0.json").write_text(json.dumps({"result": "[]"}))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                distill_eval.score_dir(r)
            rows = json.loads((r / "scores.json").read_text())
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(bool(x["error"]) for x in rows), 2)
        self.assertEqual([x["hits"] for x in rows if not x["error"]][0]["corrections"], 1)
        self.assertIn("errors 2", out.getvalue())


if __name__ == "__main__":
    unittest.main()
