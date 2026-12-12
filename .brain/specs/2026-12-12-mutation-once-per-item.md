# Mutation testing once per item

Asked for by the user on 2026-12-12. Brain 0.8.13.

## Why

The builder brief ran mutation testing in every round and every fix round, on the same files, which repeats the slowest check for little new information.

## Design

- The builder runs mutation testing once per item, on the files the item changed (`origin/main..HEAD`), in the first round whose suite and done-when check pass. Later rounds and fix rounds skip it and report `mutants: skipped (ran at <sha>)`.
- A surviving mutant in that run counts like a failing test, as before, so the run repeats in each next round until it leaves no survivor; only then do rounds skip it.
- Step 6 still rejects a `pass` with surviving mutants, and accepts the `skipped` form only after a report of the item showed a run with 0 surviving.
