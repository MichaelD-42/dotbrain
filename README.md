# dotbrain

Two Claude Code plugins that give each repository a durable memory in `.brain/`, so a fresh session starts out knowing what earlier sessions decided, learned and deferred.

`brain` keeps the project's glossary, journal, backlog, decisions, rubrics, evals and superpowers plans in `.brain/`, committed with the code. At session start it injects a short digest: the open backlog, recent journal headings, recent decisions, ADR titles, rubrics, evals and glossary terms. Once a week it reads your recent sessions in that repo and drafts additions from the corrections you made, which you review before anything is written. `recording-decisions` handles the decisions that deserve a full Architecture Decision Record: when to write one, MADR 4.0 templates, the accept/supersede lifecycle, and hooks that keep decided ADRs from being edited.

## Install

In a Claude Code session:

```
/plugin marketplace add MichaelD-42/dotbrain
/plugin install brain@dotbrain
/plugin install recording-decisions@dotbrain
```

From a shell:

```bash
claude plugin marketplace add MichaelD-42/dotbrain
claude plugin install brain@dotbrain                   # --scope user|project|local
claude plugin install recording-decisions@dotbrain
claude plugin marketplace update dotbrain               # later: fetch new versions
claude plugin update brain@dotbrain --scope user        # ...and install them
```

The repository is private, so `marketplace add` needs git access to it on that machine. Changes load on the next restart. Both plugins are stdlib-only Python 3.12+ and need no setup.

## Use

In a repository, ask Claude to set up `.brain/` (the brain skill runs `brain.py init`). It creates:

| Path | Holds |
|---|---|
| `glossary.md` | project terms a newcomer would misread, `## Term` each |
| `backlog.md` | deferred work as `- [ ]` lines |
| `decisions.md` | choices that would otherwise be relitigated, with why and what lost |
| `journal/YYYY-MM-DD.md` | what happened, what was learned, what's next |
| `adr/` | full ADRs, written through recording-decisions (`.adr-dir` points it here) |
| `plans/`, `specs/` | superpowers plans and specs, instead of `docs/superpowers/` |
| `rubrics/` | the project's quality bar per kind of output, one checkable criterion per line |
| `evals/` | rerunnable checks of output quality or agent behaviour, each with a `README.md` |
| `scripts/` | helpers worth keeping for the repo |

Commit it with the code. Reading needs nothing special: the digest points sessions at `.brain/`, and Claude Code's Grep tool searches it, though plain `rg` needs `--hidden`. The skill tells Claude when to write each file and in what format. It also tells Claude to check work against matching rubrics and rerun covering evals before calling it done.

When the digest lists a pending proposals file, go through it with Claude: accept, edit or drop each proposal, then delete the file. Proposals of kind `user-memory` are about how you work in general, so they go to Claude's user memory, not `.brain/`.

## How it works

`brain`'s `SessionStart` hook runs `brain.py context`. It is silent in repos without `.brain/`. Otherwise it prints a guide and a digest capped to stay small, about 650 tokens in this repo. The rest of the brain is one search away.

The same hook checks `.brain/.distill-stamp`. If the stamp is missing or a week old, the hook updates it and starts `distill.py` in the background. Distill reads `~/.claude/projects/*/*.jsonl` and keeps only your own prompts made inside this repo, deduplicated across forked sessions. It pairs each prompt with the end of the reply it answered and asks a tool-less `claude -p` which ones were corrections, preferences or quality bars worth keeping. The answers go to `.brain/proposals/<date>.md`, and the next session's digest lists that file. Only repos you open get distilled, and each run covers everything since the previous stamp. The stamp, log, status and proposals are machine-local and gitignored. A failed run shows up in the digest.

`recording-decisions`' hooks are in the plugin's `hooks.json`, so they are active whether or not its skill has loaded. Before an edit to a decided ADR, the hook blocks body changes and points to `adr.py supersede`. After an edit, it validates the ADR directory.

## Results

These come from this repo's own evals in [`.brain/evals/`](.brain/evals/), on sonnet with one or two runs per cell, so treat them as directional.

The retrieval eval asked 15 questions in fresh sessions. On the 10 that only `.brain/` can answer, sessions without `.brain/` answered 0 from a record, and sessions with it answered 10, with or without the digest. The digest only cut tool calls, from 1.8 to 1.2 per question. Claude Code's Grep tool finds `.brain/` on its own.

The proactive eval gave sessions tasks that contradict a recorded decision and asked for a plan. Sessions with the digest flagged the conflict in 12 of 12 runs, sessions with only `.brain/` in 11 of 12. Neither raised a false alarm on the 4 control runs. The digest again mostly saved tool calls, 2.5 against 3.8 per task. There's a confound: every task in this repo names `.brain/` or its scripts, so sessions open the brain anyway. The test that decides whether the digest earns its place is a repo whose tasks don't point at `.brain/`.

## Developing

```bash
uv run pytest                                     # all suites: both plugins and the evals' own tests
claude --plugin-dir plugins/brain --plugin-dir plugins/recording-decisions
```

An installed plugin is a copy in `~/.claude/plugins/cache/`, so edits here reach a session only through `--plugin-dir` or a marketplace update. The evals start nested `claude` sessions and need your credentials, so run them outside Claude Code's sandbox. Each eval's README has its command and cost.

## For agents

- **Changing this repo:** read the digest, then search `.brain/` before re-deciding anything. `decisions.md` records why the layout is what it is.
- **Tests:** `uv run pytest` from the root. A new eval's tests go next to it and into `testpaths` in `pyproject.toml`.
- **Evals:** an eval that tests Claude must stage a copy of the repo without `.brain/evals/`, as `stage()` in `.brain/evals/retrieval/retrieval.py` does, so the answer keys never reach the session under test.
