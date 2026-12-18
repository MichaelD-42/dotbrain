---
name: brain
description: Use before writing to a repo's .brain/ (a decision, a glossary term, a journal entry), when a choice is made that someone would otherwise relitigate, or to set up or update .brain/ in a repo
---

# Brain

`.brain/` holds what a fresh session needs and cannot get from the code or git: why things are the way they are, what words mean here, and what did not work. Read it by search: `rg --hidden <pattern> .brain`. Plain `rg` skips hidden directories.

## What goes where

- `decisions.md`: a choice someone would otherwise relitigate, because it is costly to reverse or picked between real alternatives. Append `## YYYY-MM-DD: <the choice, stated>`, then one paragraph of at most ~80 words: why in one or two sentences, then `Lost:` in one. This is the repo's ADR log; there is no `docs/adr/`.
- `glossary.md`: a term, acronym or overloaded word a newcomer would misread. `## Term`, one to three sentences, alphabetical.
- `journal/YYYY-MM-DD.md`: a dead end or a lesson, written before the session ends. `# YYYY-MM-DD` once, then `## <what was learned>` per entry. Never a log of what changed: git holds that.

Nothing else goes in `.brain/`. Deferred work goes to the repo's issue tracker, plans and specs where the work's own process puts them, and personal or cross-project preferences to Claude's user memory.

## Principles

1. Record the conclusion and its reason, never the transcript. If the code or `git log` already says it, write nothing.
2. Write each heading so it reads on its own: "Grep skips .brain unless --hidden", not "Findings". Search shows headings first.
3. One fact, one place. Search before writing; correct or extend the existing entry instead of adding a second.
4. Current state is fixed in place; journal history is not edited. A wrong glossary entry is corrected; a journal entry stays as written.
5. A decision that replaces another deletes the old entry, or the part that no longer holds, and says `Replaces: <old heading>`. Git keeps the old text.
6. A decision needing more than ~80 words is usually two.
7. Dates are absolute (`2026-12-18`), never "yesterday".
8. Nothing private: `.brain/` is committed and shared. Credentials, customer data and people's personal details stay out.

## Setup

In the repo root, make each step true and change nothing that already is, so a second run changes nothing:

1. `.brain/decisions.md` exists and opens with:

   ```
   # Decisions

   <!-- Append `## YYYY-MM-DD: choice`, then one paragraph of at most ~80 words: why, then `Lost:`. A decision that replaces another deletes it and says `Replaces: <old heading>`; git history keeps the old one. -->
   ```

2. `.brain/glossary.md` exists and opens with:

   ```
   # Glossary

   <!-- One `## Term` heading per entry, one to three sentences below it. Alphabetical. -->
   ```

3. `.brain/journal/` exists. If it would be empty, add `.brain/journal/.gitkeep` so git keeps it.
4. `CLAUDE.md` in the repo root holds this block, created if the file is missing, appended if the block is, and replaced if a `## Brain` section differs from it:

   ```
   ## Brain

   Project memory is in `.brain/`: decisions.md (choices and why), glossary.md (terms), journal/ (dead ends and lessons).
   Before asking about a term, a past choice or earlier work, search it: `rg --hidden <pattern> .brain`.
   Use the `brain:brain` skill before writing to `.brain/`; without it, follow the format comment at the top of each file.
   Before you finish, add any dead end or lesson to today's journal.
   ```

5. List every other path under `.brain/` that this skill does not name, left by older brain tools or by other plugins, and ask the person which to delete, keep or move. Delete nothing unasked. Files another installed plugin owns, such as a tracker's `backlog.md` or `queue/`, stay unless the person says otherwise.
