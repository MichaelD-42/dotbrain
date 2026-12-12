# /brain:setup prepares a repo for dotbrain in one rerunnable pass
kind: feature
done when: `uv run pytest` passes with test_skills.py expecting a `setup` skill whose frontmatter has `disable-model-invocation: true`, and the journal entry records one run of the skill's phases 1 and 3 to 8 on a scratch git repo whose `.brain/` already holds a glossary entry and a decision, so the interview is offered and declined
spec: .brain/specs/2026-12-12-setup-design.md

- New skill `plugins/brain/skills/setup/SKILL.md` with the spec's eight phases, each ending on a condition the agent can check. The interview invokes `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling` with the Skill tool and writes each settled answer at once, through the brain skill.
- The brain skill's **Set up** line and the README's Usage section point to `/brain:setup`; `init` stays the scaffold step.
- Phase 6 starts `distill.py --days 30` in the background the way `maybe_distill` does, outside the sandbox, and writes the stamp so the SessionStart hook does not start a second run.
- Depends on 008 (init's mapping and `doctor`). If 008 is not on origin/main, report needs-approval.
- Bump the patch version in plugin.json and name it in the capabilities line.
Tests: test_skills.py's frontmatter test gains `setup`. The skill's prose is checked by the hand run in the done-when, on a scratch repo outside dotbrain; the builder cannot answer an interview, so the scratch brain is non-empty and the interview is declined. Record the run's report in the journal entry.
Tunable: none
