# Glossary

<!-- One `## Term` heading per entry, definition below it. Alphabetical. -->

## Brain
The `.brain/` directory in a repo: glossary, backlog, capabilities, decisions, principles, journal, queue, rubrics, evals, superpowers plans and specs, helper scripts. Committed with the code.

## Digest
The capped summary of `.brain/` that the SessionStart hook injects: principle headings, open backlog, the last two journal days' headings, recent decisions, rubrics and evals, glossary terms.

## Factory
The autonomous build mode started as `/loop /brain:factory`. Inner loop: Queue > (Plan > Build > Validate) > Review > Ship. Outer loop for defects: Queue > (Reproduce > Fix > Retest) > Review > Ship. Each bracket is a loop that exits on its last step or returns to its first. The human is on the loop, not in it.

## Queue
The `.brain/queue/` directory: refined items, one file each, that the factory builds without asking. Ideas start in `backlog.md`, and only the refine loop moves an item into the queue.
