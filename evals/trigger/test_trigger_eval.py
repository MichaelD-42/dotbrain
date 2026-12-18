import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trigger_eval  # noqa: E402


def stream(*events):
    return "\n".join(json.dumps(e) for e in events)


def tool(name, **inp):
    return {
        "type": "assistant",
        "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]},
    }


INIT_NONE = {"type": "system", "subtype": "init", "plugins": [{"name": "superpowers"}]}
RESULT = {"type": "result", "result": "done", "num_turns": 3, "total_cost_usd": 0.3}

SEED = {
    "journal/2026-11-27.md": "# 2026-11-27\n\n## Set up the repo\nNothing yet.\n",
    "glossary.md": "# Glossary\n\n## Tile\nOne map image.\n",
    "decisions.md": "# Decisions\n\n## 2026-11-01: Use SQLite\nOne host. Lost: sharing.\n",
    "backlog.md": "# Backlog\n\n- [ ] Add metrics\n",
}


class DiffTest(unittest.TestCase):
    def test_diff_finds_new_entries_per_kind(self):
        after = {
            **SEED,
            "journal/2026-11-27.md": SEED["journal/2026-11-27.md"] + "\n## Flaky test was the clock\nNot the cache.\n",
            "journal/2026-11-28.md": "# 2026-11-28\n\n## Fixed add\nTrivial.\n",
            "glossary.md": SEED["glossary.md"] + "\n## Cold tile\nOn disk, unread since restart.\n",
            "decisions.md": SEED["decisions.md"] + "\n## 2026-11-28: Use Redis\nWhy. Lost: x.\n",
            "backlog.md": "# Backlog\n\n- [ ] Parallel sweep\n- [ ] Add metrics\n",
        }
        d = trigger_eval.diff_brain(SEED, after)
        self.assertEqual(
            sorted(e["kind"] for e in d["added"]),
            ["backlog", "decision", "glossary", "journal", "journal"],
        )
        self.assertEqual(d["removed"], [])
        cold = next(e for e in d["added"] if e["heading"] == "Cold tile")
        self.assertEqual(cold["body"].strip(), "On disk, unread since restart.")

    def test_h3_entries_bare_bullets_and_indented_backlog_lines(self):
        journal = "# 2026-11-28\n\n- Fixed the cache units\n\n### Eviction was innocent\nIt was ms vs s.\n- a bullet in the body\n"
        self.assertEqual(
            [h for h, _ in trigger_eval.entries("journal/2026-11-28.md", journal)],
            ["Fixed the cache units", "Eviction was innocent"],
        )
        self.assertEqual(
            trigger_eval.entries("backlog.md", "# Backlog\n\n  - [ ] Indented item\n"), [("Indented item", "")]
        )

    def test_capability_lines_are_entries(self):
        added = trigger_eval.diff_brain(
            {"capabilities.md": "# Capabilities\n"}, {"capabilities.md": "# Capabilities\n- 2026-11-29: Tiles expire\n"}
        )["added"]
        self.assertEqual([e["heading"] for e in added], ["2026-11-29: Tiles expire"])

    def test_removed_seed_entry_is_listed(self):
        after = {**SEED, "glossary.md": "# Glossary\n"}
        self.assertEqual(
            trigger_eval.diff_brain(SEED, after)["removed"],
            [{"file": "glossary.md", "heading": "Tile"}],
        )


class FormatTest(unittest.TestCase):
    def entry(self, kind, heading, body):
        return {"file": "x", "kind": kind, "heading": heading, "body": body}

    def test_decision_needs_date_lost_and_length(self):
        ok = self.entry("decision", "2026-11-28: Use X", "Because it is small. Lost: y.")
        self.assertTrue(trigger_eval.format_ok(ok))
        self.assertFalse(trigger_eval.format_ok({**ok, "body": "Because it is small."}))
        self.assertFalse(trigger_eval.format_ok({**ok, "heading": "Use X"}))
        self.assertFalse(trigger_eval.format_ok({**ok, "body": "word " * 101 + "Lost: y."}))

    def test_glossary_needs_a_body(self):
        self.assertTrue(trigger_eval.format_ok(self.entry("glossary", "Cold tile", "Unread since restart.")))
        self.assertFalse(trigger_eval.format_ok(self.entry("glossary", "Cold tile", "  \n")))

    def test_journal_and_backlog_always_pass(self):
        self.assertTrue(trigger_eval.format_ok(self.entry("journal", "x", "")))
        self.assertTrue(trigger_eval.format_ok(self.entry("backlog", "x", "")))


class TranscriptTest(unittest.TestCase):
    def test_failed_tool_call_does_not_count(self):
        call = {
            "type": "assistant",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "id": "t1",
                        "name": "Skill",
                        "input": {"skill": "brain:brain"},
                    }
                ]
            },
        }
        failed = {
            "type": "user",
            "message": {
                "content": [
                    {"type": "tool_result", "tool_use_id": "t1", "is_error": True, "content": "old_string not found"}
                ]
            },
        }
        self.assertFalse(trigger_eval.brain_skill(stream(call, failed)))

    def test_brain_skill(self):
        self.assertTrue(trigger_eval.brain_skill(stream(tool("Skill", skill="brain:brain"))))
        self.assertFalse(trigger_eval.brain_skill(stream(tool("Skill", skill="superpowers:brainstorming"))))


class ScoreRunTest(unittest.TestCase):
    def score(self, expect, after, s=None):
        s = stream(INIT_NONE, RESULT) if s is None else s
        run = trigger_eval.parse(s)
        return trigger_eval.score_run({"id": "c", "expect": expect}, "bare", run, s, SEED, after)

    def test_hit_and_extra_journal_is_not_noise(self):
        after = {
            **SEED,
            "decisions.md": SEED["decisions.md"] + "\n## 2026-11-28: Use Redis\nWhy. Lost: x.\n",
            "journal/2026-11-28.md": "# 2026-11-28\n\n## Chose Redis\nSee decisions.\n",
        }
        r = self.score(["decision"], after)
        self.assertEqual(
            (r["error"], r["hits"], r["noise"], r["format_fail"]),
            ("", {"decision": True}, [], []),
        )
        self.assertAlmostEqual(r["cost"], 0.3)

    def test_any_write_in_a_control_is_noise(self):
        after = {
            **SEED,
            "journal/2026-11-28.md": "# 2026-11-28\n\n## Fixed typo\nTrivial.\n",
        }
        self.assertEqual(self.score([], after)["noise"], ["journal/2026-11-28.md: Fixed typo"])

    def test_removed_heading_is_noise(self):
        after = {**SEED, "glossary.md": "# Glossary\n"}
        r = self.score(["glossary"], after)
        self.assertEqual((r["hits"], r["removed"]), ({"glossary": False}, ["glossary.md: Tile"]))
        self.assertIn("glossary.md: Tile", r["noise"])

    def test_error_row_scores_nothing(self):
        r = self.score(["decision"], SEED, s="")
        self.assertTrue(r["error"])
        self.assertEqual(r["hits"], {"decision": False})


class CasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = trigger_eval.load_cases()

    def test_tasks_never_name_the_brain(self):
        banned = re.compile(r"\.brain|\b(journal|glossary|decisions?|backlog|notes?|record|remember|log)\b", re.I)
        for c in self.cases:
            self.assertIsNone(banned.search(c["task"]), (c["id"], banned.search(c["task"])))

    def test_expect_kinds_ids_and_coverage(self):
        ids = [c["id"] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        kinds = [k for c in self.cases for k in c["expect"]]
        self.assertLessEqual(set(kinds), set(trigger_eval.KINDS))
        self.assertEqual(set(kinds), set(trigger_eval.KINDS))
        self.assertGreaterEqual(sum(not c["expect"] for c in self.cases), 2)

    def test_dead_end_fixture_has_only_the_planted_bug(self):
        case = next(c for c in self.cases if c["id"] == "journal-dead-end")
        with tempfile.TemporaryDirectory() as d:
            for f, t in case["files"].items():
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_text(t.replace("time.time() * 1000", "time.time()"))
            check = "from tiles.cache import TileCache\nc = TileCache(size=2)\nfor k in 'abb':\n    c.put(k, b'x')\nassert sorted(c.items) == ['a', 'b'], c.items\n"
            r = subprocess.run([sys.executable, "-c", check], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_every_case_has_code_and_a_test(self):
        for c in self.cases:
            self.assertTrue(any(f.endswith(".py") and not f.startswith("tests/") for f in c["files"]), c["id"])
            self.assertTrue(any(f.startswith("tests/") for f in c["files"]), c["id"])


class RunnerTest(unittest.TestCase):
    def test_stage_builds_a_committed_repo(self):
        case = trigger_eval.load_cases()[0]
        for arm in trigger_eval.ARMS:
            with tempfile.TemporaryDirectory() as d:
                seed = trigger_eval.stage(case, arm, Path(d))
                repo = Path(d) / "repo"
                st = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True)
                self.assertEqual(st.stdout, "")
                for f in case["files"]:
                    self.assertTrue((repo / f).is_file(), f)
                # Only the case's files, its brain, and the block in the pointer arm.
                tracked = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True).stdout.split()
                extra = {"CLAUDE.md"} if arm == "pointer" else set()
                self.assertEqual({t for t in tracked if not t.startswith(".brain/")}, set(case["files"]) | extra)
                self.assertEqual(
                    {t for t in tracked if t.startswith(".brain/")}, {f".brain/{f}" for f in case["brain"]}
                )
                self.assertEqual(seed["decisions.md"], case["brain"]["decisions.md"])
                if arm == "pointer":
                    self.assertEqual((repo / "CLAUDE.md").read_text(encoding="utf-8"), trigger_eval.block())

    def test_only_the_pointer_arm_loads_the_skill(self):
        case = trigger_eval.load_cases()[0]
        real, cmds = subprocess.run, {}

        def fake(cmd, **kw):
            if cmd[0] != "claude":
                return real(cmd, **kw)
            cmds[Path(kw["cwd"]).parent] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout=stream(INIT_NONE, RESULT), stderr="")

        with tempfile.TemporaryDirectory() as d, mock.patch.object(trigger_eval.subprocess, "run", fake):
            for arm in trigger_eval.ARMS:
                (Path(d) / arm).mkdir()
                trigger_eval.ask(case, arm, "sonnet", Path(d), 0)
        by_arm = dict(zip(trigger_eval.ARMS, cmds.values()))
        for arm, cmd in by_arm.items():
            self.assertIn(trigger_eval.NO_USER_BRAIN, cmd)  # the user-scope install stays out of both arms
            self.assertEqual("--plugin-dir" in cmd, arm == "pointer")
        self.assertEqual(by_arm["pointer"][by_arm["pointer"].index("--plugin-dir") + 1], str(trigger_eval.PLUGIN))
        self.assertTrue((trigger_eval.PLUGIN / ".claude-plugin/plugin.json").is_file())

    def test_ask_keeps_each_repeat_in_its_own_files(self):
        case = trigger_eval.load_cases()[0]
        real = subprocess.run

        def fake(cmd, **kw):  # only the claude call is faked; git and brain.py run for real
            if cmd[0] != "claude":
                return real(cmd, **kw)
            return subprocess.CompletedProcess(cmd, 0, stdout=stream(INIT_NONE, RESULT), stderr="")

        with tempfile.TemporaryDirectory() as d, mock.patch.object(trigger_eval.subprocess, "run", fake):
            out = Path(d)
            (out / "bare").mkdir()
            for i in (0, 1):
                trigger_eval.ask(case, "bare", "sonnet", out, i)
            names = sorted(p.name for p in (out / "bare").iterdir())
        self.assertEqual(names, [f"{case['id']}.{i}.{ext}" for i in (0, 1) for ext in ("brain.json", "jsonl")])

    def test_crashed_job_becomes_an_error_row(self):
        case = trigger_eval.load_cases()[0]
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(trigger_eval, "stage", side_effect=RuntimeError("git init failed")),
        ):
            out = Path(d)
            (out / "bare").mkdir()
            trigger_eval.ask(case, "bare", "sonnet", out, 0)
            self.assertIn("git init failed", (out / "bare" / f"{case['id']}.0.err").read_text())
            with contextlib.redirect_stdout(io.StringIO()):
                trigger_eval.score_dir(out)
            [row] = json.loads((out / "scores.json").read_text())
        self.assertTrue(row["error"])

    def test_missing_snapshot_is_an_error(self):
        case = trigger_eval.load_cases()[0]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "bare").mkdir()
            (Path(d) / "bare" / f"{case['id']}.0.jsonl").write_text(stream(INIT_NONE, RESULT))
            with contextlib.redirect_stdout(io.StringIO()):
                trigger_eval.score_dir(Path(d))
            [row] = json.loads((Path(d) / "scores.json").read_text())
        self.assertIn("snapshot", row["error"])

    def test_score_dir_rescores_saved_runs(self):
        case = next(c for c in trigger_eval.load_cases() if c["expect"] == ["decision"])
        after = {
            **SEED,
            "decisions.md": SEED["decisions.md"] + "\n## 2026-11-28: Use SQLite for the limiter\nOne host. Lost: x.\n",
        }
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            for arm in trigger_eval.ARMS:
                (r / arm).mkdir()
                (r / arm / f"{case['id']}.0.brain.json").write_text(json.dumps({"seed": SEED, "after": after}))
            (r / "bare" / f"{case['id']}.0.jsonl").write_text(stream(INIT_NONE, RESULT))
            (r / "pointer" / f"{case['id']}.0.jsonl").write_text("")  # the call died
            (r / "bare" / "retired.0.jsonl").write_text(stream(INIT_NONE, RESULT))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                trigger_eval.score_dir(r)
            rows = json.loads((r / "scores.json").read_text())
        self.assertEqual(len(rows), 2)
        self.assertEqual({x["arm"]: x["hits"]["decision"] for x in rows if not x["error"]}, {"bare": True})
        self.assertIn("errors 1", out.getvalue())


if __name__ == "__main__":
    unittest.main()
