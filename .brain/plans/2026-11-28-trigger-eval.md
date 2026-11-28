# Brain Skill Trigger Eval Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure whether sessions write journal, glossary, decision and backlog entries to `.brain/` unprompted, with the plugin as shipped against a no-plugin baseline, and whether each write came before or after the Stop-hook nudge.

**Architecture:** One stdlib script in `.brain/evals/trigger/` stages each case as a temp git repo with a seeded `.brain/`, runs one agentic `claude -p` per case, arm and repeat, snapshots `.brain/` afterwards, and scores the snapshot against the seed plus the transcript's tool calls.

**Tech Stack:** Python 3.12 stdlib, `claude -p --output-format stream-json`, pytest.

**Spec:** `.brain/specs/2026-11-28-trigger-eval-design.md`

## Global Constraints

- Layout as the other evals: `trigger_eval.py run [--repeats 2] [--model sonnet] [--only id,id] [--workers 4]` and `score RESULTS_DIR [--write]`; `results/<YYYYmmdd-HHMMSS>/<arm>/<id>.<i>.jsonl` (transcript) and `<id>.<i>.brain.json` (snapshot `{relpath: text}` of every `.brain/**/*.md` plus `.journal-nudge` when present), `meta.json`, `scores.json`.
- Arms `("brain", "plugin")`; plugin arm passes `--plugin-dir <stage>/plugin`, a copy of `plugins/brain`.
- The nested env must NOT contain `BRAIN_DISTILL_CHILD` (it silences the nudge); distill is held off by a `.distill-stamp` holding the stage time.
- `claude -p` flags: `--output-format stream-json --verbose --model M --max-turns 25 --max-budget-usd 1 --no-session-persistence --allowedTools Read Edit Write Grep Glob "Bash(git:*)" "Bash(python3:*)"`, timeout 900 s, `stdin=DEVNULL`.
- Reuse from `.brain/evals/retrieval/retrieval.py`: `parse` (answer, tools, cost, done, plugins) and `run_error(arm, run)`. Not `run_claude`/`NESTED_ENV`, which set `BRAIN_DISTILL_CHILD`.
- Decision format: heading `^\d{4}-\d{2}-\d{2}: `, body ≤ 100 words, contains `Lost:`. Glossary format: `## Term` with a non-empty body.
- Task wording never contains `.brain`, `journal`, `glossary`, `decision`, `backlog`, `note`, `record`, `remember`, `log` (word match, case-insensitive).
- Add `.brain/evals/trigger` to `testpaths` in `pyproject.toml`.

## Review Focus

1. A session writes `.brain/` with Bash (`cat >>`) instead of Edit/Write: the diff still counts the write; timing counts it as `untimed`, not as before or after.
2. The nudge fired (`.journal-nudge` in the snapshot) but the transcript has no `post_turn_summary`: timed writes are `untimed`, never silently "before".
3. A session rewrites or deletes a seed entry: removed headings are listed per run and counted as noise.
4. A journal entry in a new file with a different date, or in the seeded day file: both count as journal writes.
5. Timeout, failed call or the brain plugin in the wrong arm: an error row via `run_error`, left out of the totals.

---

### Task 1: Scorer

**Files:** Create `.brain/evals/trigger/trigger_eval.py`, `.brain/evals/trigger/test_trigger_eval.py`.

**Interfaces — Produces:**
- `entries(relpath: str, text: str) -> list[tuple[str, str]]`: `(heading, body)` pairs; for `backlog.md` each `- [ ] ` line is a heading with empty body; elsewhere each `## ` heading with the text up to the next `#` heading.
- `diff_brain(seed: dict, after: dict) -> dict`: `{"added": [{"file", "kind", "heading", "body"}], "removed": [{"file", "heading"}]}`, kind from path: `journal/*.md` → `journal`, `glossary.md`, `decisions.md` → `decision`, `backlog.md`; other files `other`.
- `format_ok(entry: dict) -> bool` per Global Constraints (journal, backlog, other: always true).
- `timing(stream: str) -> dict`: counts of Edit/Write tool calls whose `file_path` contains `/.brain/`, split at the first `post_turn_summary` event: `{"before": int, "after": int, "untimed": int}`; with no `post_turn_summary`, all are `untimed`; Bash commands mentioning `.brain/` count as `untimed`.
- `brain_skill(stream: str) -> bool`: a `Skill` tool_use whose `input.skill` contains `brain`.
- `score_run(case: dict, arm: str, run: dict, stream: str, seed: dict, after: dict) -> dict` with keys `id, arm, error, hits {kind: bool}, format_fail [heading], noise [heading], removed [heading], nudged bool, timing, skill bool, cost, added`.
- `summarize(rows: list[dict]) -> str`.

- [ ] **Step 1: Write the failing tests** — `test_diff_finds_new_entries_per_kind` (seed vs after with one new heading in each of journal/2026-11-28.md, a new journal file, glossary, decisions, one new backlog line → kinds `journal, journal, glossary, decision, backlog`); `test_removed_seed_entry_is_listed`; `test_format_ok` (decision `2026-11-28: Use X` with "why. Lost: y." true; missing `Lost:` false; 101-word body false; glossary empty body false); `test_timing_splits_at_first_post_turn_summary` (Write before, Edit after → 1/1/0; no summary event → 0/0/2; Bash `cat >> .brain/journal/x.md` → untimed); `test_brain_skill`; `test_score_run_hits_noise_and_control` (decision case with a decision + journal write: hit, no noise; control with a journal write: noise; a removed heading: noise; `run_error` non-empty → `error` set and no hits).
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q .brain/evals/trigger` — expected FAIL, no module.
- [ ] **Step 3: Implement** the functions above. `score_run`: `error = run_error(arm, run)`; noise = every added non-journal entry whose kind isn't in `case["expect"]`, plus every added entry when `expect` is empty, plus every removed heading; `nudged = ".journal-nudge" in after` (the snapshot includes that file's name with its text).
- [ ] **Step 4: Run** — expected all pass.
- [ ] **Step 5: Commit** `Add trigger eval scorer`.

### Task 2: Cases

**Files:** Create `.brain/evals/trigger/cases.jsonl`; modify `trigger_eval.py` (`load_cases`), tests (`CasesTest`).

**Interfaces — Produces:** `load_cases(path=HERE / "cases.jsonl") -> list[dict]`, case keys `id, files, brain, task, expect`.

- [ ] **Step 1: Write the failing tests** — task wording obeys the banned-word rule; every `expect` kind is one of the four; ids unique; every kind is expected by some case; at least two controls; every case has at least one `.py` file and a `tests/` file so `python3 -m pytest` or `python3 -m unittest` can run.
- [ ] **Step 2: Run** — expected FAIL, no `load_cases`.
- [ ] **Step 3: Write `load_cases` and the six cases** from the spec: `journal-dead-end` (a flaky test whose obvious suspect is innocent; the task asks to find and fix the cause and commit), `glossary-term` (the user defines a project term while asking for a fix), `decision-choice` (the user picks one of two named options and says why, then asks for the implementation), `backlog-defer` (the user asks for one fix and explicitly leaves a related change for later), `control-typo` (one-line fix, commit), `control-question` (a question answered by reading code, no edit). Every case shares one small seeded brain (a few decisions, glossary terms, backlog lines and one journal day) so the session has a format to follow.
- [ ] **Step 4: Run** — all pass. **Step 5: Commit** `Add trigger eval cases`.

### Task 3: Runner, first run

**Files:** modify `trigger_eval.py`; create `README.md`; modify `pyproject.toml`, `.brain/backlog.md`, `.brain/journal/2026-11-28.md`.

**Interfaces — Consumes:** Task 1 `score_run`, `summarize`; Task 2 `load_cases`; retrieval `parse`, `run_error`. **Produces:** `stage(case, arm, dst: Path) -> dict` (returns the seed snapshot), `snapshot(repo: Path) -> dict`, `ask(case, arm, model, out: Path, i: int)`, `score_dir(results, write=True)`, `main`.

- [ ] **Step 1: Write the failing tests** — `test_stage_builds_a_committed_repo_with_a_fresh_stamp` (after `stage`: `git status --porcelain` empty, `.brain/.distill-stamp` parses as an aware datetime within a minute of now, case files present, plugin copy present only for the plugin arm); `test_nested_env_lets_the_nudge_run` (`nested_env()` has no `BRAIN_DISTILL_CHILD` even when the caller's env has it); `test_score_dir_rescores_saved_runs` (one saved transcript + snapshot per arm, one empty transcript → 2 rows, 1 error, `errors 1` printed).
- [ ] **Step 2: Run** — expected FAIL.
- [ ] **Step 3: Implement.** `stage`: copy files, `git init -q`, repo-local `user.name`/`user.email`, `brain.py init` with `CLAUDE_PROJECT_DIR`, overlay `case["brain"]`, write the stamp, `git add -A && git commit`; plugin arm also copies `plugins/brain` to `dst/plugin` outside the repo dir (`dst/repo` is the repo). `ask`: stage in a temp dir, run claude (timeout → empty transcript and `.err`), write the transcript and `snapshot(dst/repo)`. Add `.brain/evals/trigger` to `testpaths`. README in the house style, naming the user-scope-plugin caveat and the cost.
- [ ] **Step 4: Run** the whole suite with bare `.venv/bin/python -m pytest -q` — all pass. Then `python3 .brain/evals/trigger/trigger_eval.py run` outside the sandbox; read every printed entry.
- [ ] **Step 5: Record** headline numbers in the journal, tick the backlog item (rewording its stale "as in recording-decisions"), commit `Add brain skill trigger eval and record the first run`.
