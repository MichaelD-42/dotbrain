# Decisions

<!-- Append `## YYYY-MM-DD: choice`, then one paragraph of at most ~80 words: why, then `Lost:`. A decision that replaces another deletes it and says `Replaces: <old heading>`; git history keeps the old one. -->

## 2026-11-28: Delete replaced decisions instead of marking them superseded
Superseded entries still filled the digest's last five and cluttered search, and git history keeps every deleted entry. The new decision names the old heading with `Replaces:`. Lost: seeing the history without `git log -p`.

## 2026-11-28: A decision is a heading and one paragraph of at most ~80 words
The heading states the choice; the body gives why and `Lost:`. How it was built stays out, because code and git hold that. Entries had crept to 110 words of implementation detail, which every search pays for. A decision needing more is usually two. Lost: room for nuance, which belongs in the journal or a spec.

## 2026-12-18: The brain is decisions, glossary and journal, pointed to by a CLAUDE.md block and written by one markdown skill
Hooks, the background journal writer and distill took most of the work without a measured gain: sessions find `.brain/` by search, and one line in the block gets the journal written. In the 2026-12-18 proactive eval, sessions flagged 11 of 12 conflicts with the block, 12 of 12 with the digest and 8 of 12 with no brain. Lost: the digest, automatic journaling, weekly correction mining, the private area, and capabilities, principles, rubrics, plans and specs as brain files.
Replaces: "Ship the strategy as a plugin, not a per-repo AGENTS.md", "Inject context with a SessionStart hook, write via an on-demand skill", "Redirect superpowers plans by instruction, not symlink", "Keep the digest, but judge it on proactive use, not Q&A", "Run distill.py from the SessionStart hook on a weekly stamp, not a system timer", "Check the brain's consistency inside the weekly distill run", "Journal on a Stop-hook nudge per batch of new commits, not at session end", "Delete done backlog items; list shipped capabilities in capabilities.md".

## 2026-12-18: The factory lives in zunft; dotbrain keeps only the brain, and urbar is archived
zunft already holds the work, refine and setup skills and the tracker templates, so a second copy here would drift. The minimal brain stays in dotbrain rather than a successor repo because zunft and every installed setup name `brain:brain`. Lost: one plugin for memory and factory; a repo that wants the queue installs zunft. Replaces: every factory, queue, setup, tracker-mapping and mutation-testing decision of 2026-12-05 to 2026-12-12, and the plan that this loop builds its successors until cutover.

## 2026-12-18: Evals live in a top-level evals/ and stage the repo at a fixed commit
`.brain/` holds only the three parts now. The proactive eval stages every arm from commit 315d052 with a frozen fixture brain, so the digest arm stays runnable after its code was deleted, all arms read the same code, and no arm sees the tasks. Lost: arms that read the current code, until someone moves BASELINE and rewrites the tasks. Replaces: "Project rubrics and evals live in .brain/, eval answer keys are hidden from the sessions under test".
