# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->
- [ ] Factory builders commit at the end of every round, so a crashed builder's work survives on `factory/<name>` (night 2's crashed run left it uncommitted in a worktree, and its scratchpad backups were cleared overnight)
- [ ] Factory journals rounds, fix checks and outcome per item, and `.brain/scripts/factory-runs.py` summarises a loop's transcripts (skills per agent, edit order, findings per reviewer, tokens per role), so each factory version is measured against the last; drafts of 2026-12-11 were scratch scripts, not kept
- [ ] Refine writes agreed ranges for tunable numbers into a queue item (a `Tunable:` line), so balance tuning inside them is not a `needs-approval` stop
- [ ] Factory builders rerun a red test alone before counting it, and file a flake as a backlog defect instead of a failed round (night 4 met a night 1 test that failed 1 of 3 full runs and passed 5 of 5 alone)
- [ ] Factory orchestrator clears leftover worktrees and `worktree-agent-*` branches whose process has exited at the start of each iteration, never with `--force` (most 0.8.3 runs ended with locked or leftover worktrees)
- [ ] Factory builders run the repo's mutation testing on the files they changed and report surviving mutants, which count like a failing check, so a test that cannot fail is caught in the build round (the 0.8.3 runs shipped four such tests to review; see journal 2026-12-11)
- [ ] SessionStart digest lists the titles of queued items in `.brain/queue/`, so a session sees what the factory will build next
- [ ] CI runs the pytest suite on windows-latest too, so the UTF-8 fix is checked where cp1252 is the default
