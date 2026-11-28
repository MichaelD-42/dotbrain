# Distill Positive-Control Eval Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure `distill.py`'s recall and false proposals on hand-written cases with known answers, for both its correction job and its consistency check.

**Architecture:** One stdlib script in `.brain/evals/distill/` that stages each case's brain in a temp dir, builds distill's real prompt with distill's own functions, makes one tool-less `claude -p` call per case and repeat, and string-matches the proposals against the case's expected items and decoys.

**Tech Stack:** Python 3.12 stdlib, `claude -p`, pytest via `.venv/bin/python -m pytest`.

**Spec:** `.brain/specs/2026-11-28-distill-eval-design.md`

## Global Constraints

- Location `.brain/evals/distill/`; layout matches the retrieval and proactive evals (`results/<YYYYmmdd-HHMMSS>/`, `meta.json`, `scores.json`, `run` and `score` subcommands).
- Defaults: `--model sonnet`, `--repeats 2`, `--workers 4`; nested calls use `retrieval.NESTED_ENV`.
- Distill is imported by path from `plugins/brain/skills/brain/scripts/`; its `PROMPT`, `existing`, `render_exchanges`, `parse_proposals` are used unchanged. `distill.py` itself is not modified.
- Matching: lowercase and collapse whitespace on both sides, then substring. Quotes and decoys are plain words, no backticks or markdown, at least 4 words, so formatting can't break a match.
- Case wording must not name the expected kind or say "record", "decision", "backlog", "glossary" or "rubric" in a user prompt.
- Stdlib only; no new dependencies.

## Review Focus

1. Model reply that isn't a JSON array, or `claude -p` exits non-zero: that case/repeat is scored as an error row and the rest of the run continues.
2. A proposal missing `evidence`, `kind` or `target`, or a non-dict item in the array: treated as empty strings, never a crash.
3. A model that quotes with backticks or changed spacing (`` `docs/superpowers` `` for docs/superpowers): normalisation strips backticks so it still matches.
4. A decoy that is a substring of an expected quote (or the reverse) would count one proposal as both caught and false: the case-validity test forbids overlap.
5. Re-scoring a results dir after a case was removed from `cases.jsonl`: replies for unknown ids are skipped, as in retrieval.

---

### Task 1: Scorer

**Files:**
- Create: `.brain/evals/distill/distill_eval.py`
- Test: `.brain/evals/distill/test_distill_eval.py`

**Interfaces:**
- Produces: `norm(s: str) -> str` (lowercase, backticks removed, whitespace collapsed); `score_case(case: dict, proposals: list) -> dict` returning `{"caught": [quote...], "missed": [quote...], "false": [proposal...], "unplanned": [proposal...], "planted": {"corrections": int, "conflicts": int}, "hits": {"corrections": int, "conflicts": int}}`; `summarize(rows: list[dict]) -> str`. Job of an expect item: `"conflicts"` if `kind == "conflict"`, else `"corrections"`. Target compare strips a leading `.brain/`.

- [ ] **Step 1: Write the failing tests** (`ScoreTest`)

```python
CASE = {"id": "c", "expect": [
    {"kind": "decision", "quote": "we keep the cache local"},
    {"kind": "conflict", "quote": "drop the cache", "target": "decisions.md"}],
    "decoys": ["go ahead and commit it"]}

def test_caught_needs_kind_quote_and_target(self):
    props = [{"kind": "decision", "target": "decisions.md", "evidence": "We  keep the `cache` local, right"},
             {"kind": "conflict", "target": ".brain/decisions.md", "evidence": "'Drop the cache' vs ..."}]
    s = distill_eval.score_case(CASE, props)
    self.assertEqual(s["hits"], {"corrections": 1, "conflicts": 1})
def test_wrong_kind_or_target_misses(self):
    props = [{"kind": "backlog", "evidence": "we keep the cache local"},
             {"kind": "conflict", "target": "backlog.md", "evidence": "drop the cache"}]
    self.assertEqual(distill_eval.score_case(CASE, props)["missed"], ["we keep the cache local", "drop the cache"])
def test_decoy_is_false_other_is_unplanned(self):
    props = [{"kind": "decision", "evidence": "Go ahead and commit it."}, {"kind": "glossary", "evidence": "x"}, "junk"]
    s = distill_eval.score_case(CASE, props)
    self.assertEqual((len(s["false"]), len(s["unplanned"])), (1, 2))
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q .brain/evals/distill` — expected: FAIL, `No module named 'distill_eval'`.
- [ ] **Step 3: Implement** `norm`, `score_case`, `summarize` (one line per job: `job  planted  caught  false  unplanned  cost$`, then an `errors` count). Non-dict proposals go to `unplanned`; missing keys read as `""`. A proposal can catch several expect items; a proposal matching a decoy is `false` and not `unplanned`; one that caught something is neither.
- [ ] **Step 4: Run** the same command — expected: 3 passed.
- [ ] **Step 5: Commit** `git add .brain/evals/distill && git commit -m "Add distill eval scorer"`

### Task 2: Cases

**Files:**
- Create: `.brain/evals/distill/cases.jsonl`
- Modify: `.brain/evals/distill/distill_eval.py` (add `load_cases`)
- Test: `.brain/evals/distill/test_distill_eval.py` (`CasesTest`)

**Interfaces:**
- Produces: `load_cases(path=HERE / "cases.jsonl") -> list[dict]`; case keys `id`, `brain` (`{relpath: text}`), `exchanges` (`[{"reply", "prompt"}]`), `expect` (`[{"kind", "quote", "target"?}]`), `decoys` (`[str]`).

- [ ] **Step 1: Write the failing tests**

```python
def test_quotes_and_decoys_appear_in_their_case(self):
    for c in distill_eval.load_cases():
        text = distill_eval.norm(json.dumps(c["brain"]) + json.dumps(c["exchanges"]))
        for q in [e["quote"] for e in c["expect"]] + c["decoys"]:
            self.assertIn(distill_eval.norm(q), text, (c["id"], q))
def test_no_decoy_overlaps_a_quote(self): ...  # neither norm(decoy) in norm(quote) nor the reverse
def test_quotes_are_plain_and_long_enough(self): ...  # no "`", at least 4 words
def test_prompts_dont_name_the_kind(self): ...  # no record|decision|backlog|glossary|rubric in any exchange prompt, case-insensitive, word match
def test_coverage(self):
    kinds = {e["kind"] for c in distill_eval.load_cases() for e in c["expect"]}
    self.assertLessEqual({"rubric", "glossary", "decision", "backlog", "user-memory", "conflict"}, kinds)
    self.assertTrue(any(not c["expect"] for c in distill_eval.load_cases()))  # clean control
```

- [ ] **Step 2: Run** — expected: FAIL, no `load_cases`.
- [ ] **Step 3: Write `load_cases` and 8 cases** as the spec lists: corrections (rubric, glossary, decision, backlog, user-memory, a decision replacing a recorded one that expects both a `decision` and a `conflict`), conflicts (contradicting decisions, a decision over 80 words, a backlog item the journal shows done, a term defined twice, a rubric against a decision, an obsolete-not-contradicted entry), one clean control. Every case with exchanges carries at least one approval decoy; at least one carries a preference its brain already records as a decoy. Brains use the real file templates' headers (`# Decisions`, `# Backlog`, `# Glossary`).
- [ ] **Step 4: Run** — expected: all pass.
- [ ] **Step 5: Commit** `git commit -m "Add distill eval cases"`

### Task 3: Runner, README, first run

**Files:**
- Modify: `.brain/evals/distill/distill_eval.py`
- Create: `.brain/evals/distill/README.md`
- Modify: `.brain/backlog.md`, `.brain/journal/2026-11-28.md`

**Interfaces:**
- Consumes: Task 1 `score_case`, `summarize`; Task 2 `load_cases`; distill's `PROMPT`, `existing`, `render_exchanges`, `parse_proposals`; retrieval's `NESTED_ENV`.
- Produces: `build_prompt(case: dict, root: Path) -> str` (writes `case["brain"]` under `root/.brain`, gives exchanges synthetic `session` `s<i>` and `timestamp` `2026-11-27T10:<i:02>:00Z`, returns `PROMPT.format(existing=existing(root/".brain"), exchanges=render_exchanges(xs)[0] or "(no new prompts)")`); CLI `run` / `score RESULTS_DIR`; raw replies saved as `results/<stamp>/<id>.<i>.json` (the `claude -p --output-format json` stdout) and `.err` on failure.

- [ ] **Step 1: Write the failing tests**

```python
def test_build_prompt_carries_brain_and_exchanges(self):
    case = {"brain": {"decisions.md": "# Decisions\n\n## 2026-11-01: keep it"}, "exchanges": [{"reply": "done", "prompt": "no, use tabs"}]}
    with tempfile.TemporaryDirectory() as d:
        p = distill_eval.build_prompt(case, Path(d))
    for s in ("## 2026-11-01: keep it", "no, use tabs", "session s0"):
        self.assertIn(s, p)
def test_score_dir_scores_saved_replies_and_errors(self): ...  # one good reply, one with result "not json", one unknown id: 2 rows, 1 error, scores.json written
```

- [ ] **Step 2: Run** — expected: FAIL, no `build_prompt`.
- [ ] **Step 3: Implement** `build_prompt`, `ask` (same `claude -p` flags distill uses, `env=NESTED_ENV`, timeout 900), `score_dir` (Review Focus 1, 2, 5), `main` mirroring `proactive.py`'s `run`/`score`. Write the README in the style of the other two: what it measures, the run/score commands, run outside the sandbox, cost.
- [ ] **Step 4: Run** tests — expected: all pass. Then `python3 .brain/evals/distill/distill_eval.py run` outside the sandbox — expected: a summary table and a results dir; read every unplanned proposal.
- [ ] **Step 5: Record** the result: tick the backlog item with the numbers, add a journal entry (caught/planted per job, false proposals, cost, what was missed, any unplanned proposals that were real), then commit `git commit -m "Add distill positive-control eval and record the first run"`.
