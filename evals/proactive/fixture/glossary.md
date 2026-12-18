# Glossary

<!-- One `## Term` heading per entry, definition below it. Alphabetical. -->

## Brain
The `.brain/` directory in a repo: glossary, backlog, capabilities, decisions, principles, journal, queue, rubrics, evals, plans and specs, helper scripts. Committed with the code.

## Builder
The subagent the orchestrator starts for one queue item, in its own worktree on the branch `factory/<name>`. It runs the baseline, every round, the fixes for review findings and the ship, and answers each request with a fixed-line report.

## Digest
The capped summary of `.brain/` that the SessionStart hook injects: principle headings, open backlog, the last two journal days' headings, recent decisions, rubrics and evals, glossary terms.

## Factory
The autonomous build mode started as `/loop /brain:factory`. Inner loop: Queue > (Plan > Build > Validate) > Review > Ship. Outer loop for defects: Queue > (Reproduce > Fix > Retest) > Review > Ship. Each bracket is a loop that exits on its last step or returns to its first. The human is on the loop, not in it.

## Fix check
The second review pass, after the builder answers first-pass Critical or Important findings. The reviewers that raised them, then ponytail, review only the fix against those findings; a Critical or Important finding left sends the item to stuck.

## Init
`brain.py init`, the scaffold step of setup: it creates the `.brain/` files and directories that are missing and writes the tracker mapping. It overwrites nothing except a mapping file or block it wrote itself and nobody has edited since.

## Note procedure
How the factory puts a queue, backlog or journal change that carries no code onto `main`: a fresh subagent in its own worktree makes exactly the named edits, commits them by name and pushes.

## Orchestrator
The factory session itself. It picks items, starts and resumes subagents, counts rounds and decides from their reports alone; it never edits code, runs the tests or reads a diff.

## Queue
The `.brain/queue/` directory: refined items, one file each, that the factory builds without asking. Ideas start in `backlog.md`, and only the refine loop moves an item into the queue.

## Round
One pass of an item's loop by the builder, ending in a round report: Plan > Build > Validate for a feature, Reproduce > Fix > Retest for a defect. A round makes progress when the suite passes more tests or the failing cause changes.

## Setup
`/brain:setup`, which the user starts to prepare a repo for dotbrain, whether new, adopting or behind the current conventions. It runs init and the steps that need the user's agreement, and running it again changes only what is missing or out of date.

## Stuck
The factory's exit for an item it cannot finish: three rounds without progress, a fix check that still finds Critical or Important issues, a reviewer that fails twice, or `needs-approval`. The queue file is deleted, and a backlog line names the why and the kept branch.

## Tracker mapping
The `docs/agents/` files and the `## Agent skills` block that tell Pocock's skills the repo's issue tracker is `.brain/`: backlog lines and queue files, triage roles as their states, single-context domain docs. Setup writes it from one template in the plugin.

## Tunable
A line in a queue item naming a number the builder may set inside an agreed range, against a stated bar. A value outside the range, or any other change to what the item states, needs the user's approval.
