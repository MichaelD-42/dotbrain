# Distill: does it catch planted corrections and brain conflicts, and stay quiet on approvals?

Each case in `cases.jsonl` is a small `.brain/` plus a few exchanges, with the corrections and inconsistencies planted in it listed under `expect` and approvals or already-recorded preferences under `decoys`. The runner builds `distill.py`'s real prompt from the case with distill's own functions and makes one tool-less `claude -p` call, so transcript parsing and `~/.claude/projects` are not involved.

Scoring is string matching, no judge. An expected item is caught when a proposal has its kind, its target if one is given, and its quote in the evidence or text. With `"field": "text"` the quote must be in the text, which checks which side of a contradiction the proposal deletes. Matching ignores case, spacing, backticks and curly quotes, and accepts evidence that elides the middle of a quote with an ellipsis. A proposal quoting a decoy is a false proposal. Anything else is unplanned: printed for reading, not scored, because distill can find real problems nobody planted.

Run it outside the sandbox, because the nested `claude` needs your credentials.

    python3 .brain/evals/distill/distill_eval.py run [--repeats 2] [--only id,id] [--model sonnet]
    python3 .brain/evals/distill/distill_eval.py score .brain/evals/distill/results/<stamp> [--write]

`score` prints only; `--write` replaces that run's `scores.json`, which is wrong once `cases.jsonl` has changed since the run.
