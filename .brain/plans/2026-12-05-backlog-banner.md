# Backlog Banner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** At session start, show the user the first three open backlog items and the total count.

**Architecture:** `brain.py context` already prints one JSON object for the SessionStart hook. It gains a top-level `systemMessage` built from the backlog lines `digest()` already parses. It reads the hook input from stdin to skip the banner on `compact`.

**Tech Stack:** Python 3 stdlib, unittest.

**Spec:** `.brain/specs/2026-12-05-backlog-banner-design.md`

## Global Constraints

- Plain Unicode, no ANSI escapes.
- Banner format, exactly: header `▌ NEXT UP · {k} of {N}`, then `▌ ● {item}` for the first item and `▌ ○ {item}` for the rest, joined by `\n`. `k = min(3, N)`.
- No banner when there are no `- [ ] ` lines.
- No banner when the hook input `source` is `compact`.
- `additionalContext` stays unchanged.

## Review Focus

- Backlog has `- [x]` lines between open ones: they never count toward k or N. Covered in Task 1's test.
- Fewer than three open items: the header shows `1 of 1`, not `3 of 1`. Covered in Task 1's test.
- Hook input on stdin is empty (manual run, old client): show the banner, don't crash. Covered by the existing `context()` helper passing no source.
- A missing `backlog.md` file: `lines()` already returns `[]`, so no banner. Covered by `test_silent_without_brain` and the empty-backlog case.

---

### Task 1: systemMessage banner

**Files:**
- Modify: `plugins/brain/skills/brain/scripts/brain.py` (`digest`, `context`)
- Test: `plugins/brain/tests/test_brain.py` (`BrainCase.context`, new `BannerTest`)

**Interfaces:**
- Produces: `banner(items: list[str]) -> str | None`, where `items` are the open backlog lines with the `- [ ] ` prefix stripped. It returns `None` for an empty list.

- [ ] **Step 1: Write the failing test.** Add `BannerTest(BrainCase)` with a helper `hook(source=None)`. The helper runs `context` with `input=json.dumps({"source": source})`, or with `""` when `source` is None, plus `BRAIN_DISTILL_CHILD="1"`. It returns the parsed JSON, or None when there is no output. Tests:
  - `test_top_three_with_count`: the backlog is `- [ ] a\n- [x] done\n- [ ] b\n- [ ] c\n- [ ] d\n`. Assert that `systemMessage == "▌ NEXT UP · 3 of 4\n▌ ● a\n▌ ○ b\n▌ ○ c"`, and that `"d"` is still in `additionalContext`.
  - `test_fewer_than_three`: the backlog is `- [ ] only\n`. Assert that `systemMessage == "▌ NEXT UP · 1 of 1\n▌ ● only"`.
  - `test_empty_backlog_no_banner`: after `init`, assert that `systemMessage` is not in the output.
  - `test_no_banner_on_compact`: with one item and `source="compact"`, assert that there is no `systemMessage` and that `additionalContext` is present.
  - `test_banner_on_startup_and_clear`: for each of `startup` and `clear`, assert that `systemMessage` is present.

  Also make `BrainCase.context()` pass `input=""` through `run()`, so that tests never block on an inherited stdin. To do that, give `run()` a keyword `input=None` that is forwarded to `subprocess.run`.

- [ ] **Step 2: Run and see it fail.** Run `cd plugins/brain && python3 -m unittest tests.test_brain -v`. Expected: the five `BannerTest` tests fail with `KeyError: 'systemMessage'` or an assertion error, and every other test passes.

- [ ] **Step 3: Implement.** Add `banner(items)` to `brain.py`. In `context()`, after the `.brain` check, read `event = json.loads(sys.stdin.read() or "{}")`. Parse the open items once. Use the same comprehension `digest()` uses; move it into a small `open_backlog(b)` that `digest()` also calls, so the parsing isn't duplicated. If `event.get("source") != "compact"` and `banner(...)` returns text, set `out["systemMessage"]`.

- [ ] **Step 4: Run and see it pass.** Run the same command. Expected: all tests pass.

- [ ] **Step 5: Live check (the spec's Unverified section).** Add three `- [ ]` lines to a scratch copy's `.brain/backlog.md`. Start `claude` in that copy from a terminal. Expected: the banner shows on four lines. Ask the session "what's in the open backlog?", which confirms that `additionalContext` still arrived. Repeat in the desktop app. If either client collapses the newlines, stop and report it, so the one-line fallback can be decided.

- [ ] **Step 6: Commit.** Run `bun run check` if it exists; otherwise the gate is the unittest run. Then run `git commit -- plugins/brain/skills/brain/scripts/brain.py plugins/brain/tests/test_brain.py .brain/specs/2026-12-05-backlog-banner-design.md .brain/plans/2026-12-05-backlog-banner.md`, after `git add` for the two new `.brain` files.
