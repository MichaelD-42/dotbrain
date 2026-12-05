# Backlog banner at session start

## Intent

When a session starts, show the user the first three open backlog items, so they see what is still open without opening `backlog.md`. The banner is a reminder for the user. Claude's digest does not change.

## Goals, non-goals

- Goal: the user sees at most three open items and the total count, readable at a glance, in the CLI and in the desktop app.
- Non-goal: priorities. "Top 3" means the first three `- [ ] ` lines in file order, which is newest first. To show a different item, the user moves its line up by hand.
- Anti-goal: noise. With an empty backlog, show no banner.

## Approaches

Four looks were sketched: a bordered card, a left-gutter list, a single line, and a medal podium. The user picked the gutter list. The card needs truncation to keep its right border straight. The podium depends on emoji widths, which vary between terminals. The single line is kept as the fallback (see Unverified).

## Design

`brain.py context` adds a top-level `systemMessage` to the JSON it already prints. `hookSpecificOutput.additionalContext` stays as it is. Plain Unicode, no ANSI colour, because the hooks docs say nothing about colour in `systemMessage`:

```
▌ NEXT UP · 3 of 7
▌ ● Load the plugin in a real session
▌ ○ Run retrieval eval on a 2nd repo
▌ ○ Cap the digest at 2k tokens
```

The header reads `k of N`, where `k = min(3, N)`. The first item gets `●` and the rest get `○`. Long items wrap and are not truncated.

The message starts with a newline. Claude Code puts `SessionStart:startup says:` in front of the first line (seen in CLI v2.1.336), and the newline moves the header to its own line so the gutter aligns.

Added after review: control characters in an item become spaces, empty `- [ ] ` lines are skipped, and malformed hook input or a hand run from a terminal still prints the digest and banner.

## Calls made by Claude (check these)

- The banner shows when the hook input's `source` is `startup` or `clear`, not `compact`, because compaction happens mid-work.
- One test in `plugins/brain/tests/test_brain.py` covers the banner: no banner for an empty backlog, at most three items, and the correct count.

## Unverified, check during the build

- Whether `systemMessage` keeps newlines in the CLI and in the desktop app. If either client collapses them, switch to the one-line form: `▸ next: A · B · C  (+4)`.
- Whether `systemMessage` and `additionalContext` can both be set in one SessionStart JSON. The docs neither say so nor give an example. Check that the digest still reaches Claude when the banner is added.
