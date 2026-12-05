---
name: factory
description: Use only when started as `/loop /brain:factory` - builds the next `.brain/queue/` item, reviews it and pushes it to main without asking the user
disable-model-invocation: true
---

# Factory

One iteration builds one queue item and pushes it to `main`, or sets it aside as stuck. The user is on the loop, not in it: they refined every queue item with `/brain:refine`, so the item is the approved design. Ask the user nothing. A question you would ask goes into the stuck note instead.

**Run this session in auto mode.** The plugin grants no permissions. A permission prompt halts the loop until the user answers it.

## Rules

- Work only in worktrees under `.factory/` cut from `origin/main`. Never edit, commit or switch branches in the main checkout: a refine session may be working there.
- Every change reaches `origin` as a single commit pushed to `main`. Never push a `factory/*` branch, never force-push, never skip hooks, never rewrite `main`.
- Chain checks and pushes with `&&`, so a failing check stops the push.
- Search `.brain/` before deciding anything. Write decisions to `.brain/decisions.md` and terms to `.brain/glossary.md` in the worktree, never to a second glossary or ADR folder.
- Paid or credentialed checks (evals that start model sessions) are not part of the test suite. If one covers the change, say so in the journal line.

## Iteration

Each step ends on a condition you can check.

1. **Sync.** Run `git fetch origin`. Add `.factory/` to `.git/info/exclude` if it is missing. Done when `origin/main` is current.
2. **CI.** Run `gh run list --branch main --limit 1 --json conclusion,databaseId,name,headSha`. If it failed and no queue file on `origin/main` names its run id, write a defect item `000-ci-<runid>.md` with `done when: the CI run on main passes`, naming the run and its first failing job. Push it with the note procedure below. Skip this step if `gh` is missing or the call fails. Done when no unrecorded red run is left.
3. **Pick.** List the queue with `git ls-tree --name-only origin/main .brain/queue/` and take the lowest-named `*.md`. If there is none, report "queue empty", end the iteration, and schedule the next wake-up about 30 minutes out. Done when you have an item, or have ended the iteration.
4. **Worktree.** Let `<name>` be the file name without `.md`. If the branch `factory/<name>` already exists from a crashed run, attach it with `git worktree add .factory/<name> factory/<name>`. Otherwise create it with `git worktree add .factory/<name> -b factory/<name> origin/main`. Install dependencies the way the repo's README, CLAUDE.md or CI config says. Done when the worktree exists and its dependencies are installed.
5. **Baseline.** Run the repo's test suite in the worktree, found the same way. If it fails before you change anything, push a defect item `000-red-suite.md` with the note procedure, remove the worktree, and end the iteration. The item stays queued behind the defect. Done when the suite passes on the untouched worktree.
6. **Load.** Read the item, its spec, and `.brain/decisions.md`, `principles.md`, `glossary.md` and the `rubrics/` that apply. Search the code for anything that already does part of the job. Done when you can say what exists and what the item adds.
7. **Loop by kind.** Repeat the loop until its last step passes:
   - feature: **Plan → Build → Validate.** Validate passes when the item's "done when" check and the whole suite pass.
   - defect: **Reproduce → Fix → Retest.** Reproduce means a test that fails because of the defect. Retest passes when that test and the whole suite pass.

   For each phase, use an installed skill that covers it:
   - Plan: superpowers `writing-plans`, or plan inline for a small item.
   - Build: Pocock `tdd`, or superpowers `test-driven-development`.
   - Reproduce: Pocock `diagnosing-bugs`, or superpowers `systematic-debugging`.

   The queue item counts as the approved design and the approved test boundaries for any skill that asks for approval. Commit freely on the `factory/<name>` branch.

   A round makes progress when more of the check or the suite passes than in the round before, or the failure moves to a new cause. After 3 rounds without progress, go to **Stuck**. Done when the loop's last step passes.
8. **Review.** Run the reviewers in this order. Each runs in a fresh subagent, given the worktree path, the range `origin/main..HEAD`, the item file and its spec:
   1. `mattpocock-skills:code-review`.
   2. `ponytail:ponytail-review`, always, even if the first reviewer found problems.
   3. Claude Code's built-in `code-review` at its default level, never max or ultra, and only if the first two had no findings.

   Skip a reviewer that is not installed. Critical or Important findings from any reviewer send the item back into step 7 for one more round, with all findings at once. If review fails a second time, go to **Stuck**. Done when the reviewers that ran report no Critical or Important findings.
9. **Ship.** In the worktree:
   1. `git rebase origin/main`, then `git reset --soft origin/main`, so the branch becomes one change on top of `main`.
   2. `git rm .brain/queue/<name>.md`. For a feature, add a dated line to the top of `.brain/capabilities.md`.
   3. Add a `## <title>` entry to `.brain/journal/<today>.md`: what shipped, and anything learned.
   4. Commit once, following the repo's commit-message conventions.
   5. Run the commands the repo's CI config runs, then `git push origin HEAD:main`, chained with `&&`.

   If the push is rejected, run `git fetch origin && git rebase origin/main`, rerun the CI commands, and push again. Then remove the worktree and delete the `factory/<name>` branch. Done when `git log origin/main -1` shows the commit.

## Stuck

Commit whatever is left on `factory/<name>`, then run `git worktree remove .factory/<name>`, without `--force`: the tree is clean. Keep the branch. With the note procedure, append `- [ ] <title> (stuck: <why, one line>; branch factory/<name>)` to the top of the backlog's items, delete the queue file, and add a journal line saying what was tried. Only this note reaches `main`, never the failed work. Done when the note is on `origin/main` and the next iteration can start.

## Note procedure

For queue and backlog changes that carry no code: run `git worktree add --detach .factory/note origin/main`, edit the files there, commit them by name, `git push origin HEAD:main`, then `git worktree remove .factory/note`. On a rejected push, remove the note worktree and redo the procedure from a fresh fetch. Done when the push succeeded and `.factory/note` is gone.

## Before the next iteration

Report in two or three lines what shipped or got stuck, with the commit or the branch. Then let the loop continue: soon after a ship, about 30 minutes after an empty queue.
