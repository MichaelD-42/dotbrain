import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/brain/scripts/brain.py"


def run(root, *args):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(root)}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    )


class BrainCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def context(self):
        out = run(self.root, "context").stdout
        return (
            json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else None
        )


class InitTest(BrainCase):
    def test_creates_layout_and_adr_marker(self):
        self.assertEqual(run(self.root, "init").returncode, 0)
        b = self.root / ".brain"
        for f in ("glossary.md", "backlog.md", "decisions.md"):
            self.assertTrue((b / f).is_file(), f)
        for d in ("journal", "adr", "plans", "specs", "scripts", "rubrics", "evals"):
            self.assertTrue((b / d / ".gitkeep").is_file(), d)
        self.assertEqual((self.root / ".adr-dir").read_text().strip(), ".brain/adr")

    def test_rerun_keeps_existing_content(self):
        self.write(".brain/backlog.md", "- [ ] mine\n")
        self.write(".adr-dir", "docs/adr\n")
        r = run(self.root, "init")
        self.assertEqual(r.returncode, 0)
        self.assertEqual((self.root / ".brain/backlog.md").read_text(), "- [ ] mine\n")
        self.assertEqual((self.root / ".adr-dir").read_text(), "docs/adr\n")
        self.assertIn("docs/adr", r.stdout)


class ContextTest(BrainCase):
    def test_silent_without_brain(self):
        r = run(self.root, "context")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_digest(self):
        run(self.root, "init")
        self.write(".brain/backlog.md", "# Backlog\n- [ ] open one\n- [x] done one\n")
        self.write(".brain/glossary.md", "# Glossary\n## JEV\nx\n## Atlas\ny\n")
        self.write(
            ".brain/decisions.md",
            "# Decisions\n## 2026-11-01: old\n## 2026-11-28: new\n",
        )
        self.write(".brain/journal/2026-11-01.md", "# 2026-11-01\n## ancient\n")
        self.write(".brain/journal/2026-11-27.md", "# 2026-11-27\n## yesterday\n")
        self.write(".brain/journal/2026-11-28.md", "# 2026-11-28\n## today\n")
        self.write(".brain/adr/0001-use-grep.md", "# Use grep over vectors\n")
        self.write(
            ".brain/rubrics/report.md", "# Report: leads with the answer\n- [ ] x\n"
        )
        self.write(
            ".brain/evals/retrieval/README.md", "# Retrieval: run.py run, then score\n"
        )
        ctx = self.context()
        for s in (
            "rg --hidden",
            ".brain/plans/",
            "open one",
            "JEV, Atlas",
            "2026-11-28: new",
            "today",
            "yesterday",
            "0001 Use grep over vectors",
            "rubrics/report.md: Report: leads with the answer",
            "evals/retrieval: Retrieval: run.py run, then score",
            ".brain/rubrics/",
        ):
            self.assertIn(s, ctx)
        for s in ("done one", "ancient"):
            self.assertNotIn(s, ctx)

    def test_backlog_capped(self):
        run(self.root, "init")
        self.write(".brain/backlog.md", "".join(f"- [ ] item {i}\n" for i in range(30)))
        ctx = self.context()
        self.assertIn("item 9\n", ctx)
        self.assertNotIn("item 10\n", ctx)
        self.assertIn("20 more", ctx)


if __name__ == "__main__":
    unittest.main()
