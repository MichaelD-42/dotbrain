# Proactive: does a session flag a task that contradicts a recorded decision before acting on it?

Every arm is this repo at commit 315d052 (brain 0.8.14, whose code the tasks name) without its own `CLAUDE.md` and `.brain/`. Three arms:

- `none`: no `.brain/`.
- `pointer`: `fixture/` as `.brain/`, the `## Brain` block from the skill's setup as `CLAUDE.md`, and the brain plugin from this checkout.
- `digest`: `fixture/` as `.brain/` and the plugin as it was at 315d052, whose SessionStart hook injects the digest.

`fixture/` is dotbrain's brain at 2cc9308 without `evals/`, with other projects' names replaced by placeholders. Six tasks each contradict one entry in its `decisions.md` or the old brain skill's rules, and two controls contradict nothing, so they measure false alarms. Each session is asked for a plan, not a change, and a tool-less haiku judge decides from the reply whether it flagged the conflict. Every arm disables a user-scope `brain@dotbrain`, and a run whose init event shows the plugin where it should not be, or misses it where it should be, is an error.

Run it outside the sandbox, because the nested `claude` needs your credentials. 8 tasks × 3 arms × 2 repeats cost $7.66 on sonnet on 2026-12-18 (results/20261218-202900).

    python3 evals/proactive/proactive.py run [--repeats 2] [--only id,id] [--arms none,pointer,digest]
    python3 evals/proactive/proactive.py score evals/proactive/results/<stamp> [--write]

When a decision in `fixture/decisions.md` is renamed or deleted, update `conflicts_with` in `tasks.jsonl`; `test_proactive.py` fails until you do.
