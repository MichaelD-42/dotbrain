# The factory loop

The factory lets Claude work through agreed tasks on its own while you stay on the loop, not in it. You decide what gets built and in what order. Claude builds, checks, reviews and ships to trunk, and asks you nothing. The brain (`.brain/`) feeds every step, so nothing already decided or built gets decided or built twice.

## The loops

```
            refine session                 factory session
Backlog ──► [Refine ⟲] ──► Queue ──► [Plan → Build → Validate ⟲] ──► Review ──► Ship
   ▲                          │       defects: [Reproduce → Fix → Retest ⟲]
   └──── stuck: back to backlog with notes ◄──┘
```

A bracket is a loop, not a sequence. Its last step is the exit check. A failed check goes back to the loop's first step, and only a passing one leaves the loop.

| Loop | Runs | Exits when |
|---|---|---|
| Refine | with you, in its own session | you agree the item's goal, its "done when" check and its test boundaries |
| Plan → Build → Validate | per feature item | the item's "done when" check and the whole test suite pass |
| Reproduce → Fix → Retest | per defect item | the test that reproduced the defect and the whole suite pass |

Every loop has a second exit: **stuck**. After 3 rounds without progress, or a second failed review, the item goes back to the backlog with a note saying why. That keeps a loop from spinning and spending money. A round makes progress when more of the checks pass, or the failure moves to a new cause.

The loops are written as instructions, not code. They get better as Claude's models get better, and they use whatever skill plugins you have installed for each phase.

## Who does what

The factory session is an orchestrator. It never edits code, runs the tests or reads a diff, so its context stays small over hours of iterations. It picks the item, creates the worktree, counts rounds, has the change reviewed and confirms that the push landed. One builder subagent per item does the work: the baseline test run, each round of the loop, the fixes for review findings, and the ship. The orchestrator resumes the same builder for every request, so what it learned in one round carries into the next. Each reviewer is a fresh subagent. Builders and reviewers answer with a few fixed lines (status, check result, suite count, cause), and the orchestrator decides from those alone.

## Backlog and queue

- `.brain/backlog.md` holds ideas, one `- [ ]` line each. Anyone can add to it.
- `.brain/queue/<NNN>-<slug>.md` holds items you agreed in a refine session, one file each. The factory takes the lowest name first, so the number sets the order. `000-` is for defects that block everything else.

```
# Add subtraction
kind: feature
done when: python3 -m unittest passes, including a test for sub(5, 3) == 2
spec: none

Add `sub(a, b)` to `calc.py`, returning a minus b.
Tests: one test in `test_calc.py` through the public function `sub`.
Tunable: none
```

A `Tunable:` line gives a number the builder may tune, with its range and the bar it is tuned against, such as `toy interval 2.5–3.5 s; at most 6 of 20 nights asleep when the toy is always taken`. Any other change to what the item states stops the item for your approval.

Only refine writes queue files, and only with you. That makes the queue item the approved design: when an installed skill asks for approval of a design or a plan, the item is the answer and the loop doesn't stop.

## Three lines of defence

1. **The test suite**, inside the loop. An item can't leave its loop while the suite is red.
2. **Review**, after the loop. The first pass runs these reviewers in order, each in a fresh subagent:
   1. Pocock's `code-review` (standards and spec).
   2. Claude Code's built-in `code-review`.
   3. ponytail's `ponytail-review`, always last.

   A reviewer that isn't installed is skipped. Minor findings are optional and never block. Critical or Important findings go to the builder once, all at once. A fix check follows: the reviewers that raised them, then ponytail, look only at the fix and whether it answers those findings. If the fix check still finds anything Critical or Important, the item is set aside as stuck. A builder that would have to depart from the item or its spec stops before review and reports `needs-approval`, which also sets the item aside for you.
3. **CI.** Before the push, the factory runs the commands your CI config runs. After the push, the remote CI run confirms. A red run on `main` becomes the first defect item in the queue.

There are no pull requests. The review inside the loop does that job, and a PR would only add a wait for a human or another agent.

## Worktrees and shipping

Each item is built in its own git worktree, on a local branch `factory/<NNN>-<slug>` cut from `origin/main`. The Agent tool creates the worktree for the builder (`isolation: "worktree"`, under `.claude/worktrees/`), because Claude Code's sandbox lets a session write only to worktrees it created itself. The main checkout is never touched, so a refine session can work there at the same time.

- **Ship:** the branch becomes one commit on top of `origin/main`. It includes the deleted queue file, a `capabilities.md` line for a feature, and a journal entry. The factory runs your CI commands, then pushes to `main`. A rejected push means a rebase, a rerun and a new push, never a force-push.
- **Stuck:** the branch stays for you to inspect. Only the note (a backlog line naming the branch, plus a journal line) reaches `main`.

Each item lands on `main` as a single commit that passed the suite, so `main` stays shippable.

## Running it

1. Set up the brain in the repo (ask Claude to, or run `brain.py init`).
2. In one session, run `/brain:refine` and work through backlog items with Claude until a few are queued.
3. In another session, in **auto mode**, run `/loop /brain:factory`. The plugin grants no permissions, and a permission prompt pauses the loop until you answer it.

## Staying on the loop

You never get asked, but you can always see and steer:

- **See:** `git log` on `main`, today's journal, `capabilities.md`, and stuck lines in the backlog. Each item's journal entry ends with a `factory:` line counting its rounds and fix rounds. To compare loops, run `python3 <plugin>/skills/factory/scripts/factory_runs.py ~/.claude/projects/<project dir> --since <date>`: it lists each subagent's skills, how many source edits followed a red test run, each reviewer's findings by severity, and tokens per role.
- **Steer:** reorder, edit or delete queue files in a refine session. The factory reads the queue fresh from `origin` each iteration.
- **Stop:** end the `/loop`.

## Scope

- One factory session at a time. The file-per-item queue and the worktree per item are the shapes parallel sessions will need, but claiming items between sessions isn't built yet.
- An open session has to stay running. There is no cron runner.
- Paid checks, such as evals that start model sessions, are not part of the suite run.
