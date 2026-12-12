import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/brain/scripts"
sys.path.insert(0, str(SCRIPTS))
import brain  # noqa: E402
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


def disk_full():
    """Stamp writes fail as on a full disk: the file they open is left truncated."""
    real = Path.write_text

    def write_text(self, data, *args, **kwargs):
        if self.name.startswith(".distill-stamp"):
            open(self, "w").close()
            raise OSError(28, "No space left on device")
        return real(self, data, *args, **kwargs)

    return mock.patch.object(Path, "write_text", write_text)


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

    def test_first_hook_run_reads_one_week_back(self):
        self.prompt_days_ago(3)
        self.brain("context")
        self.assertIn("1 prompts", self.wait_for_status())

    def test_fresh_stamp_reports_no_run(self):
        (self.b / ".distill-stamp").write_text(datetime.now(timezone.utc).isoformat() + "\n")
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            self.assertFalse(brain.maybe_distill(self.b))
        popen.assert_not_called()

    def test_stamp_exactly_a_week_old_starts_a_run(self):
        # In-process with a stubbed clock: the boundary is unreachable through a subprocess's real clock.
        class Frozen(datetime):
            @classmethod
            def now(cls, tz=None):
                return NOW

        (self.b / ".distill-stamp").write_text((NOW - brain.DISTILL_EVERY).isoformat() + "\n")
        with mock.patch.object(brain, "datetime", Frozen), mock.patch.object(brain.subprocess, "Popen") as popen:
            brain.maybe_distill(self.b)
        popen.assert_called_once()
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[0], NOW.isoformat())

    def test_stale_stamp_starts_background_run(self):
        (self.b / ".distill-stamp").write_text("2026-01-01T00:00:00+00:00\n")
        self.brain("context")
        self.assertNotIn("2026-01-01", (self.b / ".distill-stamp").read_text().splitlines()[0])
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

    def prompt_days_ago(self, days):
        (self.root.parent / "home/.claude/projects/x").mkdir(parents=True)
        when = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat().replace("+00:00", "Z")
        (self.root.parent / "home/.claude/projects/x/s.jsonl").write_text(
            json.dumps(human("redo it", str(self.root), timestamp=when)) + "\n"
        )

    def test_setup_distill_reads_thirty_days_back(self):
        # The hook's first run reads one week; setup's reads 30 days, so an adopting repo's history yields proposals.
        self.prompt_days_ago(20)
        out = self.brain("distill").stdout
        self.assertIn("distill started", out)
        since = datetime.fromisoformat(out.split("reading from ")[1].strip())
        self.assertLess(abs(datetime.now(timezone.utc) - timedelta(days=30) - since), timedelta(minutes=1))
        self.assertTrue((self.b / ".distill-stamp").is_file())
        self.assertIn("1 prompts", self.wait_for_status())

    def test_setup_distill_reads_thirty_days_back_despite_a_fresh_hook_stamp(self):
        # The SessionStart hook stamps a 7-day run in any repo whose .brain/ exists; setup's run must still read days 8 to 30.
        self.prompt_days_ago(20)
        (self.b / ".distill-stamp").write_text(datetime.now(timezone.utc).isoformat() + "\n")
        self.assertIn("distill started", self.brain("distill").stdout)
        self.assertTrue((self.b / ".distill-setup").is_file())
        self.assertIn("1 prompts", self.wait_for_status())

    def test_setup_distill_marker_starts_nothing(self):
        # A rerun of setup finds its marker and leaves the stamp to the hook.
        (self.b / ".distill-setup").write_text("")
        out = self.brain("distill").stdout
        self.assertNotIn("distill started", out)
        self.assertIn(".distill-setup", out)
        self.assertIsNone(self.wait_for_status(timeout=1))
        self.assertFalse((self.b / ".distill-stamp").exists())

    def test_setup_distill_in_a_nested_session_writes_no_marker(self):
        # No run starts inside distill's own nested claude, so the marker must not block setup's real run.
        out = self.brain("distill", BRAIN_DISTILL_CHILD="1").stdout
        self.assertNotIn("distill started", out)
        self.assertFalse((self.b / ".distill-setup").exists())

    def test_setup_distill_that_fails_to_start_writes_no_marker(self):
        with mock.patch.object(brain.subprocess, "Popen", side_effect=OSError("no python")):
            with self.assertRaises(OSError):
                brain.distill(self.root)
        self.assertFalse((self.b / ".distill-setup").exists())

    def test_forced_run_keeps_an_older_resume_line(self):
        # Failed hook runs still owe prompts from 40 days back; setup's 30-day run must not skip them.
        owed = (NOW - timedelta(days=40)).isoformat()
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n{owed}\n")
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            brain.maybe_distill(self.b, NOW - timedelta(days=30))
        self.assertEqual(popen.call_args.args[0][-2:], ["--since", owed])

    def test_setup_distill_reports_and_marks_the_start_it_used(self):
        # An older resume line wins over 30 days back; the report and the marker must say so.
        owed = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat()
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n{owed}\n")
        with mock.patch.object(brain.subprocess, "Popen"), mock.patch("sys.stdout", new=io.StringIO()) as out:
            brain.distill(self.root)
        self.assertEqual(out.getvalue(), f"distill started, reading from {owed}\n")
        self.assertEqual((self.b / ".distill-setup").read_text(), owed + "\n")

    def test_failed_start_keeps_the_resume_line(self):
        stamp = f"{NOW.isoformat()}\n{(NOW - timedelta(days=40)).isoformat()}\n"
        (self.b / ".distill-stamp").write_text(stamp)
        with mock.patch.object(brain.subprocess, "Popen", side_effect=OSError("no python")):
            with self.assertRaises(OSError):
                brain.maybe_distill(self.b, NOW - timedelta(days=30))
        self.assertEqual((self.b / ".distill-stamp").read_text(), stamp)

    def test_failed_start_without_a_stamp_leaves_none(self):
        # A start that never ran must not stamp an attempt, or the hook would skip a week.
        with mock.patch.object(brain.subprocess, "Popen", side_effect=OSError("no python")):
            with self.assertRaises(OSError):
                brain.maybe_distill(self.b)
        self.assertFalse((self.b / ".distill-stamp").exists())

    def test_an_unreadable_resume_line_leaves_the_attempt_line_in_force(self):
        (self.b / ".distill-stamp").write_text(f"{datetime.now(timezone.utc).isoformat()}\nnot a time\n")
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            self.assertIsNone(brain.maybe_distill(self.b))
        popen.assert_not_called()

    def test_stamp_owes_the_start_while_the_run_is_out(self):
        # A child that fails fast rewrites the stamp itself; the parent must not write after it, so the start is on disk first.
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n")
        seen = []
        with mock.patch.object(
            brain.subprocess, "Popen", side_effect=lambda *a, **k: seen.append((self.b / ".distill-stamp").read_text())
        ):
            start = brain.maybe_distill(self.b, NOW - timedelta(days=30))
        self.assertEqual(seen[0].splitlines()[1:], [start.isoformat()])
        self.assertEqual((self.b / ".distill-stamp").read_text(), seen[0])

    def test_run_outlives_the_hook(self):
        # The harness waits on the hook, so the run must leave its process group.
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            brain.maybe_distill(self.b)
        self.assertIs(popen.call_args.kwargs["start_new_session"], True)

    def record(self, since, status, started=NOW, alone=True):
        # alone: no other run wrote the stamp after this one began, so it was last written before `started`.
        stamp = self.b / ".distill-stamp"
        if alone and stamp.exists():
            os.utime(stamp, (started.timestamp() - 1,) * 2)
        a = argparse.Namespace(dry_run=False, since=since)
        with (
            mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.root)}),
            mock.patch.object(distill, "STARTED", started),
        ):
            distill.record(a, status, "")

    def test_success_leaves_a_later_failed_run_owing_from_its_own_start(self):
        # Hook run A and setup's run B share --since; B begins after A and fails again, then A succeeds.
        # A read up to its own start, so B still owes the prompts after it.
        now = datetime.now(timezone.utc)
        (self.b / ".distill-stamp").write_text(
            f"{(now - timedelta(days=8)).isoformat()}\n{(now - timedelta(days=40)).isoformat()}\n"
        )
        with mock.patch.object(brain.subprocess, "Popen"):
            a_since = brain.maybe_distill(self.b)
            a_began = datetime.now(timezone.utc)
            time.sleep(0.01)
            b_since = brain.maybe_distill(self.b, datetime.now(timezone.utc) - timedelta(days=30))
        self.assertEqual(a_since, b_since)
        b_attempt = distill.lines(self.b / ".distill-stamp")[0]
        (self.b / ".distill-status").write_text("error 2026-12-01 09:00 claude -p failed\n")
        self.record(b_since, "error", alone=False)
        self.record(a_since, "ok", a_began, alone=False)
        self.assertEqual(distill.lines(self.b / ".distill-stamp"), [b_attempt, a_began.isoformat()])

    def test_success_after_a_later_runs_first_failure_resumes_from_its_own_start(self):
        # B's first failure puts the attempt line back to the shared --since; A's success must still not
        # leave the next run rereading what A read.
        now = datetime.now(timezone.utc)
        (self.b / ".distill-stamp").write_text(
            f"{(now - timedelta(days=8)).isoformat()}\n{(now - timedelta(days=40)).isoformat()}\n"
        )
        with mock.patch.object(brain.subprocess, "Popen"):
            a_since = brain.maybe_distill(self.b)
            a_began = datetime.now(timezone.utc)
            time.sleep(0.01)
            b_since = brain.maybe_distill(self.b, datetime.now(timezone.utc) - timedelta(days=30))
        self.record(b_since, "error", alone=False)
        self.record(a_since, "ok", a_began, alone=False)
        with mock.patch.object(brain.subprocess, "Popen"):
            self.assertEqual(brain.maybe_distill(self.b), a_began)

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "mode 000 blocks reads only for a POSIX non-root user")
    def test_unreadable_stamp_starts_nothing(self):
        stamp = self.b / ".distill-stamp"
        stamp.write_text(f"{NOW.isoformat()}\n")
        stamp.chmod(0)
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            self.assertIsNone(brain.maybe_distill(self.b))
        popen.assert_not_called()
        # Unreported, distill would stop for good; the digest shows error status lines.
        self.assertRegex((self.b / ".distill-status").read_text(), r"^stamp-error .*\.distill-stamp")

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "mode 000 blocks reads only for a POSIX non-root user")
    def test_setup_distill_says_why_an_unreadable_stamp_started_nothing(self):
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n")
        (self.b / ".distill-stamp").chmod(0)
        out = self.brain("distill").stdout
        self.assertIn("distill not started", out)
        self.assertIn(".distill-stamp", out)
        self.assertNotIn("nested", out)

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "mode 000 blocks reads only for a POSIX non-root user")
    def test_unreadable_stamp_after_a_run_is_reported(self):
        stamp = self.b / ".distill-stamp"
        stamp.write_text(f"{NOW.isoformat()}\n")
        stamp.chmod(0)
        self.record(NOW - timedelta(days=30), "ok", alone=False)
        self.assertRegex((self.b / ".distill-status").read_text(), r"^stamp-error .*\.distill-stamp")

    def test_status_line_is_capped(self):
        # The digest shows this line; a long error message must not flood it.
        a = argparse.Namespace(dry_run=False, since=None)
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.root)}):
            distill.record(a, "error", "boom " * 100)
        self.assertEqual(len((self.b / ".distill-status").read_text().rstrip("\n")), 300)

    def test_failed_stamp_write_keeps_the_old_stamp(self):
        old = f"{(NOW - timedelta(days=8)).isoformat()}\n{(NOW - timedelta(days=40)).isoformat()}\n"
        (self.b / ".distill-stamp").write_text(old)
        with disk_full(), mock.patch.object(brain.subprocess, "Popen") as popen:
            self.assertIsNone(brain.maybe_distill(self.b))
        popen.assert_not_called()
        self.assertEqual((self.b / ".distill-stamp").read_text(), old)
        self.assertRegex((self.b / ".distill-status").read_text(), r"^stamp-error .*\.distill-stamp")
        self.assertEqual(sorted(p.name for p in self.b.glob(".distill-stamp*")), [".distill-stamp"])

    def test_stamp_write_leaves_another_writers_temp_file_alone(self):
        # record() and the hook can write the stamp at once; each must install only its own text.
        other = self.b / ".distill-stamp.tmp"
        other.write_text("another writer's half-written stamp")
        with mock.patch.object(brain.subprocess, "Popen"):
            start = brain.maybe_distill(self.b)
        self.assertEqual(other.read_text(), "another writer's half-written stamp")
        self.assertEqual(distill.lines(self.b / ".distill-stamp")[1], start.isoformat())

    @unittest.skipIf(
        os.name == "nt" or os.geteuid() == 0, "a read-only directory blocks writes only for POSIX non-root"
    )
    def test_hook_never_raises_when_brain_dir_is_read_only(self):
        stamp = self.b / ".distill-stamp"
        stamp.write_text(f"{(NOW - timedelta(days=8)).isoformat()}\n")
        self.b.chmod(0o500)
        try:
            with mock.patch.object(brain.subprocess, "Popen") as popen:
                self.assertIsNone(brain.maybe_distill(self.b))  # stamp write fails, then its status write
                stamp.chmod(0)
                self.assertIsNone(brain.maybe_distill(self.b))  # stamp read fails, then its status write
        finally:
            self.b.chmod(0o700)
        popen.assert_not_called()

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "mode 000 blocks reads only for a POSIX non-root user")
    def test_a_stamp_error_is_not_a_failed_run(self):
        # A run's first real failure after a stamp error retries at the next session start, not a week later.
        stamp = self.b / ".distill-stamp"
        stamp.write_text(f"{NOW.isoformat()}\n")
        stamp.chmod(0)
        brain.maybe_distill(self.b)
        stamp.chmod(0o600)
        since = NOW - timedelta(days=30)
        self.record(since, "error")
        self.assertEqual(distill.lines(stamp), [since.isoformat(), since.isoformat()])

    def test_hook_survives_any_error_in_the_distill_start(self):
        # A failing distill start must never fail the session; here the run's log cannot be opened.
        (self.b / ".distill-stamp").write_text(f"{(NOW - timedelta(days=8)).isoformat()}\n")
        (self.b / ".distill-log").mkdir()
        r = self.brain("context")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("additionalContext", json.loads(r.stdout)["hookSpecificOutput"])
        # Unreported, distill would never run again and nothing would say why.
        self.assertRegex((self.b / ".distill-status").read_text(), r"^stamp-error .*\.distill-log")

    def test_status_line_keeps_a_path_that_is_not_utf8(self):
        a = argparse.Namespace(dry_run=False, since=None)
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.root)}):
            distill.record(a, "error", "cannot open /repo-\udcff/x")
        self.assertIn("cannot open /repo-\\udcff/x", distill.lines(self.b / ".distill-status")[0])

    @unittest.skipIf(
        sys.platform != "linux" or os.geteuid() == 0, "needs non-UTF-8 file names and mode 000 (POSIX non-root)"
    )
    def test_setup_distill_reports_a_stamp_error_under_a_path_that_is_not_utf8(self):
        root = Path(self.tmp.name) / os.fsdecode(b"repo-\xff")
        shutil.copytree(self.b, root / ".brain")  # init itself cannot print such a path
        env = {"CLAUDE_PROJECT_DIR": str(root)}
        stamp = root / ".brain/.distill-stamp"
        stamp.write_text(f"{NOW.isoformat()}\n")
        stamp.chmod(0)
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "brain.py"), "distill"], env={**self.env, **env}, capture_output=True
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(b"distill not started: stamp-error", r.stdout)
        self.assertIn(b"repo-\\udcff", r.stdout)

    def test_stamp_error_shows_in_digest(self):
        (self.b / ".distill-stamp").write_text(datetime.now(timezone.utc).isoformat() + "\n")
        (self.b / ".distill-status").write_text("stamp-error 2026-11-28 cannot read .brain/.distill-stamp: boom\n")
        ctx = json.loads(self.brain("context").stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("cannot read .brain/.distill-stamp: boom", ctx)

    def test_failed_stamp_write_after_a_run_keeps_the_old_stamp(self):
        old = f"{NOW.isoformat()}\n{(NOW - timedelta(days=40)).isoformat()}\n"
        (self.b / ".distill-stamp").write_text(old)
        with disk_full():
            self.record(NOW - timedelta(days=30), "error", alone=False)
        self.assertEqual((self.b / ".distill-stamp").read_text(), old)
        self.assertRegex((self.b / ".distill-status").read_text(), r"^stamp-error .*\.distill-stamp")

    def test_success_drops_its_owed_start_when_no_run_began_after_it(self):
        # The attempt line at this run's own start means no later run owes anything.
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n{(NOW - timedelta(days=30)).isoformat()}\n")
        self.record(NOW - timedelta(days=30), "ok")
        self.assertEqual(distill.lines(self.b / ".distill-stamp"), [NOW.isoformat()])

    def test_success_counts_a_stamp_written_as_it_began_as_its_own(self):
        stamp = self.b / ".distill-stamp"
        stamp.write_text(f"{NOW.isoformat()}\n{(NOW - timedelta(days=30)).isoformat()}\n")
        os.utime(stamp, (NOW.timestamp(),) * 2)
        self.record(NOW - timedelta(days=30), "ok", alone=False)
        self.assertEqual(distill.lines(stamp), [NOW.isoformat()])

    def test_success_keeps_a_resume_line_after_its_own_start(self):
        (self.b / ".distill-stamp").write_text(f"2026-11-28T09:00:00+00:00\n{(NOW + timedelta(hours=1)).isoformat()}\n")
        self.record(NOW - timedelta(days=30), "ok")
        self.assertEqual(distill.lines(self.b / ".distill-stamp")[1:], [(NOW + timedelta(hours=1)).isoformat()])

    def test_undecodable_stamp_bytes_start_a_run(self):
        (self.b / ".distill-stamp").write_bytes(b"\xff\xfe\n")
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            self.assertIsNotNone(brain.maybe_distill(self.b))
        popen.assert_called_once()

    def test_failed_start_restores_undecodable_stamp_bytes(self):
        (self.b / ".distill-stamp").write_bytes(b"\xff\xfe\n")
        with mock.patch.object(brain.subprocess, "Popen", side_effect=OSError("no python")):
            with self.assertRaises(OSError):
                brain.maybe_distill(self.b)
        self.assertEqual((self.b / ".distill-stamp").read_bytes(), b"\xff\xfe\n")

    def test_failed_start_restores_stamp_bytes_where_text_mode_writes_crlf(self):
        # Windows text mode turns "\n" into "\r\n"; _pyio reads os.linesep, so this runs that translation on any OS.
        import _pyio

        before = f"{NOW.isoformat()}\n{(NOW - timedelta(days=40)).isoformat()}\n".encode()
        (self.b / ".distill-stamp").write_bytes(before)
        with (
            mock.patch.object(os, "linesep", "\r\n"),
            mock.patch.object(io, "open", _pyio.open),
            mock.patch.object(brain.subprocess, "Popen", side_effect=OSError("no python")),
        ):
            with self.assertRaises(OSError):
                brain.maybe_distill(self.b, NOW - timedelta(days=30))
        self.assertEqual((self.b / ".distill-stamp").read_bytes(), before)

    def test_earliest_owed_start_compares_times_not_strings(self):
        # 05:00+09:00 on 1 Nov is 20:00 UTC on 31 Oct: earlier than 21:00 UTC, though it sorts later as a string.
        (self.b / ".distill-stamp").write_text(f"{NOW.isoformat()}\n2026-11-01T05:00:00+09:00\n")
        with mock.patch.object(brain.subprocess, "Popen") as popen:
            brain.maybe_distill(self.b, datetime(2026, 10, 31, 21, tzinfo=timezone.utc))
        self.assertEqual(popen.call_args.args[0][-2:], ["--since", "2026-10-31T20:00:00+00:00"])

    def test_failed_setup_distill_resumes_from_thirty_days_back(self):
        self.prompt_days_ago(20)
        stub_claude(self.root.parent / "bin", "import sys; sys.exit(1)")
        self.brain("distill")
        # record() writes .distill-status before it rewrites the stamp, so wait for the stamp's resume line.
        stamp, end = self.b / ".distill-stamp", time.time() + 10
        while len(stamp.read_text().split()) < 2 and time.time() < end:
            time.sleep(0.1)
        resume = datetime.fromisoformat(stamp.read_text().split()[1])
        self.assertLess(abs(datetime.now(timezone.utc) - timedelta(days=30) - resume), timedelta(minutes=1))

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

    def test_failure_keeps_an_earlier_resume_line(self):
        # Setup's 30-day run failed first; the hook's 7-day run failing after it must not drop days 8 to 30.
        (self.b / ".distill-status").write_text("error 2026-11-28 09:05 claude -p failed\n")
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-10-29T09:00:00+00:00\n")
        self.run_distill("--since", "2026-11-21T09:00:00+00:00", path=str(self.nobin))
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[1], "2026-10-29T09:00:00+00:00")

    def test_failure_keeps_the_earliest_resume_by_time_not_string(self):
        # 05:00+09:00 on 1 Nov is 20:00 UTC on 31 Oct: earlier than --since, though it sorts later as a string.
        (self.b / ".distill-status").write_text("error 2026-11-28 09:05 claude -p failed\n")
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-11-01T05:00:00+09:00\n")
        self.run_distill("--since", "2026-10-31T21:00:00+00:00", path=str(self.nobin))
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[1], "2026-10-31T20:00:00+00:00")

    def test_failure_skips_an_unreadable_stamp_line(self):
        (self.b / ".distill-status").write_text("error 2026-11-28 09:05 claude -p failed\n")
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\nnot a time\n")
        self.run_distill("--since", "2026-11-21T09:00:00+00:00", path=str(self.nobin))
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[1], "2026-11-21T09:00:00+00:00")

    def ok_claude(self):
        bin_ = self.root / "okbin"
        bin_.mkdir()
        stub_claude(bin_, 'print(\'{"result": "[]"}\')')
        return str(bin_)

    def test_success_drops_the_resume_line_it_covered(self):
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-11-01T00:00:00+00:00\n")
        r = self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=self.ok_claude())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n")

    def test_success_keeps_an_earlier_resume_line(self):
        # Another failed run still owes prompts from before this run's --since.
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-10-01T00:00:00+00:00\n")
        self.assertEqual(self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=self.ok_claude()).returncode, 0)
        self.assertEqual(
            (self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n2026-10-01T00:00:00+00:00\n"
        )

    def test_success_drops_a_resume_line_after_its_since(self):
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-11-15T00:00:00+00:00\n")
        self.assertEqual(self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=self.ok_claude()).returncode, 0)
        self.assertEqual((self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n")

    def test_failure_without_a_stamp_writes_one(self):
        self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=str(self.nobin))
        self.assertEqual(distill.lines(self.b / ".distill-stamp"), ["2026-11-01T00:00:00+00:00"] * 2)

    def test_success_without_a_stamp_writes_none(self):
        self.assertEqual(self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=self.ok_claude()).returncode, 0)
        self.assertFalse((self.b / ".distill-stamp").exists())

    def test_run_without_since_leaves_the_stamp(self):
        # Run by hand with --days, it owes nothing the stamp tracks.
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n2026-11-01T00:00:00+00:00\n")
        self.assertEqual(self.run_distill(path=self.ok_claude()).returncode, 0)
        self.assertEqual(
            (self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n2026-11-01T00:00:00+00:00\n"
        )

    def test_bare_since_is_utc(self):
        # As main() reads it: transcripts are in UTC, so a bare date typed by hand is too.
        with mock.patch.dict(os.environ, {"TZ": "Asia/Tokyo"}):
            self.run_distill("--since", "2026-11-01", path=str(self.nobin))
        self.assertEqual(distill.lines(self.b / ".distill-stamp"), ["2026-11-01T00:00:00+00:00"] * 2)

    def test_unreadable_since_is_refused_before_the_run(self):
        (self.b / ".distill-stamp").write_text("2026-11-28T09:00:00+00:00\n")
        r = self.run_distill("--since", "last week", path=str(self.nobin))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual((self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n")

    def test_success_repairs_an_unreadable_attempt_line(self):
        # Left unreadable, the stamp would start a paid run at every session start.
        (self.b / ".distill-stamp").write_text("not a time\n2026-11-01T00:00:00+00:00\n")
        self.assertEqual(self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=self.ok_claude()).returncode, 0)
        attempt, *rest = distill.lines(self.b / ".distill-stamp")
        self.assertNotEqual(attempt, "not a time")
        self.assertLess(abs(datetime.now(timezone.utc) - brain.utc(attempt)), timedelta(minutes=1))
        self.assertEqual(rest, [])

    def test_failure_over_undecodable_stamp_bytes_writes_a_stamp(self):
        (self.b / ".distill-stamp").write_bytes(b"\xff\xfe\n")
        self.run_distill("--since", "2026-11-01T00:00:00+00:00", path=str(self.nobin))
        self.assertEqual(distill.lines(self.b / ".distill-stamp"), ["2026-11-01T00:00:00+00:00"] * 2)

    def test_success_drops_a_resume_line_at_its_own_start(self):
        # In-process with a pinned start: a subprocess's start time is unknowable to the test.
        (self.b / ".distill-stamp").write_text(f"2026-11-28T09:00:00+00:00\n{NOW.isoformat()}\n")
        os.utime(self.b / ".distill-stamp", (NOW.timestamp() - 1,) * 2)  # no run wrote it after this one began
        a = argparse.Namespace(dry_run=False, since=NOW - timedelta(days=30))
        with (
            mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.root)}),
            mock.patch.object(distill, "STARTED", NOW),
        ):
            distill.record(a, "ok", "0 prompts")
        self.assertEqual((self.b / ".distill-stamp").read_text(), "2026-11-28T09:00:00+00:00\n")

    def test_failure_never_resumes_from_the_attempt_line(self):
        # The stamp's first line is when a run was tried, not where one owes prompts from.
        (self.b / ".distill-status").write_text("error 2026-11-28 09:05 claude -p failed\n")
        (self.b / ".distill-stamp").write_text("2026-09-01T00:00:00+00:00\n2026-11-15T00:00:00+00:00\n")
        self.run_distill("--since", "2026-11-21T09:00:00+00:00", path=str(self.nobin))
        self.assertEqual((self.b / ".distill-stamp").read_text().splitlines()[1], "2026-11-15T00:00:00+00:00")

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
