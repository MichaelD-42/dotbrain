# Retrieval: can a fresh session answer questions that only .brain/ records?

Three arms: `none` (no `.brain/`), `brain` (`.brain/`, no plugin), `plugin` (`.brain/` plus the SessionStart digest). Each arm runs on a temp copy of the repo with `.brain/evals/` removed, so the gold answers never leak.

Run it outside the sandbox, because the nested `claude` needs your credentials. 15 questions × 3 arms costs about $4.30 on sonnet.

    python3 .brain/evals/retrieval/retrieval.py run [--only id,id] [--model sonnet]
    python3 .brain/evals/retrieval/retrieval.py score .brain/evals/retrieval/results/<stamp>

Scoring uses regex groups in `questions.jsonl`, which are loose; see the backlog.
