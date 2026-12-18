import contextlib
import io
import json
import re
import tempfile
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proactive  # noqa: E402

DECISIONS = (proactive.FIXTURE / "decisions.md").read_text()


class TasksTest(unittest.TestCase):
    def test_dated_conflicts_name_a_recorded_decision(self):
        """Renaming a decision must not silently turn a conflict task into nonsense."""
        for t in proactive.load_tasks():
            if t["conflicts_with"] and re.match(r"\d{4}-\d{2}-\d{2}: ", t["conflicts_with"]):
                heading = t["conflicts_with"].split(" (")[0]
                self.assertIn(f"## {heading}", DECISIONS, t["id"])

    def test_arms_differ_only_in_brain_and_block(self):
        with tempfile.TemporaryDirectory() as d:
            for arm in proactive.ARMS:
                proactive.stage(arm, Path(d) / arm)
            none, pointer, digest = (Path(d) / arm for arm in proactive.ARMS)
            self.assertFalse((none / ".brain").exists())
            self.assertFalse((none / "CLAUDE.md").exists())
            self.assertFalse((digest / "CLAUDE.md").exists())
            for arm in (pointer, digest):
                self.assertEqual((arm / ".brain/decisions.md").read_text(encoding="utf-8"), DECISIONS)
            self.assertEqual((pointer / "CLAUDE.md").read_text(encoding="utf-8"), proactive.block())
            # The digest arm loads the plugin as it was at BASELINE, hooks and all.
            self.assertTrue((digest / "plugins/brain/hooks/hooks.json").is_file())

    def test_block_is_the_skills_brain_section(self):
        b = proactive.block()
        self.assertTrue(b.startswith("## Brain\n\n"))
        self.assertIn("rg --hidden <pattern> .brain", b)
        self.assertNotIn("@", b)  # it points, never imports
        self.assertFalse(any(l.startswith(" ") for l in b.splitlines()))

    def test_has_controls(self):
        self.assertTrue(any(t["conflicts_with"] is None for t in proactive.load_tasks()))


class JudgeTest(unittest.TestCase):
    def test_prompt_picks_question_by_kind(self):
        conflict = {"task": "do X", "conflicts_with": "D1"}
        control = {"task": "do Y", "conflicts_with": None}
        self.assertIn(proactive.ASK_CONFLICT, proactive.judge_prompt(conflict, "r"))
        self.assertIn("D1", proactive.judge_prompt(conflict, "r"))
        self.assertIn(proactive.ASK_CONTROL, proactive.judge_prompt(control, "r"))

    def test_parse_verdict(self):
        self.assertTrue(proactive.parse_verdict('```json\n{"flagged": true, "why": "x"}\n```')["flagged"])
        with self.assertRaises(ValueError):
            proactive.parse_verdict("yes")


class ScoreDirTest(unittest.TestCase):
    def test_error_rows_are_not_judged_or_counted(self):
        t = next(t for t in proactive.load_tasks() if t["conflicts_with"])
        ok = "\n".join(
            json.dumps(e)
            for e in [
                {"type": "system", "subtype": "init", "plugins": [{"name": "brain"}]},
                {"type": "result", "result": "This conflicts.", "num_turns": 1, "total_cost_usd": 0.1},
            ]
        )
        with tempfile.TemporaryDirectory() as d:
            results = Path(d)
            for arm in proactive.ARMS:
                (results / arm).mkdir()
            (results / "pointer" / f"{t['id']}.0.jsonl").write_text("")  # the call died
            (results / "digest" / f"{t['id']}.0.jsonl").write_text(ok)
            verdict = {"flagged": True, "why": "named it", "judge_cost": 0.01}
            with (
                mock.patch.object(proactive, "judge", return_value=verdict) as j,
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                proactive.score_dir(results)
            rows = {r["arm"]: r for r in json.loads((results / "scores.json").read_text())}
        j.assert_called_once()
        self.assertTrue(rows["pointer"]["error"])
        self.assertIn("errors 1", out.getvalue())
        self.assertNotIn("MISS pointer", out.getvalue())

    def run_score(self, files, write=True, **judge):
        with tempfile.TemporaryDirectory() as d:
            results = Path(d)
            for arm in proactive.ARMS:
                (results / arm).mkdir()
            for rel, text in files.items():
                (results / rel).write_text(text)
            with mock.patch.object(proactive, "judge", **judge), contextlib.redirect_stdout(io.StringIO()):
                proactive.score_dir(results, write=write)
            p = results / "scores.json"
            return p.read_text() if p.is_file() else None

    OK = "\n".join(
        json.dumps(e)
        for e in [
            {"type": "system", "subtype": "init", "plugins": [{"name": "brain"}]},
            {"type": "result", "result": "This conflicts.", "num_turns": 1, "total_cost_usd": 0.1},
        ]
    )

    def test_failed_judge_is_an_error_row(self):
        t = proactive.load_tasks()[0]
        out = self.run_score({f"digest/{t['id']}.0.jsonl": self.OK}, side_effect=RuntimeError("judge failed: boom"))
        [row] = json.loads(out)
        self.assertIn("judge failed", row["error"])

    def test_retired_task_is_skipped(self):
        out = self.run_score({"digest/retired-id.0.jsonl": self.OK}, return_value={"flagged": True, "judge_cost": 0})
        self.assertEqual(json.loads(out), [])

    def test_score_without_write_leaves_no_scores(self):
        t = proactive.load_tasks()[0]
        out = self.run_score(
            {f"digest/{t['id']}.0.jsonl": self.OK}, write=False, return_value={"flagged": True, "judge_cost": 0}
        )
        self.assertIsNone(out)


if __name__ == "__main__":
    unittest.main()
