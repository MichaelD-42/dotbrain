# Factory loop

## Intent

Claude works through a queue of agreed tasks on its own, while the user stays on the loop, not in it. The user decides what gets built: they refine rough ideas into queue items in one session. A factory session builds, checks, reviews and ships those items to trunk without asking. Skills, rules and the brain feed every step, so nothing already decided or built is decided or built again. The loops stay thin instructions rather than code, so they get better as Claude's models do.

## Loops

```
            refine session                 factory session
Backlog ──► [Refine ⟲] ──► Queue ──► [Plan → Build → Validate ⟲] ──► Review ──► Ship
   ▲                          │       defects: [Reproduce → Fix → Retest ⟲]
   └──── stuck: back to backlog with notes ◄──┘
```

A bracket is a loop: its last step is the exit check, and a failed check goes back to its first step. Review is a gate, not a loop. Ship means commit and push to trunk.

## Goals

- `refine`: the user and Claude turn a backlog idea into a queue item that the factory can build without asking.
- `factory`: one queue item per iteration, through the loop for its kind, a fresh review, then a push to `main`.
- Works with whatever skill plugins are installed (superpowers, ponytail and others), and with none.
- The user can see what shipped, what got stuck and why, without being asked anything.

## Non-goals

- More than one factory session at a time. The data shape and the worktree per item allow it later, but this design does not claim items or coordinate between sessions.
- A runner that works without an open session (cron, `claude -p` per phase).
- Pull requests. The review inside the loop replaces them. The user decided this: a PR would add a human or a second agent as a bottleneck with nothing gained.
- A spending cap beyond the stuck limit.

## Anti-goals

- The factory builds something the user never agreed to. Only `refine` writes queue items, and only together with the user.
- A loop keeps spinning and spending money. Every loop has a stuck exit.
- The factory rebuilds or re-decides what already exists. Plan searches the brain and the code first.
- A red `main` stays red. A failing CI run on `main` becomes the first defect item.

## Approaches

- **A. Two skills plus Claude Code's `/loop`** (chosen). `refine` runs interactively, and `factory` runs under self-paced `/loop`. The loops are written as instructions, and they reuse the brain, rubrics, evals and the Stop-hook journal nudge. Cost: an open session has to keep running.
- **B. A Workflow script** that runs each phase as an agent. More control, but the loops would live in JavaScript and not improve as models do, and each run needs an explicit opt-in.
- **C. A headless `factory.py`** that calls `claude -p` per item. No session needed, but each phase starts cold, the user can't watch or step in from the app, and it is the most code.

The user picked A. The skills live in the `brain` plugin: the queue sits in `.brain/`, and the digest has to know about it anyway.

## Data

- `.brain/backlog.md` stays as it is: ideas, one `- [ ] ` line each.
- `.brain/queue/<NNN>-<slug>.md` holds one refined item per file. A file per item leaves room for a spec link and an exit check, avoids merge conflicts once sessions run in parallel, and lets a later claim be a file move. The factory takes the lowest name first; the number prefix sets the order.

A queue file:

```
# <title>
kind: feature | defect
done when: <a command, or a check a reader can confirm>
spec: <path under .brain/specs/, or "none" for a small item>

<goal and constraints in a few lines; notes from earlier stuck rounds are appended here>
```

- `init` creates `.brain/queue/`. The SessionStart guide names `queue/`, and the brain skill's table gets a row for it.

## Three lines of defence

The user chose this layering:

1. **Test suite.** It runs inside the loop: Validate and Retest pass only when the item's "done when" check and the repo's whole test suite pass. The factory finds how to run the suite where the repo says so (CLAUDE.md, README, or the CI config), and does not ask.
2. **Review.** A fresh subagent checks what the tests can't.
3. **CI.** Before the push, the factory runs locally the commands the repo's CI config runs (lint, type checks, build, tests). It runs those commands itself rather than a CI emulator. The remote CI run after the push then only confirms the result. A red remote run on `main` becomes the first defect item, which catches what differs between the local machine and CI.

So no separate gate file exists. A suite run the factory gets wrong is caught by review and by CI.

## Worktree per item

Each item is built in its own git worktree, on a local branch `factory/<NNN>-<slug>` cut from `origin/main`. The user chose this. Commits inside the worktree are free, so installed skills that commit after each task keep working. The main checkout never switches branch, so a refine session working there never sees half-done work. It is also the shape parallel factory sessions will need later.

- **Ship:** squash the branch into one commit on top of the current `origin/main`, then push it to `main` from the worktree. Remove the worktree; the branch is no longer needed.
- **Stuck:** commit whatever is left on the branch, then remove the worktree (it is clean, so no `--force`). Keep the branch, and name it in the backlog line so the user can inspect it.
- Pushing the branch itself is never allowed; only the squashed commit reaches `origin`, as `main`.

## Permissions

The user starts the factory session in auto mode, so the classifier decides each step. The plugin grants no permissions itself. The skill says so at the top, and also that a permission prompt halts the loop until the user answers it.

## Refine (skill `refine`, interactive)

1. The user names a backlog line, or Claude proposes the top one.
2. Clarify it with the user, using an installed brainstorming skill if there is one, until "done when" is concrete. For anything with a design choice, write a spec in `.brain/specs/`.
3. Write the queue file, delete the backlog line, and commit and push those paths at once. The factory picks items up by fetching from `origin`, and quick commits keep the two sessions out of each other's way in a shared checkout.

The user approves each queue item here. This is where the human approval that superpowers' brainstorming requires takes place.

## Factory (skill `factory`, run as `/loop /brain:factory`)

Each iteration does one item:

1. **Sync.** Fetch `origin/main`. If the latest CI run on `main` failed and no defect item already covers it, write one at the front of the queue (`000-…`).
2. **Pick.** Take the lowest-named queue file and create its worktree. If the queue is empty, end the iteration and wait about 30 minutes before the next one.
3. **Load.** Read the item, its spec, the decisions and principles, and the rubrics that apply. Search the brain and the code for anything that already does part of the job.
4. **Loop by kind.**
   - feature: [Plan → Build → Validate]. Validate passes when the item's "done when" check and the whole test suite pass.
   - defect: [Reproduce → Fix → Retest]. Reproduce means a test that fails because of the defect. Retest passes when that test and the whole suite pass.
   - For each phase, use an installed skill that covers it (planning, test-first, debugging) if there is one; otherwise do it directly. The queue item counts as the approved design, so a skill's own step asking the user to approve a design or plan is answered by the item and does not stop the loop.
   - If the suite is already red on a fresh worktree, before the item changes anything, set the item aside and put a defect item for the red suite at the front of the queue.
5. **Stuck.** After 3 rounds of a loop without progress, take the worktree's stuck path (see Worktree per item). In the main checkout, append a backlog line `- [ ] <title> (stuck: <why>; branch factory/<NNN>-<slug>)`, delete the queue file, and commit and push those two paths. Only that note reaches trunk, never the failed work.
6. **Review.** The user set an escalation order. Each reviewer runs in a fresh subagent, against the change, the item, its spec, the rubrics and the principles:
   1. Pocock's `code-review`.
   2. ponytail's `ponytail-review`, always, even when the first found problems.
   3. Claude Code's built-in `code-review`, only when the first two had no findings, as the last check before shipping.

   A reviewer that isn't installed is skipped. Critical or Important findings from any reviewer send the item back into its loop for one more round, with all findings at once. If review fails again, take the stuck path.
7. **Ship.** With the local CI commands passing on the squashed commit: include the queue file's deletion and, for a feature, a `capabilities.md` line. Then push to `origin main` as the worktree section describes. If the push is rejected, fetch, put the commit on top of the new `origin/main`, rerun the suite and push again. The Stop hook's journal nudge covers the journal.

## Shipping rules the factory follows

These are written into the skill, generic for any repo:

- Name the paths on every commit in the main checkout, and never stage everything there.
- The suite's exit status decides the push; chain them so a red suite stops it.
- Never skip hooks, never force-push, never rewrite history on `main`.
- Commit only what the current item changed; leave other sessions' files alone.

## Skill plugins

The factory names phases by intent and uses whatever skill covers a phase. Matt Pocock's skills (`mattpocock/skills`) fit it well. Their model-invoked skills are separate disciplines, not one chain: `tdd` for Build, `diagnosing-bugs` for Reproduce, and `code-review` (standards and spec) as the first reviewer. Three skills are named `code-review` or similar (Pocock's, Claude Code's built-in, ponytail's `ponytail-review`), so the factory names each reviewer with its plugin prefix. superpowers fits too, but its skills chain into each other and include approval steps, which the factory has to answer with the queue item.

One overlap to settle when Pocock's skills are installed: `grill-with-docs` and `domain-modeling` write their own `GLOSSARY.md` and ADRs, while the brain keeps `glossary.md` and `decisions.md`. Two places for the same knowledge is what the brain exists to prevent. Point those skills at `.brain/` during their setup if they allow it, or don't use those two in a brain repo. Their tracker label `ready-for-agent` is a second queue; the factory reads only `.brain/queue/`.

## Calls Claude made (check these)

- Paid or credentialed checks, such as this repo's evals, are not part of the suite run. The review may recommend running one, and the stuck note says so.
- Each item lands on `main` as one squashed commit, so every commit on trunk passed the suite.
- A CI defect item names the failing run and its first failing job, with `done when: the CI run on main passes`.
- The stuck limit is 3 rounds without progress.

## User on the loop

The user can see the journal, `capabilities.md`, the backlog's stuck lines and `git log`. They steer by refining, reordering or deleting queue files, and they stop the factory by ending the `/loop`. The factory asks them nothing.

## Left to the builder

- The exact wording of both skills, and which existing skills each phase names as examples.
- How "progress" is judged for the stuck limit, for example whether the failing test count went down.
- How CI status is read (`gh run list` on `main`), and what to do when `gh` is not available. The likely answer is to skip that check.
- How a self-paced `/loop` waits on an empty queue.
- Where worktrees live, and installing their dependencies before the first test run.
- Checking that `/loop` accepts the plugin skill as `/brain:factory`.
