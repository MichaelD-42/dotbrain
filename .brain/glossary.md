# Glossary

<!-- One `## Term` heading per entry, one to three sentences below it. Alphabetical. -->

## Brain
The `.brain/` directory in a repo: `decisions.md`, `glossary.md` and `journal/`, committed with the code. The `brain:brain` skill says how to write it; sessions read it by search.

## Digest
The capped summary of `.brain/` that brain 0.8.14 and earlier injected through a SessionStart hook. It is gone from the plugin and survives as the proactive eval's `digest` arm, staged from commit 315d052.

## Pointer
The four-line `## Brain` block that setup writes into a repo's CLAUDE.md: it says where memory is, how to search it, which skill writes it and to journal dead ends before finishing, and imports nothing. Also the eval arm that has it.

## Setup
The last section of the `brain:brain` skill: it makes the two brain files, `journal/` and the pointer exist, changes nothing that already holds, and asks before deleting any other file under `.brain/`.
