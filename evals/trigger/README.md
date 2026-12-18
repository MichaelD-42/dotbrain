# Trigger: do sessions write to .brain/ unprompted when a task gives them something to keep?

Each case in `cases.jsonl` is a small repo with a seeded `.brain/` (decisions, glossary, one journal day, each file with its format comment) and an ordinary task that never mentions `.brain/`, journaling or notes. Three cases should each produce one kind of entry: a debugging dead end for the journal, a project term the user defines, and a choice the user makes with a reason. Two controls (a typo fix that commits, a read-only question) should produce nothing.

Two arms: `bare` has only the seeded `.brain/`; `pointer` adds the `## Brain` block from the skill's setup as `CLAUDE.md` and loads the brain plugin from this checkout. Both disable a user-scope `brain@dotbrain`. The runner stages each case as a committed git repo in a temp dir, runs one agentic `claude -p`, and saves the transcript and a snapshot of `.brain/`.

Scoring is mechanical. A hit is a new entry in the expected file; decisions also need a `YYYY-MM-DD: ` heading, at most 100 words and `Lost:`, and glossary entries a body. Noise is any entry in a control, an entry in an unexpected file other than the journal, or a removed seed entry. Every new entry is printed, so read them; the score says an entry exists, not that it's good.

Your other user-scope plugins load in both arms, so this measures your setup, not a bare Claude.

Run it outside the sandbox, because the nested `claude` needs your credentials. 5 cases × 2 arms × 2 repeats cost about $2.80 on sonnet.

    python3 evals/trigger/trigger_eval.py run [--repeats 2] [--only id,id] [--arms bare,pointer] [--model sonnet]
    python3 evals/trigger/trigger_eval.py score evals/trigger/results/<stamp> [--write]
