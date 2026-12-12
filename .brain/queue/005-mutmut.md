# Mutation testing runs on dotbrain's scripts
kind: feature
done when: `uv run pytest` passes, including `.brain/scripts/test_mutate.py`: in a temporary git repo with an untracked script under `plugins/brain/skills/`, `mutate.sh` exits 1 and names that file without calling `uv`; with a clean tree it gets past the check and calls `uv`
spec: none

Resume the branch factory/005-mutmut: it already holds the cosmic-ray config in pyproject.toml, `.brain/scripts/mutate.sh` (mutants run in a throwaway copy of the tracked files), the decision "Mutation-test the scripts with cosmic-ray, not mutmut", the principles and README lines, and a backlog line for the 215 surviving mutants. Keep all of that.
The open defect, from the fix check: the copy holds only tracked files while `cosmic-ray init` runs in the checkout, so `mutate.sh all` errors on or silently skips an untracked script. Fix: before any other command, `mutate.sh` runs `git status --porcelain -- plugins/brain/skills`; if it lists anything (untracked or modified), it prints each path with "commit or stash first" and exits 1. Do not widen the copy.
Out of scope: killing the surviving mutants and finding the mutant that leaked `.gitkeep` files into `.brain/`; that stays the backlog line the branch adds.
No plugin version bump: plugins/ is unchanged.
Tests: `.brain/scripts/test_mutate.py`, added to `testpaths` in pyproject.toml. It copies `mutate.sh` into a temporary git repo and puts a fake `uv` first on PATH that records whether it was called. Case 1: an untracked file under `plugins/brain/skills/` gives exit 1, the file named in the output, and no `uv` call. Case 2: a clean tree reaches the fake `uv`. Skip the test where `sh` is not found.
Tunable: none
