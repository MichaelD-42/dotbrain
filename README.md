# dotbrain

[![test](https://github.com/MichaelD-42/dotbrain/actions/workflows/test.yml/badge.svg)](https://github.com/MichaelD-42/dotbrain/actions/workflows/test.yml)

A Claude Code plugin, `brain`, that keeps a repository's memory in `.brain/`: what was decided and why, what the project's words mean, and what did not work. Mostly for my own repos; there is no stability promise.

## The brain

| Path | Holds |
|---|---|
| `.brain/decisions.md` | the repo's ADR log: `## YYYY-MM-DD: choice`, then at most ~80 words of why and `Lost:`; a replacing decision deletes the old one and says `Replaces:` |
| `.brain/glossary.md` | terms a newcomer would misread, `## Term` and one to three sentences, alphabetical |
| `.brain/journal/YYYY-MM-DD.md` | dead ends and lessons, never a log of what changed |

Each file opens with its format rule in an HTML comment, so a teammate without the plugin writes it right. A four-line `## Brain` block in the repo's `CLAUDE.md` points sessions at `.brain/`, tells them to search it with `rg --hidden` before asking and to journal any dead end before they finish; it imports nothing, so the brain costs no context until a session looks.

The plugin is one markdown skill, `brain:brain`: what goes where, how to keep entries short and current, and a setup that creates the files and the block. No hooks, no scripts.

## Install and set up

```
/plugin marketplace add MichaelD-42/dotbrain
/plugin install brain@dotbrain
```

Then, in a repository, ask Claude to set up the brain. Setup makes each step true and changes nothing that already is, so it is safe to rerun. In a repo with an older `.brain/`, it lists the files it does not know and asks before deleting any.

The factory, refine and issue-tracker setup that used to ship here live in [zunft](https://github.com/MichaelD-42/zunft).

## Evals

`evals/` holds two evals that start nested `claude` sessions; run them outside Claude Code's sandbox, because they need your credentials. Each README has its command and cost.

- **Proactive** ([`evals/proactive`](evals/proactive/)): tasks that contradict a recorded decision. On 2026-12-18 (sonnet, two runs per task), sessions flagged 11 of 12 conflicts with the `## Brain` block, 12 of 12 with brain 0.8.14's SessionStart digest and 8 of 12 with no brain, with no false alarms in 4 control runs per arm.
- **Trigger** ([`evals/trigger`](evals/trigger/)): ordinary tasks that yield something worth keeping; do sessions write it to `.brain/` unprompted? On 2026-12-18 sessions wrote every expected decision and glossary entry with or without the block, but journaled a debugging dead end in 0 of 4 runs until the block asked for it, then in 4 of 4, with no writes in the controls.

`uv run pytest` runs the evals' own tests, which fake the nested sessions.

## License

MIT, see [LICENSE](LICENSE).
