---
name: brain
description: Use when writing to a repo's .brain/ (journaling work, adding a glossary term, backlog item, capability, principle or decision) or when setting up .brain/ in a repo that lacks one
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/brain.py *)
---

# Brain

`.brain/` is the project's durable memory: what a fresh session needs to know and cannot get from the code or git history. Reading is plain search (`rg --hidden <pattern> .brain`). This skill covers writing.

**Set up:** the user runs `/brain:setup`, which prepares the repo in one rerunnable pass. Its scaffold step is `python3 ${CLAUDE_SKILL_DIR}/scripts/brain.py init` from the repo root, which also writes the tracker mapping (`docs/agents/` and the `## Agent skills` block) from `templates/`, refreshes copies it wrote that nobody edited, lists the ones it left, and never overwrites anything else. `brain.py doctor` prints `ok` or `missing` for each prerequisite of the factory.

## What goes where

| File | Write when | Format |
|------|-----------|--------|
| `glossary.md` | A project term, acronym or overloaded word comes up that a newcomer would misread | `## Term`, then one to three sentences. Alphabetical. |
| `backlog.md` | Work is deferred, a follow-up is spotted, or the user says "later" | `- [ ] item` at the top. Delete the line when the work is done or dropped; git history keeps it |
| `capabilities.md` | Work ships that changes what the project can do, typically closing a backlog item | `- YYYY-MM-DD: capability` at the top, stated as what it does now, like a changelog line |
| `principles.md` | The repo's engineering standard changes | `## Name: rule in one line`, then bullets. Seeded from ub-mode; edit it to fit the repo, and keep each heading to one line because the digest lists them |
| `decisions.md` | A choice is made that someone would otherwise relitigate: costly to reverse, or a real choice between alternatives | Append `## YYYY-MM-DD: choice`, the heading stating the choice, then one paragraph of at most ~80 words: why in one or two sentences, then `Lost:` in one. Leave out how it was built; code and git hold that. A decision that needs more is usually two |
| `journal/YYYY-MM-DD.md` | Before ending a session that changed something, found something, or hit a dead end, and whenever the Stop hook says there are commits the journal hasn't seen. Answering it with "nothing to add" is fine | `# YYYY-MM-DD` once, then `## topic` per entry: what happened, what was learned, what's next |
| `queue/<NNN>-<slug>.md` | Only through the refine skill, once the user agrees an item is ready for the factory | `# title`, then `kind: feature \| defect`, `done when: …`, `spec: <path> \| none`, then the goal in a few lines. The factory takes the lowest name first and deletes the file when it ships |
| `plans/`, `specs/` | Writing plans and specs | free-form |
| `scripts/` | A helper is worth keeping for this repo | Executable, one-line docstring on what it does |
| `rubrics/<artifact>.md` | The user corrects the same quality problem twice, or states a quality bar for a kind of output (report, ADR, API, UI copy) | `# <Artifact>: <the bar in one line>`, then `- [ ] criterion` lines, each checkable by reading the output |
| `evals/<name>/` | A check of output quality or agent behaviour is worth rerunning and tests can't express it | `README.md` whose `# ` heading says what it measures, plus a runner and saved results |

## Rubrics and evals

They are the project's quality bar, built up from feedback so it doesn't have to be re-explained. Anything a unit test can check goes in `tests/`, not here.

- A rubric criterion must be checkable by reading the output: "leads with the answer", not "is clear". If you can't say what a failure looks like, it isn't a criterion yet.
- Apply every matching rubric before calling work done and say which criteria failed. Don't quietly score yourself a pass.
- An eval that tests Claude must run on a copy without `.brain/evals/`, because a session that has read the gold answers is no longer being tested. Rubrics are meant to be read; eval answer keys are not.
- Record each eval run's headline result in the journal, so a later session can see the trend without rerunning it.

## Proposals from past sessions

`scripts/distill.py` reads the last week's session transcripts for this repo, finds the user's corrections, preferences and quality bars, and checks the brain for contradictions: decisions that conflict, are over the length limit or no longer apply, backlog items that are done or obsolete, terms defined two ways, rubric criteria or principles that contradict a decision. It drafts both kinds into `.brain/proposals/<date>.md`. It never edits the brain itself. Run it outside the sandbox (the nested `claude` needs credentials); `--dry-run` shows the prompt without calling the model.

When the digest lists a pending proposals file, go through it with the user before other work: apply the accepted ones to their targets, put `user-memory` ones in Claude's user memory, and delete the file. Don't apply proposals unreviewed, because a misread correction becomes a standing rule.

The SessionStart digest shows `## ` headings, open backlog lines and glossary terms. **Write those lines so they make sense on their own**: "## Grep skips .brain unless --hidden", not "## Findings".

## Rules

- Record the conclusion and its reason, not the transcript. If git log or the code already says it, don't repeat it.
- Correct wrong entries in place. A journal entry is history and stays; a glossary entry or backlog item is current state and gets fixed.
- A decision that replaces another deletes the old entry, or the part of it that no longer holds, and says `Replaces: <old heading>`. Git history keeps the old text. Otherwise don't rewrite an old decision's reasoning.
- Personal or cross-project preferences go in Claude's user memory, not `.brain/`. `.brain/` is about this project and is committed with it.
- Dates are absolute (`2026-11-28`), never "yesterday" or "last week".
