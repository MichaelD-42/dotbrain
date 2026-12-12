# The glossary defines the factory's seven working terms
kind: feature
done when: .brain/glossary.md has the seven headings below, with exactly the text below, and all its `## ` headings are in alphabetical order
spec: none

Insert these entries, alphabetically among the existing ones. The text is agreed; copy it as written.

## Builder
The subagent the orchestrator starts for one queue item, in its own worktree on the branch `factory/<name>`. It runs the baseline, every round, the fixes for review findings and the ship, and answers each request with a fixed-line report.

## Fix check
The second review pass, after the builder answers first-pass Critical or Important findings. The reviewers that raised them, then ponytail, review only the fix against those findings; a Critical or Important finding left sends the item to stuck.

## Note procedure
How the factory puts a queue, backlog or journal change that carries no code onto `main`: a fresh subagent in its own worktree makes exactly the named edits, commits them by name and pushes.

## Orchestrator
The factory session itself. It picks items, starts and resumes subagents, counts rounds and decides from their reports alone; it never edits code, runs the tests or reads a diff.

## Round
One pass of an item's loop by the builder, ending in a round report: Plan > Build > Validate for a feature, Reproduce > Fix > Retest for a defect. A round makes progress when the suite passes more tests or the failing cause changes.

## Stuck
The factory's exit for an item it cannot finish: three rounds without progress, a fix check that still finds Critical or Important issues, a reviewer that fails twice, or `needs-approval`. The queue file is deleted, and a backlog line names the why and the kept branch.

## Tunable
A line in a queue item naming a number the builder may set inside an agreed range, against a stated bar. A value outside the range, or any other change to what the item states, needs the user's approval.

No plugin version bump: only .brain/ changes.
Tests: none; the done-when is checked by reading the file.
Tunable: none
