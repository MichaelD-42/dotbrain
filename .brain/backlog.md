# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->

- [ ] A band above the prompt shows the factory's queue progress (stuck: fix check found four Important problems in the /clear, /resume, /branch restart: a module-level timer shared across sessions, commands that wait on up to five git calls, a restart that may run before the session switch, and overlapping refreshes that can write stale counts; branch factory/007-factory-band)
- [ ] Mutation testing runs on dotbrain's scripts (stuck: fix check found .brain/scripts/mutate.sh copies only tracked files while cosmic-ray init in the checkout picks up untracked scripts, so a new un-added script is silently skipped, or makes `mutate.sh all` fail; branch factory/005-mutmut)
- [ ] Split .brain/specs/2026-12-12-factory-blueprint-design.md into queue items after the 0.8.7 loop's factory_runs.py comparison with the 0.8.3 runs
- [ ] A test pins the factory's report fields to what the orchestrator reads (stuck: fix check found the report-line filter counts every indented fenced line, so indented builder-brief prose still satisfies a field, and the status regex lost its line-start anchor; branch factory/001-factory-report-contract)
