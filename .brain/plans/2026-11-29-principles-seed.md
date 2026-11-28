# Seeded Principles Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `brain.py init` seeds `.brain/principles.md` with twelve engineering principles adapted from ub-mode, and the SessionStart digest lists their headings.

**Architecture:** The template is a Markdown file next to `brain.py`, so its sixty lines stay out of the code. `init` copies it when it's missing, as it does the other seed files, and `digest` adds one section built from its `## ` headings.

**Tech Stack:** Python 3.12 stdlib, unittest via pytest.

**Spec:** `.brain/specs/2026-11-29-principles-seed-design.md`

## Global Constraints

- Twelve sections, in this order: Foundational Thinking, Attack the Premise, Make Operations Idempotent, Test Behavior (Not Implementation), Keep Functions Simple, Remove Duplication, Mutator, Guard the Context Window, Boundary Discipline, Build the Lever, Refactoring, Model the Domain.
- Leave out Laziness Protocol, Subtract Before You Add and Fix Root Causes.
- Each section is a `## <Name>: <one-line rule>` heading followed by bullets close to ub-mode's wording.
- Test Behavior also carries "If an honest test is impractical, don't write a bad one."
- Model the Domain absorbs Type System Discipline, minus its parse-at-entry line, which Boundary Discipline already has.
- Keep Functions Simple says CRAP < 10 and links https://github.com/unclebob/crapper; Remove Duplication says similarity ≥ 0.8 and links https://github.com/unclebob/dryer; Mutator links https://github.com/unclebob/mutator. Each says to use the tool where it is installed.
- A comment under `# Principles` credits ub-mode (https://github.com/unclebob/ub-mode) and carries its MIT notice: "Copyright (c) 2026 Robert C. Martin" plus the permission and warranty paragraphs.
- The digest section is titled `Principles (.brain/principles.md)`, uncapped, and goes right after pending proposals.
- brain 0.6.0.

## Review Focus

1. A repo with its own edited `principles.md`: `init` keeps it untouched, and the digest shows that repo's headings, not the template's.
2. A repo whose brain predates 0.6.0 has no `principles.md`: the digest has no Principles section, and nothing errors.
3. The plugin copy used by the trigger eval (`stage` ignores only `tests` and `__pycache__`) still contains the template, so `init` works in the plugin arm.
4. The template's comment contains `## ` text: the digest must not list a heading from inside the comment.
5. A heading longer than one line of rule: the digest stays about 150 tokens.

---

### Task 1: Seed and digest principles

**Files:** Create `plugins/brain/skills/brain/scripts/principles.md`. Modify `plugins/brain/skills/brain/scripts/brain.py` (`init`, `digest`, `GUIDE`), `plugins/brain/tests/test_brain.py`, `plugins/brain/skills/brain/SKILL.md`, `README.md`, `plugins/brain/.claude-plugin/plugin.json`. Then run `init` on this repo, which adds `.brain/principles.md`, and update `.brain/capabilities.md` and `.brain/journal/2026-11-29.md`.

**Interfaces:**
- **Produces:** `TEMPLATE = Path(__file__).with_name("principles.md")`. `init` writes it to `.brain/principles.md` when that file is missing.

- [ ] **Step 1: Write the failing tests** in `test_brain.py`:
  - `InitTest.test_seeds_principles`: after `init`, `.brain/principles.md` has exactly 12 `## ` headings; the first starts `Foundational Thinking:` and the last starts `Model the Domain:`; the text contains `Robert C. Martin`, `CRAP < 10` and `0.8`; and it contains none of `Laziness`, `Subtract Before You Add` or `Fix Root Causes`.
  - `InitTest.test_rerun_keeps_edited_principles`: write `.brain/principles.md` as `# Principles\n## Mine: only this\n`, run `init`, and the text is unchanged.
  - `ContextTest.test_digest_lists_principles`: after `init`, the context contains `Principles (.brain/principles.md)` and `Attack the Premise:`, and the Principles section comes before `Open backlog` when a backlog line exists. With `principles.md` deleted, the context has no `Principles`.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q plugins/brain/tests/test_brain.py`. Expected: the 3 new tests FAIL.
- [ ] **Step 3: Implement.**
  - Write the template per Global Constraints, with the notice inside `<!-- -->`. Avoid lines starting with `## ` inside the comment; `headings` only reads lines that start with `## `.
  - `init`: copy `TEMPLATE` if the target is missing.
  - `digest`: add the section after pending proposals, using `headings(b / "principles.md")`.
  - Add `principles.md` to the `GUIDE` file list.
  - Add a row to the SKILL.md table: "`principles.md` | The repo's engineering standard changes | `## Name: rule` then bullets; edit to fit the repo, keep each heading one line".
  - Add a README table row and a credit line for ub-mode.
  - In `plugin.json`, set version 0.6.0 and add principles to the description.
- [ ] **Step 4: Run** `.venv/bin/python -m pytest -q`. Expected: everything passes (96 plus 3).
- [ ] **Step 5: Run** `python3 plugins/brain/skills/brain/scripts/brain.py init` with `CLAUDE_PROJECT_DIR` set to the repo. Expected: `.brain/principles.md` appears and no other file changes. Then run `brain.py context` and check the digest: 12 Principles lines, about 150 tokens (under 1,000 characters).
- [ ] **Step 6: Record** a capabilities line and a journal entry. Commit `Seed engineering principles from ub-mode into .brain/ (brain 0.6.0)`.
