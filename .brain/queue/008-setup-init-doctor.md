# Init writes the tracker mapping from a marked template, and doctor checks the factory's prerequisites
kind: feature
done when: `uv run pytest` passes, including tests through the `brain.py` CLI for: init in a fresh repo writes the scaffold and the mapping; a second init changes no file; a marked file whose body matches its hash but differs from the current template is refreshed; a marked file whose body was edited is listed and left as it is; an unmarked file at a mapping path is listed and left; `doctor` reports `missing` for a repo without an `origin` remote
spec: .brain/specs/2026-12-12-setup-design.md (the "Tracker mapping files" and "brain.py doctor" sections)

- Move dotbrain's `docs/agents/{issue-tracker,triage-labels,domain}.md` and its `## Agent skills` block from `CLAUDE.md` into `plugins/brain/skills/brain/templates/` as the one source, and give dotbrain's own copies their markers (`<!-- brain:setup <12-hex SHA-256 of the body> -->`; the `CLAUDE.md` block ends with `<!-- brain:setup end -->`).
- `init` writes and refreshes them as the spec says, choosing `CLAUDE.md`, else `AGENTS.md`, else a new `CLAUDE.md`, and prints which mapping files it left because they were edited or unmarked. It still never overwrites anything else.
- New subcommand `brain.py doctor`, with the five checks in the spec, one line each, exit 0. It adds `.claude/worktrees/` to `.git/info/exclude` when missing. Read the enabled plugins from `~/.claude/settings.json` under the `HOME` the process sees; tests set `HOME` (and `USERPROFILE`) to a fixture, as test_distill.py already does.
- Stdlib only. UTF-8 on every read and write.
- Bump the patch version in plugin.json and name it in the capabilities line.
Tests: in plugins/brain/tests/test_brain.py, through the CLI the way the existing init tests call it, in temporary git repos.
Tunable: none
