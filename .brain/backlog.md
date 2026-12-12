# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->

- [ ] Kill or delete the 215 mutants that survive the 2026-12-12 cosmic-ray baseline (distill.py 103/466, factory_runs.py 70/209, brain.py 42/658), and find which mutant escaped a test's temp dir: a run in the checkout left `.brain/plans|queue|specs/.gitkeep` there, so mutate.sh works in a copy (found by 005-mutmut)
- [ ] Init writes the tracker mapping from a marked template, and doctor checks the factory's prerequisites (stuck: fix check found the new word-boundary CI test regex misses `python -m unittest`, `npm run tests` and `make tests`, so doctor reports a correctly set-up CI as missing; branch factory/008-setup-init-doctor)
- [ ] Split .brain/specs/2026-12-12-factory-blueprint-design.md into queue items after the 0.8.7 loop's factory_runs.py comparison with the 0.8.3 runs; its first item carries the report-contract test against `x-brain.report` and the step-5 clause that `ready` goes to step 6, both from dropped item 001
