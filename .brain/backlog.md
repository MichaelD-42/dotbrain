# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->

- [ ] Step 7 says Minor findings are optional, yet a `fix` finding on a line the last fix round did not write goes to Stuck with no severity limit; settle which wins (follow-up from built-in code-review, fix check of 000-review-convergence)
- [ ] `brain.py init` crashes with UnicodeEncodeError on `print(f"brain ready at {b}")` under a repo path that is not valid UTF-8 (found by 009-setup-skill)
- [ ] The `docs/agents/domain.md` template that init writes (shipped in 008, brain 0.8.9) quotes a dotbrain-only decision ("2026-12-05: The factory ships to trunk…") as its example, so every repo set up gets it; replace it with a neutral example (found by 009-setup-skill)
- [ ] A band above the prompt shows the factory's queue progress (stuck: the fix check kept "current item" Important — with git only, a kept stuck branch that is queued again is named as current while another item is built or while the factory is idle; decide whether the item names only a branch a worktree has checked out, or states this as a phase-1 limit until the status file; branch factory/007-factory-band)
- [ ] Run /brain:setup in document-extractor once 009 ships: its brain is empty, so the interview runs for real; this is the interview's acceptance test (ready-for-human)
- [ ] Kill or delete the 215 mutants that survive the 2026-12-12 cosmic-ray baseline (distill.py 103/466, factory_runs.py 70/209, brain.py 42/658), and find which mutant escaped a test's temp dir: a run in the checkout left `.brain/plans|queue|specs/.gitkeep` there, so mutate.sh works in a copy (found by 005-mutmut)
- [ ] Split .brain/specs/2026-12-12-factory-blueprint-design.md into queue items after the 0.8.7 loop's factory_runs.py comparison with the 0.8.3 runs; its first item carries the report-contract test against `x-brain.report` and the step-5 clause that `ready` goes to step 6, both from dropped item 001
