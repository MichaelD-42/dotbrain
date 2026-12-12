# Backlog

<!-- `- [ ] The reviewer brief makes a reviewer report each finding at the severity the review skill gave it; a reviewer who disagrees says so in prose, not in the findings line. Twice in the 0.8.8 loop (005 fix check, 000 first pass) a reviewer lowered the skill's Important to Minor, which decided whether the item went back to the builder
- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->

- [ ] Run /brain:setup in document-extractor once 009 ships: its brain is empty, so the interview runs for real; this is the interview's acceptance test (ready-for-human)
- [ ] Kill or delete the 215 mutants that survive the 2026-12-12 cosmic-ray baseline (distill.py 103/466, factory_runs.py 70/209, brain.py 42/658), and find which mutant escaped a test's temp dir: a run in the checkout left `.brain/plans|queue|specs/.gitkeep` there, so mutate.sh works in a copy (found by 005-mutmut)
- [ ] Split .brain/specs/2026-12-12-factory-blueprint-design.md into queue items after the 0.8.7 loop's factory_runs.py comparison with the 0.8.3 runs; its first item carries the report-contract test against `x-brain.report` and the step-5 clause that `ready` goes to step 6, both from dropped item 001
