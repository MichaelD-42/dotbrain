# Factory as orchestrator: plan

Spec: `.brain/specs/2026-12-06-factory-orchestrator-design.md` (approved 2026-12-06; the builder ships).

- [ ] **Skill.** Rewrite `plugins/brain/skills/factory/SKILL.md`: one rules list, the orchestrator's iteration, the builder's brief with its four requests, the report formats, recovery, stuck and the note procedure. Done when every step in the spec's Iteration and Recovery sections maps to a step in the skill, and the orchestrator's steps contain no edit, no suite run and no diff read.
- [ ] **Docs.** Update `docs/factory-loop.md` and the README paragraph to describe the orchestrator and builder split. Done when neither says the factory session builds items itself.
- [ ] **Brain.** Add a decision "The factory session orchestrates; a resumed builder subagent per item does the work" to `.brain/decisions.md`, and add the brain 0.8.0 line to `capabilities.md`. Done when both lines exist.
- [ ] **Release.** Bump `plugin.json` to 0.8.0 and run the suite (`.venv/bin/python -m pytest -q`). Done when the suite passes and the commit names its paths.
- [ ] **Smoke run.** In a scratch repo with a local bare `origin`, Pocock's skills installed and two queue items (one feature, and one whose done-when can't pass), run `claude -p "/loop /brain:factory"` in auto mode outside the sandbox, with the plugin loaded from this checkout. Done when the spec's Verification criteria are each read off the transcript and the journal records them.
