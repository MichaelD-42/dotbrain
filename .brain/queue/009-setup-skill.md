# /brain:setup prepares a repo for dotbrain in one rerunnable pass
kind: feature
done when: `uv run pytest` passes with test_skills.py expecting a `setup` skill whose frontmatter has `disable-model-invocation: true`, and the journal entry records one hand run of the skill's phases 1 and 3 to 8 on a scratch repo whose `.brain/` holds one glossary entry and one decision: every question the skill put to the user, each declined, and each phase's done-condition with whether it held
spec: .brain/specs/2026-12-12-setup-design.md

- New skill `plugins/brain/skills/setup/SKILL.md` with the spec's eight phases, each ending on a condition the agent can check. The interview invokes `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling` with the Skill tool and writes each settled answer at once, through the brain skill.
- The brain skill's **Set up** line and the README's Usage section point to `/brain:setup`; `init` stays the scaffold step.
- Phase 6 starts `distill.py --days 30` in the background the way `maybe_distill` does, outside the sandbox, and writes the stamp so the SessionStart hook does not start a second run.
- Depends on 008 (init's mapping and `doctor`). If 008 is not on origin/main, report needs-approval.
- Bump the patch version in plugin.json and name it in the capabilities line.
Tests: test_skills.py's frontmatter test gains `setup`. The skill's prose is checked by the hand run in the done-when:
- You cannot invoke the skill (it is user-only, and your session loads the installed plugin, which lacks it), so read the branch's `SKILL.md` and carry out phases 1 and 3 to 8 as it words them, running `brain.py` from the branch, in a scratch git repo under `$TMPDIR` whose `.brain/` you seed with one glossary entry and one decision.
- Wherever the skill asks the user (the interview offer, replacing an edited mapping file, each principles edit, anything in the report), take the no or skip answer and log the question.
- Phase 6 is done when the stamp is written and `distill.py --days 30` has started; its nested `claude` cannot authenticate in your sandbox, so the later error in the scratch repo is expected. Note it.
Record the run in the journal entry.
Tunable: none
