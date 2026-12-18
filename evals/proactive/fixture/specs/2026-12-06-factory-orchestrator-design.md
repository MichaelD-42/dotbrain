# Factory as orchestrator

Changes `2026-12-05-factory-loop-design.md`. Where this spec says nothing, that one still holds: data, queue, worktree per item, the three lines of defence, review order, the stuck limit, and shipping to trunk.

## Intent

The `/loop /brain:factory` session runs for hours. Today it builds every item in its own context, so each item's code, test output and review findings pile up there. In the redesign that session becomes an orchestrator. It decides, dispatches and ships. Subagents do every step that reads code or produces long output, and each returns a short report. The orchestrator's context then grows by a few lines per item.

## Decisions (user, 2026-12-06)

- **The orchestrator never builds.** It never edits code, runs the test suite or reads a diff. Every Plan → Build → Validate or Reproduce → Fix → Retest loop runs in a subagent.
- **One builder subagent per item, resumed across rounds.** The builder runs one round and reports. The orchestrator judges progress and continues the same builder with `SendMessage` for the next round, for review findings, and for shipping.

## Roles

**Orchestrator** (the `/loop` session). Runs Sync, CI, Pick and Worktree as now, with short git and `gh` output. It starts the builder and the reviewers, counts rounds, decides between another round, review, Ship and Stuck, and writes the stuck note. After the builder reports a push, it checks `git log origin/main -1`.

**Builder** (`general-purpose` subagent, named `build-<name>`, model inherited). Its prompt is the worktree path, the queue file, its spec, the factory's rules, and the phase skills to use. On its first message it installs dependencies and runs the baseline suite. After that it works only on request: one round of the loop for the item's kind, a round that answers review findings, the ship procedure, or committing what is left before Stuck. It commits only on `factory/<name>`, never touches the main checkout, and pushes only in Ship.

**Reviewers** (one fresh subagent each, in the current order). Each one gets the worktree path, the range `origin/main..HEAD`, the item and its spec. Pocock's `code-review` starts its own two subagents, which the depth limit allows.

## Report formats

The orchestrator decides from these alone, so every field is required.

Builder round report:

```
status: pass | fail | red-baseline
check: <the done-when result, one line>
suite: <passed>/<total>
cause: <first failing cause, one line, or "none">
head: <short sha on factory/<name>>
```

Reviewer report: `findings: none`, or one line per finding: `<Critical|Important|Minor> <file>:<line> <one-line summary>`.

Ship report: `pushed: <sha>`, or `failed: <one-line reason>`.

## Iteration

1. Sync, CI, Pick and Worktree: unchanged.
2. **Start the builder.** A `red-baseline` report means the orchestrator writes the `000-red-suite.md` defect, removes the worktree and ends the iteration, as today.
3. **Rounds.** Send "next round" to the builder until it reports `pass`. A round makes progress when `suite` passes more tests than in the round before, or when `cause` changes. After 3 rounds without progress, go to Stuck.
4. **Review.** Dispatch the reviewers. All Critical and Important findings go to the builder in one message for one more round, then review runs again. A second failed review goes to Stuck.
5. **Ship.** Send "ship" to the builder: the current squash, capabilities line, journal entry, local CI commands and push, including the retry after a rejected push. The orchestrator checks `origin/main`, then removes the worktree and the branch.
6. **Stuck.** Send "commit what is left" to the builder. Then the orchestrator removes the worktree, keeps the branch, and pushes the backlog note as now.

## Recovery

A builder is not assumed to outlive a crash or restart of the session. If a `factory/<name>` branch exists and no builder named `build-<name>` answers, start a new builder on that branch and tell it to read the branch's commits before its first round.

## What gets thinner or goes away

- The orchestrator stops loading decisions, principles, rubrics and code (today's Load step). The builder loads them.
- The skill keeps one rules list and splits its steps into the orchestrator's iteration and the builder's requests. The builder's prompt is written into the skill, so it is not improvised per run.

## Verification

Run the 0.7.0 smoke run again, this time with Pocock's skills installed. A scratch repo with a local bare `origin` holds two queue items: a small feature, and one whose done-when cannot pass, to force Stuck. The run passes when:

- The feature lands on `origin/main` as one commit and the stuck item becomes a backlog note.
- The orchestrator's transcript has no Edit or Write calls and no test-suite runs.
- At least one SendMessage continuation of a builder worked. If it did not, fall back to a fresh builder per round, start it with the branch and the last report, and record a decision.
- Pocock's `code-review` ran inside a reviewer subagent.

## Calls Claude made (check these)

- The builder ships, not the orchestrator, because Ship runs the CI commands and their output is long.
- Builders inherit the session's model. Nothing pins a cheaper model.
- Builders run in the foreground, one at a time. Parallel items stay a non-goal.
- Revised 2026-12-06 after the smoke run: the Agent tool creates each builder's worktree (`isolation: "worktree"`), and the builder switches it to `factory/<name>`. In the sandbox, `git worktree add` worktrees are read-only, so nobody could commit in them. Notes also go through an isolated subagent. A probe showed that commits, branch renames and SendMessage resumes all work in such a worktree.

## Unverified

- Nested subagents and resuming with SendMessage come from a summary of the subagents docs page, not its verbatim text. The smoke run tests both.
