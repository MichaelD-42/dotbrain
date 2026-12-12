import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def frontmatter(path):
    """The `key: value` lines between the first two `---` lines; a `>` value takes the indented lines after it."""
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", path
    meta, key = {}, None
    for line in lines[1 : lines.index("---", 1)]:
        if line.startswith((" ", "\t")) and key:
            meta[key] = (meta[key] + " " + line.strip()).strip()
        else:
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            meta[key] = "" if value == ">" else value
    return meta


class SkillsTest(unittest.TestCase):
    """Claude Code loads a skill only with a name that matches its folder and a description."""

    def test_frontmatter(self):
        found = {p.parent.name: frontmatter(p) for p in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(set(found), {"brain", "refine", "factory", "setup"})
        for name, meta in found.items():
            self.assertEqual(meta.get("name"), name)
            self.assertTrue(meta.get("description"), name)
        # The user starts refine and setup; the model must not run them on its own.
        for name in ("refine", "setup"):
            self.assertEqual(found[name].get("disable-model-invocation"), "true", name)
        # /loop re-invokes its prompt through the Skill tool, which refuses a skill with this flag.
        self.assertNotIn("disable-model-invocation", found["factory"])

    def test_factory_mutation_testing_runs_once_per_item(self):
        # Mutation testing is slow, so the builder runs it in one round per item and reports the skipped form after.
        text = (SKILLS / "factory" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("run mutation testing once per item", text)
        self.assertIn("mutants: skipped (ran at <sha>)", text)
        self.assertNotIn("the whole suite, and mutation testing on the files you changed", text)


def section(text, start, end):
    """The text from the line holding `start` up to the line holding `end`."""
    return text[text.index(start) : text.index(end, text.index(start))]


class ReviewConvergenceTest(unittest.TestCase):
    """The factory's review converges: scoped findings, a bounded second fix round, resume after stuck."""

    factory = (SKILLS / "factory" / "SKILL.md").read_text(encoding="utf-8")
    refine = (SKILLS / "refine" / "SKILL.md").read_text(encoding="utf-8")

    def reviewer_brief(self):
        return section(self.factory, "## Reviewer brief", "## Stuck")

    def step7(self):
        return section(self.factory, "7. **Review.**", "8. **Ship.**")

    def test_finding_line_carries_scope_tag(self):
        line = next(l for l in self.reviewer_brief().splitlines() if "<Critical|Important|Minor>" in l)
        self.assertIn("fix", line)
        self.assertIn("follow-up", line)

    def test_reviewer_keeps_review_skill_severity(self):
        self.assertIn("at the severity its review skill gave it", self.reviewer_brief())

    def test_step7_second_fix_round_capped_and_repeats_stuck(self):
        step = self.step7()
        self.assertIn("one more fix round", step)
        self.assertIn("At most two fix rounds", step)
        self.assertRegex(step, r"repeated `fix` finding at any severity[^.]*goes to \*\*Stuck\*\*")

    def test_refine_queue_format_has_resume_line(self):
        block = section(self.refine, "```", "Tunable:")
        self.assertIn("resume: <branch head>; <open findings, or none>", block)

    def test_refine_settles_open_behaviour(self):
        steps = [l for l in self.refine.splitlines() if re.match(r"\d+\. \*\*", l)]
        self.assertTrue(any("failure paths" in s and "existing state" in s for s in steps), steps)

    def step6(self):
        return section(self.factory, "6. **Rounds.**", "7. **Review.**")

    def test_repeated_minor_fix_finding_blocks_ship(self):
        step = self.step7()
        self.assertIn("except a repeated `fix` finding", step)
        self.assertIn("lists no Critical or Important `fix` finding and no repeated `fix` finding", step)

    def test_fix_check_keeps_a_repeated_findings_tag(self):
        self.assertIn("with its severity and its tag", self.reviewer_brief())

    def test_reviewer_names_other_grades_without_regrading(self):
        self.assertIn("never raised or lowered", self.reviewer_brief())

    def test_stuck_item_files_no_follow_up(self):
        self.assertIn("An item that goes to **Stuck** files no `follow-up` finding", self.step7())

    def test_resume_fix_round_runs_as_in_step6_and_its_check_on_that_round_only(self):
        step = self.step6()
        self.assertIn("note the `resume:` line's branch head", step)
        self.assertIn("every commit in `<the noted head>..HEAD` counts as that round's lines", step)
        self.assertIn("take the builder's round report and treat it as in step 6", step)
        self.assertIn("on `<the noted head>..HEAD` only", step)

    def test_grade_without_equivalent_is_minor_and_tagged_by_the_rule(self):
        brief = self.reviewer_brief()
        self.assertIn(
            "A grade with no such equivalent, such as pre-existing, is Minor, and its tag follows the same rule as any other finding",
            brief,
        )
        self.assertNotIn("Minor follow-up", brief)

    def test_stuck_why_names_every_blocking_finding_or_reviewer_failure(self):
        stuck = section(self.factory, "## Stuck", "## Note procedure")
        self.assertIn(
            "the why names every finding that sent the item here, at any severity, or the failing reviewer's reason",
            stuck,
        )

    def test_builder_fix_message_carries_the_ruling(self):
        brief = section(self.factory, "## Builder brief", "## Reviewer brief")
        self.assertIn('"fix: <finding lines>; ruling: <the ruling>"', brief)

    def test_refine_resume_keeps_the_name_and_finds_open_findings(self):
        self.assertIn("keep the stuck item's `<name>`", self.refine)
        self.assertIn("from the stuck backlog line's why", self.refine)


if __name__ == "__main__":
    unittest.main()
