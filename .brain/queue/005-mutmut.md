# Mutation testing runs on dotbrain's scripts
kind: feature
done when: `uv run mutmut run` completes over plugins/brain/skills/*/scripts/*.py with the plugin's tests and prints its summary, `uv run pytest` passes, and the Mutator heading in .brain/principles.md names the tool
spec: none

The factory builder runs mutation testing on changed files where a repo has it; dotbrain has none, so its own loops never exercise that gate.
- Add mutmut as a dev dependency (uv.lock updated) and configure it in pyproject.toml: mutate the scripts under plugins/brain/skills/, run plugins/brain/tests. If mutmut 3 cannot mutate scripts the tests load by path, use cosmic-ray instead; that choice is agreed.
- Gitignore the tool's work directory and cache.
- CI does not run it: mutmut does not run on Windows, and the suite must stay fast.
- In .brain/principles.md only (not the seed in plugins/), change the Mutator bullet to name the tool and its command. Leave the other principles as they are.
- README Contributing: one line with the command.
No plugin version bump: plugins/ is unchanged.
Tests: the done-when run is the check. Record its score (killed/total) in the journal entry; surviving mutants outside this item's lines are not this item's work, so list them as one backlog line.
Tunable: none
