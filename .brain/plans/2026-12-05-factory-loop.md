# Factory Loop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `.brain/queue/`, a `refine` skill that fills it with the user, and a `factory` skill that builds queue items and ships them to trunk under `/loop`.

**Architecture:** Two new skills in the `brain` plugin, written as instructions rather than code. `brain.py init` and the session-start guide learn about `queue/`. One structural test checks that every skill's frontmatter loads. A headless smoke run in a scratch repo checks one factory iteration end to end.

**Tech Stack:** Markdown skills (Claude Code plugin format), Python 3.12 stdlib, unittest.

**Spec:** `.brain/specs/2026-12-05-factory-loop-design.md`

## Global Constraints

- Queue item path: `.brain/queue/<NNN>-<slug>.md`. The factory takes the lowest name first.
- Queue item fields, in this order: `# <title>`, `kind: feature | defect`, `done when: …`, `spec: <path> | none`, then free text.
- Worktree branch name: `factory/<NNN>-<slug>`, local only and never pushed. Ship pushes one squashed commit to `main`.
- Stuck limit: 3 rounds without progress. Stuck backlog line: `- [ ] <title> (stuck: <why>; branch factory/<NNN>-<slug>)`.
- A CI defect item is named `000-…`, with `done when: the CI run on main passes`.
- Empty queue: end the iteration, then wait about 30 minutes.
- The factory runs in auto mode; the plugin grants no permissions. Paid checks (evals) are not part of the suite run.
- Both skills are user-invoked only (`disable-model-invocation: true`).

## Review Focus

- An empty queue must produce a wait, not a spin or an invented item. Covered by the factory skill's Pick step; checked by reading it in Task 3.
- A rejected push, because `main` moved, must lead to rebase, rerun, push, never a force-push. Covered in the factory skill's Ship step; checked by reading it in Task 3.
- A stuck item must leave only its note on trunk, and remove its worktree without `--force`. Covered in the factory skill's Stuck step; checked by reading it in Task 3.
- A suite already red before an item starts must become a front defect item, not 3 stuck rounds. Covered in the factory skill's Loop step; checked by reading it in Task 3.
- An installed skill's own approval step must not stop the loop. Covered by the factory skill's phase rule; checked in Task 4's smoke run, which has superpowers installed.

---

### Task 1: Queue in the brain

**Files:**
- Modify: `plugins/brain/skills/brain/scripts/brain.py` (`DIRS`, `GUIDE`)
- Modify: `plugins/brain/skills/brain/SKILL.md` (table)
- Modify: `README.md` (Usage table)
- Test: `plugins/brain/tests/test_brain.py`

**Interfaces:**
- Produces: `.brain/queue/` created by `init`; the guide names `queue/`. Tasks 2 and 3 rely on both.

- [ ] **Step 1: Write the failing tests.** In `InitTest.test_creates_layout`, add `"queue"` to the directory tuple. In `ContextTest.test_digest`, add the string `"queue/"` to the asserted strings.
- [ ] **Step 2: Run and see them fail.** Run `cd plugins/brain && python3 -m unittest tests.test_brain < /dev/null`. Expected: those two tests fail.
- [ ] **Step 3: Implement.** Add `"queue"` to `DIRS`. In `GUIDE`'s first line, list `queue/` after `journal/YYYY-MM-DD.md`, and add one guide line: `` - `.brain/queue/` holds refined items for the factory; only the refine skill writes them. ``. Add a row to the table in `SKILL.md`: `queue/<NNN>-<slug>.md` | the refine skill accepts an item with the user | the format from Global Constraints. Add the same row to the README's Usage table.
- [ ] **Step 4: Run and see them pass.** Run the same command plus `tests.test_distill`. Expected: OK.
- [ ] **Step 5: Commit.** Run the suite, then `git commit` naming the four paths.

### Task 2: Skill frontmatter test and the `refine` skill

**Files:**
- Create: `plugins/brain/tests/test_skills.py`
- Create: `plugins/brain/skills/refine/SKILL.md`

**Interfaces:**
- Produces: a test that every `skills/*/SKILL.md` loads. Task 3 relies on it for the factory skill.

- [ ] **Step 1: Write the failing test.** Add `test_skills.py` with `SkillsTest.test_frontmatter`. For every `skills/*/SKILL.md`, it parses the block between the first two `---` lines as `key: value` lines (multi-line `>` values joined), and asserts that `name` equals the folder name and `description` is non-empty. It also asserts the set of skill folders equals `{"brain", "refine", "factory"}`, and that `refine` and `factory` set `disable-model-invocation: true`.
- [ ] **Step 2: Run and see it fail.** Run `cd plugins/brain && python3 -m unittest tests.test_skills`. Expected: FAIL, because `refine` and `factory` are missing.
- [ ] **Step 3: Write `refine/SKILL.md`.** Description: "Use when the user wants to turn a backlog idea into a queue item the factory can build without asking." The body follows the spec's Refine section:
  - It starts from a named backlog line, or proposes the top one.
  - It clarifies with the user until `done when` is concrete, using an installed brainstorming or grilling skill if there is one (examples by name: superpowers `brainstorming`, Pocock `grill-me`).
  - It writes a spec in `.brain/specs/` when there is a design choice.
  - It agrees the test boundaries the factory will use.
  - It writes the queue file in the format from Global Constraints, choosing `NNN` for the order the user wants.
  - It deletes the backlog line, then commits and pushes those paths at once.
  - It states that this is the step where the user approves the design.
- [ ] **Step 4: Run.** Same command. Expected: still FAIL, but only on `factory`.
- [ ] **Step 5: Commit** `test_skills.py` and `refine/SKILL.md` by path. Hold the commit until Task 3 makes the test pass, then commit Tasks 2 and 3 together, because the gate must be green.

### Task 3: The `factory` skill

**Files:**
- Create: `plugins/brain/skills/factory/SKILL.md`

**Interfaces:**
- Consumes: `.brain/queue/` (Task 1), the frontmatter test (Task 2).

- [ ] **Step 1: Write `factory/SKILL.md`.** Description: "Use only when started as `/loop /brain:factory`: builds the next `.brain/queue/` item, reviews it and pushes it to main." The body follows the spec's Factory, Worktree per item, Three lines of defence, Shipping rules and Permissions sections, as numbered steps that each end on a condition the agent can check:
  - It opens with the requirement to run in auto mode, and says a permission prompt halts the loop.
  - The CI check uses `gh run list --branch main --limit 1 --json conclusion,databaseId,name`, and is skipped when `gh` is missing or fails.
  - The empty-queue wait is about 1800 seconds via the loop's self-paced wakeup.
  - The local CI run uses the commands from the repo's CI config.
  - It maps phases to skills by intent, with names as examples: Plan (`to-tickets` is user-only, so plan inline or with superpowers `writing-plans`); Build (Pocock `tdd`, superpowers `test-driven-development`); Reproduce (Pocock `diagnosing-bugs`, superpowers `systematic-debugging`); Review is the spec's escalation, each reviewer in a fresh subagent and named with its full plugin prefix: Pocock `code-review` first, ponytail `ponytail-review` always second, then Claude Code's built-in `code-review` only when both had no findings. Uninstalled reviewers are skipped, and all findings go back as one round.
  - The queue item counts as the approved design and approved test boundaries for any skill that asks.
  - It reads `.brain/` (decisions, principles, rubrics, glossary) before Plan, and never writes a second glossary or decision record outside `.brain/`.
- [ ] **Step 2: Run the tests.** Run `cd plugins/brain && python3 -m unittest tests.test_skills tests.test_brain tests.test_distill < /dev/null`. Expected: OK.
- [ ] **Step 3: Check the Review Focus.** Read the factory skill against the first four Review Focus lines and confirm each one is an explicit step. Expected: all four found; fix the text if not.
- [ ] **Step 4: Commit** Tasks 2 and 3: the suite gates, then `git commit` naming `test_skills.py`, `refine/SKILL.md` and `factory/SKILL.md`.

### Task 4: Smoke run, release and docs

**Files:**
- Modify: `plugins/brain/.claude-plugin/plugin.json` (version `0.7.0`)
- Modify: `README.md` (a "Factory" part under How it works)
- Modify: `.brain/capabilities.md`, `.brain/journal/2026-12-05.md`

- [ ] **Step 1: Smoke run.** In `$TMPDIR/factory-smoke/`, create a bare repo `origin.git` and a clone `work`. In `work`: a tiny Python project with `test_add.py`, a `.github/workflows/test.yml` running `python3 -m unittest`, `brain.py init`, and one queue item `010-add-sub.md` (feature: add `sub(a, b)`, `done when: python3 -m unittest passes with a test for sub`). Commit and push to the bare origin. Run `claude -p "/brain:factory" --plugin-dir <repo>/plugins/brain --permission-mode auto --model sonnet` in `work`, outside the sandbox. Expected: `origin.git`'s `main` has one new commit adding `sub` and its test, the queue file is deleted in that commit, and no `factory/*` branch exists in `origin.git`. If `-p` can't run `/loop`-style skills or auto mode is refused headless, record that and leave the smoke run to the user's new-repo trial; do not loosen permissions to force it.
- [ ] **Step 2: Release.** Bump `plugin.json` to `0.7.0`. Add a capabilities line: "2026-12-05: refine and factory skills: a queue of agreed items built, reviewed and pushed to trunk under /loop (brain 0.7.0)". Add a README part describing the three loops in a few sentences, and the start commands: `/brain:refine` in one session, `/loop /brain:factory` in another, in auto mode.
- [ ] **Step 3: Journal** the smoke run's outcome under a heading that stands on its own.
- [ ] **Step 4: Commit and push.** Run the full suite (`.venv/bin/python -m pytest -q`), then `git commit` naming the four paths, then push to `origin main`.
