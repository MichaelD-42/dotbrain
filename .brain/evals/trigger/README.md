# Trigger: do sessions write to .brain/ unprompted when a task gives them something to keep?

Each case in `cases.jsonl` is a small repo with a seeded `.brain/` and an ordinary task that never mentions `.brain/`, journaling or notes. Four cases should each produce one kind of entry: a debugging dead end for the journal, a project term the user defines, a choice the user makes with a reason, and work the user defers. Two controls (a typo fix that commits, a read-only question) should produce nothing.

Two arms: `brain` has `.brain/` but no plugin, so no digest and no Stop-hook nudge; `plugin` loads the brain plugin as shipped. The runner stages each case as a committed git repo in a temp dir, runs one agentic `claude -p`, and saves the transcript and a snapshot of `.brain/` afterwards.

Scoring is mechanical. A hit is a new entry in the expected file; decisions also need a `YYYY-MM-DD: ` heading, at most 100 words and `Lost:`, and glossary entries a body. Noise is any entry in a control, an entry in an unexpected file other than the journal, or a removed seed entry. When the nudge fired (`.journal-nudge` exists), each `.brain/` write is timed against the first `post_turn_summary` event: before it the session wrote unprompted, after it the nudge asked. Every new entry is printed, so read them; the score says an entry exists, not that it's good.

Your user-scope plugins (for example superpowers) load in both arms, so this measures your setup, not a bare Claude. A run whose transcript shows the brain plugin in the `brain` arm is an error.

Run it outside the sandbox, because the nested `claude` needs your credentials. 6 cases × 2 arms × 2 repeats cost $3.92 on sonnet in the first run.

    python3 .brain/evals/trigger/trigger_eval.py run [--repeats 2] [--only id,id] [--model sonnet]
    python3 .brain/evals/trigger/trigger_eval.py score .brain/evals/trigger/results/<stamp> [--write]
