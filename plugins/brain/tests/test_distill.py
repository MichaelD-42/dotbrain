import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/brain/scripts"
sys.path.insert(0, str(SCRIPTS))
import distill  # noqa: E402


def stub_claude(bin_, body):
    """A fake claude on PATH that runs this Python body: a sh wrapper on POSIX, a .cmd wrapper on Windows."""
    (bin_ / "claude.py").write_text(body + "\n", encoding="utf-8")
    run = f'"{sys.executable}" "{bin_ / "claude.py"}"'
    if os.name == "nt":
        (bin_ / "claude.cmd").write_text(f"@{run} %*\n")
    else:
        (bin_ / "claude").write_text(f'#!/bin/sh\nexec {run} "$@"\n')
        (bin_ / "claude").chmod(0o755)


NOW = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)


def ts(days_ago):
    return (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")


def human(text, cwd, days_ago=0, **kw):
    return {
        "type": "user",
        "origin": {"kind": "human"},
        "isSidechain": False,
        "cwd": cwd,
        "timestamp": ts(days_ago),
        "sessionId": "s1",
        "message": {"role": "user", "content": text},
        **kw,
    }


def reply(text, cwd, days_ago=0):
    return {
        "type": "assistant",
        "isSidechain": False,
        "cwd": cwd,
        "timestamp": ts(days_ago),
        "sessionId": "s1",
        "message": {
            "content": [
                {"type": "thinking", "thinking": ""},
                {"type": "text", "text": text},
            ]
        },
    }


class ExchangesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.repo = self.home / "repo"
        self.repo.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def transcript(self, entries, name="a/s1.jsonl"):
        p = self.home / "projects" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(json.dumps(e) for e in entries) + "\nnot json\n")
        return p

    def exchanges(self, days=7):
        return list(distill.exchanges(self.home / "projects", self.repo, NOW - timedelta(days=days)))

    def test_pairs_human_prompt_with_preceding_reply(self):
        r = str(self.repo)
        self.transcript(
            [
                human("first ask", r),
                reply("Here is X.", r),
                human("no, I meant Y", f"{r}/sub"),
                reply("Doing Y.", r),
            ]
        )
        got = self.exchanges()
        self.assertEqual([e["prompt"] for e in got], ["first ask", "no, I meant Y"])
        self.assertEqual(got[0]["reply"], "")
        self.assertEqual(got[1]["reply"], "Here is X.")

    def test_prompt_from_another_spelling_of_the_repo_path_counts(self):
        # A symlink here; on Windows the same mismatch comes from 8.3 short names, case and "/" against "\\".
        link = self.repo.parent / "link"
        link.symlink_to(self.repo, target_is_directory=True)
        self.transcript([human("via the link", str(link))])
        self.assertEqual([e["prompt"] for e in self.exchanges()], ["via the link"])

    def test_filters_other_repos_automation_sidechains_and_old(self):
        r = str(self.repo)
        self.transcript(
            [
                human("elsewhere", str(self.home / "other")),
                human("repo-sibling", r + "-old"),
                human("notification", r, origin={"kind": "task-notification"}),
                human("subagent", r, isSidechain=True),
                human("ancient", r, days_ago=30),
                {
                    "type": "user",
                    "cwd": r,
                    "timestamp": ts(0),
                    "origin": {"kind": "human"},
                    "message": {"content": [{"type": "tool_result", "content": "x"}]},
                },
                human("kept", r),
            ]
        )
        self.assertEqual([e["prompt"] for e in self.exchanges()], ["kept"])

    def test_forked_session_copies_count_once(self):
        r = str(self.repo)
        entry = human("correction", r, uuid="u1")
        self.transcript([entry], "a/parent.jsonl")
        self.transcript([entry, human("fork only", r, uuid="u2")], "a/fork.jsonl")
        self.assertEqual(sorted(e["prompt"] for e in self.exchanges()), ["correction", "fork only"])

    def test_skips_files_untouched_since_cutoff(self):
        p = self.transcript([human("kept", str(self.repo))])
        old = (NOW - timedelta(days=30)).timestamp()
        os.utime(p, (old, old))
        self.assertEqual(self.exchanges(), [])

    def test_reply_is_tail_truncated(self):
        r = str(self.repo)
        self.transcript([reply("a" * 5000 + "END", r), human("hm", r)])
        got = self.exchanges()[0]["reply"]
        self.assertTrue(got.endswith("END") and len(got) <= distill.REPLY_TAIL)


class ProposalsTest(unittest.TestCase):
    def test_parses_json_array_in_fences_or_prose(self):
        text = (
            'Here you go:\n```json\n[{"kind": "rubric", "target": "rubrics/x.md", "text": "t", "evidence": "e"}]\n```'
        )
        self.assertEqual(distill.parse_proposals(text)[0]["kind"], "rubric")
        self.assertEqual(distill.parse_proposals("[]"), [])
        with self.assertRaises(ValueError):
            distill.parse_proposals("I could not find anything")

    def test_stray_brackets_around_the_array(self):
        arr = '[{"kind": "rubric"}]'
        for text in (arr + "\n\nNote: I skipped [the] approvals.", "Found [two] items:\n" + arr):
            self.assertEqual(distill.parse_proposals(text), [{"kind": "rubric"}], text)

    def test_empty_array_in_prose_does_not_hide_the_real_one(self):
        text = 'An empty result would be [], but I found one:\n[{"kind": "rubric"}]'
        self.assertEqual(distill.parse_proposals(text), [{"kind": "rubric"}])
        self.assertEqual(distill.parse_proposals("Nothing to propose: []"), [])

    def test_render_and_digest_lists_pending_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            env = {**os.environ, "CLAUDE_PROJECT_DIR": d}
            subprocess.run(
                [sys.executable, str(SCRIPTS / "brain.py"), "init"],
                env=env,
                capture_output=True,
            )
            path = distill.write_proposals(
                root,
                [
                    {
                        "kind": "rubric",
                        "target": "rubrics/report.md",
                        "text": "- [ ] Leads with the answer",
                        "evidence": "lead with the answer",
                        "session": "s1",
                        "timestamp": "2026-11-28T10:00Z",
                    },
                ],
                "2026-11-28",
            )
            body = path.read_text()
            for s in (
                "rubrics/report.md",
                "Leads with the answer",
                "> lead with the answer",
                "s1",
            ):
                self.assertIn(s, body)
            out = subprocess.run(
                [sys.executable, str(SCRIPTS / "brain.py"), "context"],
                env={**env, "BRAIN_DISTILL_CHILD": "1"},
                input="",
                capture_output=True,
                text=True,
            ).stdout
            ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("proposals/2026-11-28.md (1 proposal)", ctx)
            # A real distill run here would read the real HOME's transcripts and race the cleanup.
            self.assertFalse((root / ".brain/.distill-stamp").exists(), "context started a distill run")


if __name__ == "__main__":
    unittest.main()


class AutoDistillTest(unittest.TestCase):
    """The SessionStart hook starts distill in the background when the weekly stamp is stale."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.root, home, bin_ = t / "repo", t / "home", t / "bin"
        for d in (self.root, home / ".claude/projects", bin_):
            d.mkdir(parents=True)
        # Stub claude: never reached with no transcripts, but guards against a real call.
        stub_claude(bin_, 'print(\'{"result": "[]"}\')')
        self.env = {
            **os.environ,
            "CLAUDE_PROJECT_DIR": str(self.root),
            "HOME": str(home),
            "USERPROFILE": str(home),  # Path.home() on Windows
            "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}",
        }
        self.env.pop("BRAIN_DISTILL_CHILD", None)
        self.brain("init")
        self.b = self.root / ".brain"

    def tearDown(self):
        # The detached distill run may still hold .distill-log open; Windows refuses to delete an open file.
        end = time.time() + 10
        while True:
            try:
                return self.tmp.cleanup()
            except PermissionError:
                if time.time() > end:
                    raise
                time.sleep(0.2)

    def brain(self, cmd, **env):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "brain.py"), cmd],
            env={**self.env, **env},
            input="",  # context reads the hook input from stdin
            capture_output=True,
            text=True,
        )

    def wait_for_status(self, timeout=10):
        status = self.b / ".distill-status"
        end = time.time() + timeout
        while time.time() < end:
            if status.is_file() and status.read_text().strip():
                return status.read_text()
            time.sleep(0.1)
        return None

    def test_init_ignores_machine_local_files(self):
        self.assertIn(".distill-*", (self.b / ".gitignore").read_text())

    def test_missing_stamp_starts_background_run(self):
        self.brain("context")
        self.assertTrue((self.b / ".distill-stamp").is_file())
        self.assertTrue(self.wait_for_status().startswith("ok"))

    def test_stale_stamp_starts_background_run(self):
        (self.b / ".distill-stamp").write_text("2026-01-01T00:00:00+00:00\n")
        self.brain("context")
        self.assertNotIn("2026-01-01", (self.b / ".distill-stamp").read_text())
        self.assertTrue(self.wait_for_status().startswith("ok"))

    def test_stale_run_resumes_from_the_stamps_second_line(self):
        # After repeated failures the stamp is "<last attempt>\n<resume from>"; the prompt in between must be read.
        (self.root.parent / "home/.claude/projects/x").mkdir(parents=True)
        (self.root.parent / "home/.claude/projects/x/s.jsonl").write_text(
            json.dumps(human("redo it", str(self.root), days_ago=10)) + "\n"
        )
        (self.b / ".distill-stamp").write_text("2026-11-20T00:00:00+00:00\n2026-11-01T00:00:00+00:00\n")
        self.brain("context")
        self.assertIn("1 prompts", self.wait_for_status())

    def test_fresh_stamp_does_nothing(self):
        now = datetime.now(timezone.utc).isoformat()
        (self.b / ".distill-stamp").write_text(now + "\n")
        self.brain("context")
        self.assertIsNone(self.wait_for_status(timeout=1))
        self.assertEqual((self.b / ".distill-stamp").read_text().strip(), now)

    def test_nested_session_does_nothing(self):
        self.brain("context", BRAIN_DISTILL_CHILD="1")
        self.assertFalse((self.b / ".distill-stamp").exists())

    def test_failed_run_shows_in_digest(self):
        (self.b / ".distill-stamp").write_text(datetime.now(timezone.utc).isoformat() + "\n")
        (self.b / ".distill-status").write_text("error 2026-11-28 claude -p failed: boom\n")
        ctx = json.loads(self.brain("context").stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Last distill run failed", ctx)
        self.assertIn("boom", ctx)


class ConsistencyTest(unittest.TestCase):
    """distill also asks the model for contradictions inside the brain, so it needs entry bodies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        b = self.root / ".brain"
        (b / "journal").mkdir(parents=True)
        (b / "decisions.md").write_text("# Decisions\n## 2026-11-01: Use X\nBecause X is small.\n")
        (b / "glossary.md").write_text("# Glossary\n## Digest\nThe injected summary.\n")
        (b / "backlog.md").write_text("# Backlog\n- [ ] open item\n- [x] done item\n")
        for day in ("2026-11-01", "2026-11-27", "2026-11-28"):
            (b / "journal" / f"{day}.md").write_text(f"# {day}\n## entry {day}\n")
        (b / "capabilities.md").write_text("# Capabilities\n- 2026-11-02: Ships X\n")
        (b / "principles.md").write_text("# Principles\n## Mutator: kill the survivors\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_existing_carries_bodies_backlog_and_recent_journal(self):
        ctx = distill.existing(self.root / ".brain")
        for s in (
            "Because X is small.",
            "The injected summary.",
            "- [x] done item",
            "- [ ] open item",
            "entry 2026-11-28",
            "entry 2026-11-27",
            "2026-11-02: Ships X",  # shows which backlog items shipped long ago
            "Mutator: kill the survivors",
        ):
            self.assertIn(s, ctx)
        self.assertNotIn("entry 2026-11-01", ctx)

    def test_prompt_asks_for_conflicts(self):
        self.assertIn('"conflict"', distill.PROMPT)
        self.assertIn("a principle that contradicts a decision", distill.PROMPT)

    def test_runs_without_new_prompts(self):
        home = self.root / "home"
        (home / ".claude/projects").mkdir(parents=True)
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "distill.py"), "--dry-run"],
            capture_output=True,
            text=True,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "HOME": str(home), "USERPROFILE": str(home)},
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(no new prompts", r.stdout)
        self.assertIn("Because X is small.", r.stdout)


class CliTest(unittest.TestCase):
    """distill.py as the hook runs it: status, stamp and --since handling."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.b = self.root / ".brain"
        self.b.mkdir()
        (self.b / "decisions.md").write_text("# Decisions\n")
        self.home = self.root / "home"
        (self.home / ".claude/projects").mkdir(parents=True)
        self.nobin = self.root / "nobin"  # a PATH with no claude on it
        self.nobin.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_distill(self, *args, path=None):
        env = {
            **os.environ,
            "CLAUDE_PROJECT_DIR": str(self.root),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
        }
        env.pop("BRAIN_DISTILL_CHILD", None)  # as when run by hand
        if path:
            env["PATH"] = path
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "distill.py"), *args],
            capture_output=True,
            text=True,
            env=env,
        )

    def test_failed_run_puts_the_stamp_back_to_since(self):
        since = "2026-11-01T00:00:00+00:00"
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n")  # what the hook just wrote
        r = self.run_distill("--since", since, path=str(self.nobin))
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[0], since)
        self.assertTrue((self.b / ".distill-status").read_text().startswith("error"))

    def test_second_failure_in_a_row_keeps_the_stamp(self):
        # A failure that repeats must not rerun at every session start: retry once, then wait a week.
        (self.b / ".distill-status").write_text("error 2026-11-27 09:00 claude -p failed\n")
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n")
        self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=str(self.nobin))
        # ...but the stamp still says where the next run resumes, so the failed weeks' prompts aren't skipped.
        self.assertEqual(
            (self.b / ".distill-stamp").read_text().splitlines(),
            ["2026-11-28T09:00:00+00:00", "2026-11-01T00:00:00+00:00"],
        )

    def test_nested_claude_silences_the_plugin_hooks(self):
        # Run by hand, the nested claude -p would otherwise fire the Stop nudge and start another distill.
        bin_ = self.root / "bin"
        bin_.mkdir()
        child = str(self.root / "child")
        stub_claude(
            bin_,
            f"import os, pathlib\npathlib.Path({child!r}).write_text(os.environ.get('BRAIN_DISTILL_CHILD', ''))\nprint('{{\"result\": \"[]\"}}')",
        )
        r = self.run_distill(path=f"{bin_}{os.pathsep}{os.environ['PATH']}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.root / "child").read_text().strip(), "1")

    def test_date_only_since_is_read_as_utc(self):
        (self.home / ".claude/projects/x").mkdir()
        (self.home / ".claude/projects/x/s.jsonl").write_text(json.dumps(human("hi", str(self.root))) + "\n")
        r = self.run_distill("--since", "2026-11-01", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_dry_run_leaves_the_status_alone(self):
        (self.b / ".distill-status").write_text("error 2026-11-27 09:00 claude -p failed\n")
        self.assertEqual(self.run_distill("--dry-run").returncode, 0)
        self.assertTrue((self.b / ".distill-status").read_text().startswith("error"))

    def test_utf8_under_ascii_locale(self):
        ascii_locale = {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
        (self.b / "decisions.md").write_text("# Decisions\n## 2026-12-05: Łódź\n", encoding="utf-8")
        t = self.home / ".claude/projects/a/s1.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(json.dumps(human("naïve → fix", str(self.root))) + "\n", encoding="utf-8")
        env = {
            **os.environ,
            "CLAUDE_PROJECT_DIR": str(self.root),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            **ascii_locale,
        }
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "distill.py"), "--dry-run", "--days", "36500"],
            capture_output=True,
            env={**env, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("Łódź", r.stdout.decode())
        self.assertIn("naïve → fix", r.stdout.decode())
        # Every proposals heading holds "→", so writing must not depend on the locale either.
        code = (
            f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import distill, pathlib; "
            f"distill.write_proposals(pathlib.Path({str(self.root)!r}), [{{'kind': 'rubric'}}], '2026-12-05')"
        )
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_write_proposals_never_overwrites_a_file_created_meanwhile(self):
        first = self.b / "proposals/2026-11-28.md"
        first.parent.mkdir()
        first.write_text("mid-review\n")
        real = Path.exists
        # Another run creates the file after this run's check: the check sees nothing.
        Path.exists = lambda p: False if p.parent.name == "proposals" else real(p)
        try:
            path = distill.write_proposals(self.root, [{"kind": "rubric"}], "2026-11-28")
        finally:
            Path.exists = real
        self.assertEqual(first.read_text(), "mid-review\n")
        self.assertEqual(path.name, "2026-11-28-2.md")

    def test_write_proposals_tolerates_missing_fields(self):
        path = distill.write_proposals(self.root, [{"kind": "conflict", "target": "backlog.md"}], "2026-11-28")
        self.assertIn("conflict → backlog.md", path.read_text(encoding="utf-8"))


class RenderTest(unittest.TestCase):
    def test_conflict_without_session_has_no_source_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = distill.write_proposals(
                Path(d),
                [
                    {
                        "kind": "conflict",
                        "target": "decisions.md",
                        "text": "Superseded by x",
                        "evidence": "a vs b",
                        "session": "",
                        "timestamp": "",
                    }
                ],
                "2026-11-28",
            )
            body = path.read_text()
            self.assertIn("> a vs b", body)
            self.assertNotIn("— session", body)
