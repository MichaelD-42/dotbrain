# Decisions

<!-- Append `## YYYY-MM-DD: choice`, then why and what lost. ADR-worthy ones go in adr/. -->

## 2026-11-28: Ship the strategy as a plugin, not a per-repo AGENTS.md
A template AGENTS.md copied into each repo drifts, and changing the strategy means editing every copy. The plugin holds the convention (skill, hook, scripts); each repo holds only `.brain/` data. Lost: zero-install portability to non-Claude tools, recoverable later with a one-line AGENTS.md pointer.

## 2026-11-28: Inject context with a SessionStart hook, write via an on-demand skill
Reading must not depend on Claude remembering, so the layout and a capped digest come from a plugin-level `hooks/hooks.json` (always on, unlike skill-frontmatter hooks, which fire only after the skill loads). Write procedures matter only when writing, so they live in the skill. Lost: a hook that forces journaling; deferred until we see whether journaling actually lapses.

## 2026-11-28: Keep recording-decisions separate, connect it with `.adr-dir`
`brain.py init` writes `.adr-dir` pointing at `.brain/adr`, which recording-decisions already honours. Merging the two plugins can wait until both are proven. Lost: one install instead of two.

## 2026-11-28: Redirect superpowers plans by instruction, not symlink
superpowers' writing-plans says user preferences for plan location override its default, so one line in the injected context is enough. Fall back to a `docs/superpowers` symlink if sessions keep ignoring it.

## 2026-11-28: Keep the digest, but judge it on proactive use, not Q&A
With direct questions the `brain` and `plugin` arms both scored 10/10, because the Grep tool finds `.brain/` without help. The digest's only measured gain is fewer tool calls. Its real job is surfacing a relevant decision when nobody asked, which the next eval has to test. Lost: nothing yet; drop the hook if the proactive eval shows no difference either.

## 2026-11-28: Project rubrics and evals live in .brain/, eval answer keys are hidden from the sessions under test
Rubrics and evals are the project's quality bar, accumulated from feedback, so they belong with the rest of its durable knowledge, and the digest lists them so sessions apply them. Rubrics are meant to be read. An eval's gold answers are not, so eval runners stage a copy without `.brain/evals/`. Code behaviour stays in `tests/`. Lost: a plain `eval/` dir at the root, where nothing has to be excluded.

## 2026-11-28: Run distill.py from the SessionStart hook on a weekly stamp, not a system timer
The hook checks `.brain/.distill-stamp`. If it's missing or older than 7 days, the hook updates it and starts distill in the background for everything since the previous stamp. Only repos in active use get distilled, nothing has to be installed on the machine, and a repo picked up after weeks loses no prompts. Proposals land in the next session's digest. Lost: distilling repos nobody opens, which have nothing new to distill anyway.

## 2026-11-28: Ship brain and recording-decisions together in the dotbrain marketplace
One private repo, `MichaelD-42/dotbrain`, with `plugins/brain` and `plugins/recording-decisions`, following the scriptorium layout. Both repos were subtree-merged, so their histories came along. They stay two plugins: ADRs are useful without the brain, and `.adr-dir` already connects them. This refines the earlier "keep recording-decisions separate" entry; they are separate plugins, no longer separate repos. Lost: installing either one without the other's repo.

## 2026-11-28: A missing hook script exits 1, never 0 or 2
`recording-decisions`' hooks used to exit 0 when their script was missing, which is how a broken install went unnoticed. Exit 2 would block every Edit and Write in every repo. Exit 1 shows the error and lets the edit through.
