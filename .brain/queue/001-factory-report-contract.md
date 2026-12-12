# A test pins the factory's report fields to what the orchestrator reads
kind: feature
done when: `uv run pytest plugins/brain/tests/test_skills.py` passes, and fails when any one listed field or status is deleted from the brief blocks of plugins/brain/skills/factory/SKILL.md
spec: none

The orchestrator decides from fixed report lines, so a field renamed or dropped on one side breaks the loop silently. Pin both sides with a test.
Fields: status, suite, cause, head, worktree, branch, skills, red, mutants, flaky, pushed, failed, findings. Each must appear as `<field>:` in a report format inside the fenced blocks (Builder brief, Reviewer brief, Note procedure), and be named in the orchestrator text, meaning everything in SKILL.md outside those fenced blocks.
Statuses: ready, red-baseline, pass, fail, needs-approval. Each must appear in a brief's `status:` line and in the orchestrator text. `ready` is not named in the orchestrator text today: add one clause to Iteration step 5 saying that on `ready` the orchestrator goes to step 6. That clause is agreed; no other skill wording changes.
Bump the patch version in plugins/brain/.claude-plugin/plugin.json and name it in the capabilities line.
Tests: in plugins/brain/tests/test_skills.py, reading SKILL.md as text, beside the existing frontmatter test. Show red by deleting one field from a scratch copy of the brief, or by running the test before the `ready` clause exists.
Tunable: none
