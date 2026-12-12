# Parallel reviewers

Asked for by the user on 2026-12-12. Brain 0.8.12.

## Why

Each reviewer already works in its own worktree on a fixed commit and reports independently, so running them one after another only adds wall-clock time.

## Design

- The reviewers of one review pass, the first pass and the fix check, start together as parallel subagents, each in its own worktree. The orchestrator waits for all their reports before it decides.
- The builder stays one at a time.
- `ponytail-review` no longer has to run last, because reviewers do not see each other's reports.
