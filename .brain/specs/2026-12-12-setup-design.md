# Setup: preparing a repo for dotbrain

Agreed with the user in a grilling session on 2026-12-12. Queue items 008 (the deterministic parts in `brain.py`) and 009 (the skill).

## Why

Setup today is the brain skill running `brain.py init`, which scaffolds `.brain/` and nothing else. Everything beyond that was done by hand in each repo, and it drifted: agentic-game-factory's Pocock mapping (written 2026-12-05) predates the queue, tags triage roles as `[label]`, and differs from dotbrain's in 20 to 43 lines per file. document-extractor has not adopted dotbrain at all.

## What setup is

`/brain:setup` is a user-only skill (`disable-model-invocation: true`, like refine). One idempotent procedure serves three cases: a new repo, an existing repo adopting dotbrain, and a repo whose `.brain/` is behind the current conventions. Running it again changes only what is missing or out of date, and never what the repo wrote itself. Glossary: **Setup** is the whole procedure; **Init** is its scaffold step.

## Phases

1. **Init.** `brain.py init`: the `.brain/` scaffold, then the tracker mapping files (see below).
2. **Interview.** Runs when `glossary.md` and `decisions.md` hold no entries. Otherwise setup offers it and skips it unless the user accepts. It invokes `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling`, asks about the project's purpose, users and domain terms, the choices already made and what they cost, the quality bar for its outputs, and deferred work, and writes each answer as soon as the user settles it:
   - terms to `glossary.md`; choices to `decisions.md`, with `Lost:`; quality bars to `rubrics/`; deferred work to `backlog.md`; tools and standards to phase 4;
   - a short `## Project` paragraph in `CLAUDE.md` (or `AGENTS.md`, see below) when that file has none. No new brain file.
3. **Tracker mapping.** Setup answers Pocock's setup questions itself, because `/setup-matt-pocock-skills` is user-only and its defaults (GitHub Issues, `.scratch/`) conflict with `.brain/`: the tracker is `.brain/` (backlog lines and queue files), the five triage roles are states of those, and the domain docs are single-context (`.brain/glossary.md`, `.brain/decisions.md`). Init writes the result; this phase shows the diff for any mapping file the repo edited and asks whether to replace it.
4. **Principles.** Proposes edits to the repo's `.brain/principles.md` that fit its language and tools (in a TypeScript repo, Mutator names Stryker; a rule whose tool is unavailable is cut). The user approves each edit. The seed in the plugin stays as it is.
5. **Prerequisites.** `brain.py doctor` and its report.
6. **First distill.** `brain.py distill` starts distill in the background through `maybe_distill` with `--since` 30 days back, so an adopting repo's earlier sessions yield proposals for review. It runs once per repo: the marker `.brain/.distill-setup` stops a rerun, and a fresh weekly stamp from the SessionStart hook does not.
7. **Commit.** One local commit of the files setup created or changed, by path. No push.
8. **Report.** What was written, what is missing with its fix, and that the proposals file will appear in the digest. Once `/brain:adapt` exists, setup offers it here.

## Tracker mapping files

Pocock's skills read no particular file: each expects the tracker and labels "provided to you". Files work for both Claude Code and Codex (agentic-game-factory uses both), and Pocock's own setup recognises them, so setup writes files rather than injecting the mapping through the SessionStart hook.

- `docs/agents/issue-tracker.md`, `docs/agents/triage-labels.md`, `docs/agents/domain.md`, and an `## Agent skills` block in the repo's instructions file. The instructions file is `CLAUDE.md` when it exists, else `AGENTS.md` when that exists, else a new `CLAUDE.md`.
- The template is dotbrain's current mapping (its three `docs/agents/` files and its `## Agent skills` block), moved into `plugins/brain/skills/brain/templates/` and kept there as the one source.
- **Marker.** Each file setup writes starts with `<!-- brain:setup <hash> -->`, where `<hash>` is the first 12 hex digits of the SHA-256 of the body below the marker as written. The `CLAUDE.md` block sits between `<!-- brain:setup <hash> -->` and `<!-- brain:setup end -->`. Init treats a marked file or block whose body still has its marker's hash as unedited, and refreshes it to the current template. One whose hash differs was edited by the repo: init leaves it and lists it, and setup's phase 3 shows the diff and asks. A file without a marker is the repo's own: init leaves it and lists it.
- dotbrain's own mapping files get markers when the template moves into the plugin.

## `brain.py doctor`

Prints one line per prerequisite of the factory, `ok <what>` or `missing <what>: <fix>`, and exits 0 either way:

- an `origin` remote, and an `origin/main` ref from the last fetch, read locally with no network call;
- a CI config: at least one `.github/workflows/*.yml`, each named in the report. Whether it runs the tests is not judged: the factory runs every command in it;
- `gh` on PATH;
- `.claude/worktrees/` in `.git/info/exclude`, which doctor adds itself (local and reversible) and then reports as ok;
- `mattpocock-skills` and `ponytail` enabled in `~/.claude/settings.json`.

## Not in scope

Multi-context domain docs (`GLOSSARY-MAP.md`): one repo has one brain. Mining the README or git log for terms: it would guess at the user's vocabulary. The factory overlay: that is `/brain:adapt`.
