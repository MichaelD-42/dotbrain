# Decisions

<!-- Append `## YYYY-MM-DD: choice`, then one paragraph of at most ~80 words: why, then `Lost:`. A decision that replaces another deletes it and says `Replaces: <old heading>`; git history keeps the old one. -->

## 2026-11-28: Ship the strategy as a plugin, not a per-repo AGENTS.md
A template AGENTS.md copied into each repo drifts, and changing the strategy means editing every copy. The plugin holds the convention; each repo holds only `.brain/` data. Lost: zero-install portability to non-Claude tools, recoverable with a one-line AGENTS.md pointer.

## 2026-11-28: Inject context with a SessionStart hook, write via an on-demand skill
Reading must not depend on Claude remembering, so an always-on plugin hook injects the layout and a capped digest. Write procedures matter only when writing, so they live in the skill. Lost: a hook that forces journaling; the later Stop-hook nudge only prompts.

## 2026-11-28: Redirect superpowers plans by instruction, not symlink
superpowers' writing-plans lets user preferences override its plan location, so one line in the injected context is enough. Lost: nothing; fall back to a `docs/superpowers` symlink if sessions ignore it.

## 2026-11-28: Keep the digest, but judge it on proactive use, not Q&A
On direct questions, sessions with and without the digest both scored 10/10, because Grep finds `.brain/` unaided; the digest only saved tool calls. Its real job is surfacing a decision nobody asked about. Lost: nothing yet; drop the hook if a proactive eval in a repo whose tasks don't name `.brain/` shows no difference.

## 2026-11-28: Project rubrics and evals live in .brain/, eval answer keys are hidden from the sessions under test
Rubrics and evals are the project's quality bar, built from feedback, so they belong with its durable knowledge and the digest lists them. Rubrics are meant to be read; gold answers are not, so eval runners stage a copy without `.brain/evals/`. Lost: a plain root `eval/` dir with nothing to exclude.

## 2026-11-28: Run distill.py from the SessionStart hook on a weekly stamp, not a system timer
Only repos in active use get distilled, nothing is installed on the machine, and a repo reopened after weeks loses no prompts because each run covers everything since the last stamp. Lost: distilling repos nobody opens, which have nothing new anyway.

## 2026-11-28: Check the brain's consistency inside the weekly distill run
Distill already sends the brain to the model weekly, so it also proposes `conflict` fixes: contradicting or obsolete decisions, done or obsolete backlog items, terms defined twice, rubrics against decisions, over-long decisions. Same trigger, same review. Lost: a deterministic linter, deferred until a malformed entry shows up.

## 2026-11-28: Delete replaced decisions instead of marking them superseded
Superseded entries still filled the digest's last five and cluttered search, and git history keeps every deleted entry. The new decision names the old heading with `Replaces:`. Lost: seeing the history without `git log -p`.

## 2026-11-28: A decision is a heading and one paragraph of at most ~80 words
The heading states the choice; the body gives why and `Lost:`. How it was built stays out, because code and git hold that. Entries had crept to 110 words of implementation detail, which the digest and every search pay for. A decision needing more is usually two. Lost: room for nuance, which belongs in the journal or a spec.

## 2026-11-28: Journal on a Stop-hook nudge per batch of new commits, not at session end
Long sessions and loops may never end, and compaction drops what wasn't written, so the Stop hook continues the turn once when commits are newer than the journal and lets Claude decide whether an entry is due. Commits mark milestones; one nudge per batch keeps it quiet. Lost: journaling uncommitted work, and one extra short turn per committing iteration in a fast loop.

## 2026-11-28: Delete done backlog items; list shipped capabilities in capabilities.md
Ticked lines piled up in the backlog and the distill prompt, and git history already keeps them. What the project can do now is worth one read, so `capabilities.md` holds a dated line per shipped capability, newest first, like a changelog. Lost: the done list in the backlog itself, and a second file the skill has to remember to write.

## 2026-12-05: The factory ships to trunk after its own review, with no pull requests
Reviews already run inside the loop (Pocock, the built-in `code-review` and ponytail), the suite and the CI commands gate the push, and a red CI run becomes a defect item. A pull request would only add a wait for a human or a second agent. Lost: a merge button per change; the user steers through the queue instead.

## 2026-12-05: Queue items are one file each, built in a worktree each
A refined item needs room for its exit check and spec link, and one file per item lets parallel factory sessions later claim work without merge conflicts. A worktree per item keeps the main checkout free for a refine session, and lets a stuck item keep its branch for inspection. Lost: a one-line queue, and a little disk space and dependency install per item.

## 2026-12-05: The factory is skills run by /loop inside the brain plugin, not a workflow script or headless runner
Loops written as skill instructions stay simple and improve as the model does, and installed plugins (Pocock, ponytail, superpowers) fill each phase. The queue lives in `.brain/`, so the skills belong in `brain`. Lost: identical steps on every run, which a workflow script gives, and running without an open session, which a headless `claude -p` runner gives.

## 2026-12-05: The user's personal rule files stay out of the plugin
They encode one person's style and name other private projects, and Claude Code already loads `~/.claude/rules/`, so a plugin copy would cost context twice and drift. They live in a private settings repo. Only generic safe-shipping rules, such as committing by path and never skipping hooks, go into the factory skill. Lost: the user's full setup on other people's machines.

## 2026-12-06: The factory session orchestrates; one resumed builder subagent per item does the work
A `/loop` session that builds every item itself fills its context with code, test output and findings over hours of running. So the orchestrator only dispatches and reads short reports, and one builder subagent per item does the building, fixing and shipping. Lost: the orchestrator seeing the code it ships; a subagent pushes to `main`.

## 2026-12-11: Factory review is Pocock, the built-in `code-review` and ponytail, and the second pass checks only the fixes
In the 0.8.3 runs six reviewers per pass cost 1.5 to 3 times as much as building, three of them found nothing the others missed, and a fresh second full pass found new issues every time, so every large feature went to Stuck. Checking only the fix lets review end. Lost: what a fresh second look would find outside the fix. Replaces: "Factory review runs every review skill, ponytail last, and Minor findings never block".

## 2026-12-12: Pocock's skills replace superpowers in refine and the factory
superpowers is disabled on the user's machine, so its references in refine, the factory builder and the session guide only reached their fallbacks. Refine sends UI questions to `prototype`, builders plan inline, and the guide still sends plans and specs to `.brain/plans/` and `.brain/specs/` by instruction, as before. Lost: superpowers' Visual Companion and written plans; re-enabling it brings them back.

## 2026-12-12: The factory is defined as an Open Factory Spec v0.1 blueprint, with our fields under x-brain
A blueprint makes the loop readable, lets the orchestrator drive it, and gives repos a place for their own stages; OFS supplies the vocabulary and the benchmark idea. Round limits, report fields and push-to-trunk, which OFS cannot express, go under `x-brain`. See `.brain/specs/2026-12-12-factory-blueprint-design.md`. Lost: running on Warp Factories, and validation against OFS's JSON Schemas.

## 2026-12-12: A repo's factory is an overlay on the plugin's default, with build, review, ship and stuck protected
An overlay declares only added stages, replaced prompts and added workers, so a plugin update reaches every repo, and a check refuses any overlay that removes a protected stage. Lost: a repo copy anyone can read whole, which drifts from the plugin like the per-repo AGENTS.md rejected on 2026-11-28.

## 2026-12-12: Factory progress shows in the brain plugin's own band, fed by a status file
The orchestrator writes a machine-local status file at each stage change and the band polls it, so any session in the repo sees the item, stage and round; git refs are the fallback. Ponytail's band belongs to another project and measures a task's cost, not a queue. Lost: a band without a protocol change; phase 1 reads git only.

## 2026-12-12: The run on the new factory version is the next factory loop, and Factory changes is its own CLAUDE.md section
The person ruled that "a loop run on the new version" means the next factory loop after the change ships, not a separate test run, and that the rule sits under its own `##` heading because it is a process rule, not a pointer to an agent skill. Lost: a dedicated trial run before the next loop picks up queued work.

## 2026-12-12: Setup writes the tracker mapping as marked files from a plugin template, not through the SessionStart hook
Codex reads files but never our hooks, and Pocock's own setup looks for the `## Agent skills` block, so injecting the mapping would leave both blind. A hash marker lets a rerun refresh unedited copies and leave edited ones for the user, which ends the drift between repos. Lost: a repo without copies of the convention, which the 2026-11-28 plugin decision preferred.

## 2026-12-12: The report-contract test waits for the blueprint's worker frontmatter instead of marking today's SKILL.md
Item 001 stuck because SKILL.md's briefs mix indented prose with report lines, so a test cannot find them without a marker. The blueprint spec already moves report fields to `x-brain.report` frontmatter, so a marker added now would be thrown away; the test and the `ready` clause join the blueprint's first item, and the 001 branch is deleted. Lost: a contract guard on the factory until that item ships.

## 2026-12-12: Mutation-test the scripts with cosmic-ray, not mutmut
mutmut 3 switches a mutant on only when the function's module name matches the file path, but the tests import `distill` from `sys.path` and run `brain.py` and `factory_runs.py` as `__main__`, so mutmut stops before running any mutant. cosmic-ray mutates the file on disk and runs the suite as a command, so subprocesses see the mutant. Not in CI: a full run takes about an hour. Lost: mutmut's speed and its in-process trampolines.

## 2026-12-12: Setup's first distill runs once per repo, guarded by its own marker rather than the hook's stamp

The SessionStart hook stamps a 7-day run in any repo whose `.brain/` exists when the session opens, so a setup run guarded by that stamp would never read days 8 to 30 in the repos setup is for. Setup's run reads from 30 days back through `maybe_distill` and is skipped only when `.brain/.distill-setup` exists. Lost: proposals for days 1 to 7 can appear twice when both runs start on the same day.

## 2026-12-12: Review sends only in-scope findings to the fix round, allows a second fix round on the fix's own lines, and resumes a stuck item at the fix check
First passes returned six to eight Important robustness findings beyond the item, and one new finding on a fix round's lines sent each item to stuck (zunft 001, vogt 002 and 003). Reviewers tag `fix` or `follow-up` and keep the skill's severity; follow-ups become backlog lines at ship. Designed in zunft's blueprint spec and ported here first, because this loop builds the successors until cutover. Lost: review findings outside the item get fixed later, not now.

## 2026-12-12: Reviewers of one pass run in parallel; the builder stays one at a time
Each reviewer already works in its own worktree on a fixed commit and reports without seeing the others, so running them one after another only added wall-clock time, and ponytail gains nothing from going last. The builder stays alone because its rounds change the commit the reviewers read. Lost: a reviewer seeing what the ones before it found. Replaces: the "ponytail last" in "The factory ships to trunk after its own review, with no pull requests".

## 2026-12-12: The builder runs mutation testing once per item, not every round
A mutation run is slow and every round and fix round repeated it on the same files, while later rounds mostly touch tests or a finding's lines. One run on `origin/main..HEAD`, once the suite and done-when check pass, keeps the guard; it reruns only until no mutant survives. Lost: mutants in code that later rounds and fix rounds change.
