# Init writes the tracker mapping from a marked template, and doctor checks the factory's prerequisites
kind: feature
done when: `uv run pytest` passes, with doctor tests through the CLI for: one workflow file present gives ok and names it; no workflow gives missing; no `origin` remote gives missing remote; `origin` without an `origin/main` ref gives missing with the fetch fix; an `origin/main` ref gives ok, also when `origin` points at a path that does not exist (no network call); and the branch's existing init and template tests still pass
spec: .brain/specs/2026-12-12-setup-design.md (the "Tracker mapping files" and "brain.py doctor" sections, as revised on 2026-12-12)

Resume the branch factory/008-setup-init-doctor (at dac0f9e): it holds the marked templates, init's write and refresh, and doctor's five checks. Keep the templates, init and the gh, exclude and plugin checks as they are.
- CI check: drop `ci_runs_tests` and its regex. Report `ok CI config: <each .github/workflows/*.yml found>`, or `missing CI config: add a .github/workflows/*.yml that runs the test suite`. Do not judge whether a workflow runs tests: each regex so far missed valid commands, and the factory runs every command in the CI config anyway.
- Remote check: drop `ls-remote` and its 10-second timeout. `git remote get-url origin` failing gives `missing origin remote: git remote add origin <url>`; `git rev-parse --verify --quiet refs/remotes/origin/main` failing gives `missing origin/main: git fetch origin (push main first if the remote is empty)`. Both are local, so no network, ssh prompt or leftover process.
- Remove helpers and tests these changes orphan.
- Version: the branch's 0.8.9 is taken if another item shipped it first; use the next free patch version and name it in the capabilities line.
Tests: in plugins/brain/tests/test_brain.py, through the CLI in temporary git repos, as the branch's doctor tests do.
Tunable: none
