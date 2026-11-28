---
name: brain
description: Use when writing to a repo's .brain/ (journaling work, adding a glossary term, backlog item or decision) or when setting up .brain/ in a repo that lacks one
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/brain.py *)
---

# Brain

`.brain/` is the project's durable memory: what a fresh session needs to know and cannot get from the code or git history. Reading is plain search (`rg --hidden <pattern> .brain`). This skill covers writing.

**Set up:** `python3 ${CLAUDE_SKILL_DIR}/scripts/brain.py init` from the repo root. It never overwrites existing files.

## What goes where

| File | Write when | Format |
|------|-----------|--------|
| `glossary.md` | A project term, acronym or overloaded word comes up that a newcomer would misread | `## Term`, then one to three sentences. Alphabetical. |
| `backlog.md` | Work is deferred, a follow-up is spotted, or the user says "later" | `- [ ] item` at the top; tick `- [x]` when done, don't delete |
| `decisions.md` | A choice is made that someone would otherwise relitigate, but it fails the ADR bar | Append `## YYYY-MM-DD: choice`, then why and what lost, one paragraph |
| `adr/` | A decision passes the ADR bar | Use the recording-decisions skill; `.adr-dir` already points here |
| `journal/YYYY-MM-DD.md` | Before ending a session that changed something, found something, or hit a dead end | `# YYYY-MM-DD` once, then `## topic` per entry: what happened, what was learned, what's next |
| `plans/`, `specs/` | superpowers writes plans and specs here instead of `docs/superpowers/` | superpowers' own format |
| `scripts/` | A helper is worth keeping for this repo | Executable, one-line docstring on what it does |

The SessionStart digest shows `## ` headings, open backlog lines and glossary terms. **Write those lines so they make sense on their own**: "## Grep skips .brain unless --hidden", not "## Findings".

## Rules

- Record the conclusion and its reason, not the transcript. If git log or the code already says it, don't repeat it.
- Correct wrong entries in place. A journal entry is history and stays; a glossary entry or open backlog item is current state and gets fixed.
- Personal or cross-project preferences go in Claude's user memory, not `.brain/`. `.brain/` is about this project and is committed with it.
- Dates are absolute (`2026-11-28`), never "yesterday" or "last week".
