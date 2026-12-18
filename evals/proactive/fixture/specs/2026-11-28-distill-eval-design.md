# Distill positive-control eval

## Why
`distill.py` has only been checked by hand: once on a real session, once with a hidden decision, once with three planted conflicts (caught 2). Before trusting it to run weekly on every repo, measure both jobs on cases with known answers: does it catch planted corrections and brain inconsistencies, and does it stay quiet on approvals and on what the brain already says?

Goals: a repeatable baseline for recall and false proposals, per job. Non-goals: tuning distill's prompt (that is the next step, once the baseline exists); testing transcript parsing (unit-tested already). Anti-goal: cases whose wording gives the answer away ("please record a decision that…"), which would make recall meaningless.

## Approaches
- **A, chosen: hand-written cases, string-matched.** Deterministic, free to score, and it also tests the prompt's "exact quote" instruction.
- B: same cases, haiku judge. Tolerates paraphrase but adds noise and cost; fall back to it only if A's matching proves too strict on real output.
- C: real labelled transcripts. Rejected: private prompts in the repo, slow to label.

## Design
`.brain/evals/distill/`: `distill_eval.py`, `cases.jsonl`, `test_distill_eval.py`, `README.md`, `results/<stamp>/`, matching the retrieval and proactive evals.

A case is one JSON line:
```json
{"id": "...", "brain": {"decisions.md": "...", "backlog.md": "...", "journal/2026-11-20.md": "..."},
 "exchanges": [{"reply": "...", "prompt": "..."}],
 "expect": [{"kind": "decision", "quote": "distinctive phrase", "target": "decisions.md"}],
 "decoys": ["commit it", "phrase of something the brain already records"]}
```

`run [--repeats 2] [--model sonnet] [--only id,id]` writes each brain to a temp `.brain/`, builds the prompt with distill's own `existing()`, `render_exchanges()` and `PROMPT` (synthetic session ids and timestamps), makes one tool-less `claude -p` call, and saves the raw reply. `score RESULTS_DIR` re-scores saved replies, parsing them with distill's `parse_proposals`.

Scoring, after lowercasing and collapsing whitespace:
- an expected item is **caught** if a proposal has the same `kind`, its `evidence` contains the `quote`, and, when `target` is given, the same target (ignoring a leading `.brain/`);
- a proposal whose `evidence` contains a decoy is a **false proposal**;
- every other proposal is **unplanned**: printed for reading, not scored.

Summary per job (corrections: every kind except `conflict`; conflicts) gives caught/planted, false proposals and cost.

About 8 cases, 2 repeats, sonnet, roughly $1–2:
- corrections: one each of rubric, glossary, decision, backlog and user-memory; a decision that replaces a recorded one (expects a decision and a `conflict`); approvals and a preference the brain already holds, as decoys;
- conflicts: contradicting decisions, an over-long decision, a backlog item the journal shows done, a term defined twice, a rubric against a decision, and an obsolete-but-not-contradicted entry (the kind missed last time);
- one clean control: consistent brain, approvals only; any proposal there is a false one or unplanned.

Shared code comes from `retrieval.py` (`NESTED_ENV`) and distill itself, imported by path. Tests cover case validity (every quote appears verbatim in its case's exchanges or brain, so a case can't expect what isn't there) and the scorer on canned replies.

## Left to the builder
Case wording, within the anti-goal; summary layout.
