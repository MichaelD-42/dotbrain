# Seeded engineering principles

## Why
Every repo should start from the same engineering standard, adapted from Uncle Bob's ub-mode (MIT), and each repo should be able to edit it. Goals: `brain.py init` seeds `.brain/principles.md`; every session sees the rules from its first turn. Non-goals: installing or running crapper, dryer or mutator; checking compliance automatically. Anti-goal: repeating what ponytail and the user's CLAUDE.md already say (Laziness Protocol, Subtract Before You Add, Fix Root Causes are left out).

## Approaches
- **C, chosen: seeded `principles.md`, headings in the digest.** Per repo, editable, committed, seen every session for about 150 tokens.
- A: a seeded rubric. Rejected: most of these are ways of working, not output checks, and rubrics are only applied at the end.
- B: a separate plugin. Rejected: installed per user rather than per repo, and only seen when the skill loads (8/12 runs in the trigger eval).

## Design
`init` writes `.brain/principles.md` when it is missing, like the other seed files. It holds a `# Principles` title, a comment with the ub-mode credit and the MIT notice, then one `## <Name>: <rule in one line>` section per principle with ub-mode's bullets beneath it. There are twelve:

Foundational Thinking, Attack the Premise, Make Operations Idempotent, Test Behavior (Not Implementation), Keep Functions Simple (CRAP < 10, crapper), Remove Duplication (dryer, similarity ≥ 0.8), Mutator, Guard the Context Window, Boundary Discipline, Build the Lever, Refactoring, and Model the Domain with Type System Discipline merged in.

Test Behavior also gets TDD's line "if an honest test is impractical, don't write a bad one". The three tool sections link the tool's repo and say to use it where it's installed.

The SessionStart digest gains a "Principles (.brain/principles.md)" section listing every `## ` heading, uncapped, placed right after pending proposals. Each heading carries its rule, so it can be read on its own.

The GUIDE file list, the SKILL.md table, the README table and its credit line, and the plugin description name the file. The plugin goes to brain 0.6.0. This repo runs `init` to get its own copy.

## Left to the builder
Whether the template lives inline in `SEED` or as a file next to `brain.py`; the exact one-line rule in each heading, staying close to ub-mode's wording.
