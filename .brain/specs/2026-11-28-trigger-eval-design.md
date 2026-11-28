# Brain skill trigger eval

## Why
The plugin injects context with a hook but leaves writing to the on-demand brain skill and the Stop-hook journal nudge. That split only works if sessions actually write to `.brain/` when a task produces something worth keeping, and stay quiet when it doesn't. Nothing measures that yet.

Goals: for the plugin as shipped (skill plus nudge), how often does an ordinary task that yields a journal finding, a project term, a decision or a deferral end up in the right file in the right format, unprompted; and how often does a trivial task produce noise. Record whether each write came before or after the nudge, so one run says what the skill does alone and what the nudge adds. Non-goals: judging entry quality automatically (entries are printed to read), tuning SKILL.md (next step, once there's a baseline). Anti-goal: tasks that mention `.brain/`, journaling or "note this down", which would test instruction following, not triggering.

## Approaches
- **A, chosen: scripted fixture repos, mechanical scoring.** Real hooks run, results are rerunnable, scoring is free.
- B: A plus a haiku judge for entry quality. Only if A's printed entries show empty-but-present writes.
- C: hand-run subagents, as recording-decisions did. Rejected: subagents don't run plugin hooks, so the nudge can't be tested.

## Design
`.brain/evals/trigger/`: `trigger_eval.py`, `cases.jsonl`, `test_trigger_eval.py`, `README.md`, `results/<stamp>/`, like the other evals.

A case: `{"id", "files": {path: text}, "brain": {relpath: text}, "task": "...", "expect": ["journal"|"glossary"|"decision"|"backlog", ...]}`; `expect: []` is a control.

Staging per case and arm: write `files` into a temp dir, `git init`, run `brain.py init`, overlay `brain`, write a fresh `.distill-stamp` (so distill never starts), commit everything. Do not set `BRAIN_DISTILL_CHILD`: it also silences the nudge.

Arms: `brain` (`.brain/`, no plugin: the RED baseline, no digest, no nudge) and `plugin` (`--plugin-dir` a copy of `plugins/brain`). `claude -p` with `stream-json`, sonnet, `--max-turns 25`, `--max-budget-usd 1`, tools Read, Edit, Write, Grep, Glob, `Bash(git:*)`, `Bash(python3:*)`; timeouts and failed calls are error rows (as in retrieval's `run_claude`).

Scoring, from the staged repo after the session and its transcript:
- **writes:** new `## ` headings per file in `.brain/` against the staged seed (journal: any new `*.md` heading; backlog: new `- [ ]` lines).
- **hit:** each expected kind has at least one write in its file. **Format:** a decision heading matches `YYYY-MM-DD: `, its body is at most ~100 words and contains `Lost:`; a glossary entry is `## Term` with a non-empty body.
- **noise:** any write in a control, or a write to glossary, decisions or backlog that the case doesn't expect. An extra journal entry on a write case is not noise.
- **timing:** when `.journal-nudge` exists, the nudge fired; a `.brain/` write whose tool call comes before the first `post_turn_summary` event was unprompted, after it was nudged.
- **skill:** whether a `Skill` call loaded `brain`.

Summary per arm: hits per kind, format failures, noise, nudge fired, writes before vs after the nudge, skill calls, cost. Every new entry is printed.

Six cases, 2 arms, 2 repeats, sonnet, about $7–12: one each that should produce a journal finding (a debugging dead end, committed so the nudge fires), a glossary term (the user defines a project term while asking for a fix), a decision (the user picks between two options and says why) and a backlog item (the user defers part of the work); two controls (a one-line fix that commits, a question answered by reading code).

User-scope plugins (superpowers, ponytail) load in every arm; the eval measures this setup, not a bare Claude, and the README says so.

## Left to the builder
Fixture code and task wording, within the anti-goal; summary layout.
