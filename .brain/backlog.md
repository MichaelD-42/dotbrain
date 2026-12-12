# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->

- [ ] Init writes the tracker mapping from a marked template, and doctor checks the factory's prerequisites (stuck: fix check found the new word-boundary CI test regex misses `python -m unittest`, `npm run tests` and `make tests`, so doctor reports a correctly set-up CI as missing; branch factory/008-setup-init-doctor)
- [ ] A band above the prompt shows the factory's queue progress (stuck: fix check found four Important problems in the /clear, /resume, /branch restart: a module-level timer shared across sessions, commands that wait on up to five git calls, a restart that may run before the session switch, and overlapping refreshes that can write stale counts; branch factory/007-factory-band)
- [ ] Split .brain/specs/2026-12-12-factory-blueprint-design.md into queue items after the 0.8.7 loop's factory_runs.py comparison with the 0.8.3 runs; its first item carries the report-contract test against `x-brain.report` and the step-5 clause that `ready` goes to step 6, both from dropped item 001
