---
name: setup
description: Use when the user wants to prepare a repo for dotbrain - a new repo, one adopting it, or one whose .brain/ is behind the current conventions
disable-model-invocation: true
---

# Setup

Setup prepares this repo for dotbrain in one pass the user can rerun at any time. A rerun changes only what is missing or out of date, and keeps everything the repo wrote itself. Run it from the repo root, phase by phase; each phase ends on a condition you can check.

`${CLAUDE_SKILL_DIR}/../brain` is the brain skill's folder, which holds `scripts/brain.py` and `templates/`. Write every `.brain/` entry through the brain skill (invoke `brain:brain` with the Skill tool once, before the first write), in its formats.

Before phase 1, save the output of `git status --porcelain -uall`: phase 7 commits only paths that are not in it.

1. **Init.** Run `python3 ${CLAUDE_SKILL_DIR}/../brain/scripts/brain.py init`. It creates what `.brain/` lacks and writes the tracker mapping: `docs/agents/issue-tracker.md`, `docs/agents/triage-labels.md`, `docs/agents/domain.md`, and a marked `## Agent skills` block in `CLAUDE.md`, else `AGENTS.md`, else a new `CLAUDE.md`. Keep every `left ...` line it prints for phase 3. Done when it exits 0 and `.brain/glossary.md` exists.

2. **Interview.** If `.brain/glossary.md` and `.brain/decisions.md` hold no `## ` entry, run it. Otherwise ask the user whether to run it, and skip it unless they accept. Invoke `mattpocock-skills:grilling` and `mattpocock-skills:domain-modeling` with the Skill tool; when either is not in your skill listing, run the interview without it and name the `mattpocock-skills` plugin as missing in the report. Then ask about the project's purpose, its users and domain terms, the choices already made and what each cost, the quality bar for its outputs, and deferred work. Write each answer the moment the user settles it:
   - a term to `glossary.md`; a choice to `decisions.md`, with `Lost:`; a quality bar to `rubrics/`; deferred work to `backlog.md`; a tool or standard to your notes for phase 4;
   - a short `## Project` paragraph in the instructions file phase 1 used, when that file has none.

   Write to no other brain file. Done when the user ends the interview or declined it, and every settled answer is in its file.

3. **Tracker mapping.** The mapping points Pocock's skills at `.brain/`: backlog lines and queue files are the tracker, the five triage roles are their states, and the domain docs are single-context (`.brain/glossary.md`, `.brain/decisions.md`). Setup answers Pocock's setup questions this way itself; `/setup-matt-pocock-skills` is not part of setup. For each `left` line from phase 1 that names a mapping file or the `## Agent skills` block, show the diff against its template (`${CLAUDE_SKILL_DIR}/../brain/templates/docs/agents/<file>`, or `${CLAUDE_SKILL_DIR}/../brain/templates/agent-skills.md` for the block) and ask the user whether to replace it. For a block, the question also shows the exact lines that would be deleted: from its `<!-- brain:setup` line, or from `## Agent skills` when it has no marker, through `<!-- brain:setup end -->`, or, when that end line is missing, up to the first line after `## Agent skills` that starts with `## `, or the end of the file. On yes, delete that file or those lines, and rerun `brain.py init`, which writes the template with a fresh marker. Done when every such file or block has been replaced or kept on the user's answer, and init prints no `left` line for a file the user chose to replace.

4. **Principles.** Read `.brain/principles.md` and the repo's languages, build files and tools. Propose edits that fit this repo, one at a time: a rule names the repo's own tool (in a TypeScript repo, Mutator names Stryker), and a rule whose tool is unavailable here is cut. Add the tools and standards noted in phase 2. Apply an edit only when the user approves it; leave the plugin's seed `${CLAUDE_SKILL_DIR}/../brain/scripts/principles.md` as it is. Done when every proposed edit is applied or declined.

5. **Prerequisites.** Run `python3 ${CLAUDE_SKILL_DIR}/../brain/scripts/brain.py doctor` and show its output. Keep each `missing` line, with its fix, for the report. Done when doctor has exited 0 and its lines are shown.

6. **First distill.** Run `python3 ${CLAUDE_SKILL_DIR}/../brain/scripts/brain.py distill` outside the sandbox (`dangerouslyDisableSandbox: true`), because distill's nested `claude` needs credentials. Unless `.brain/.distill-setup` exists, it starts `distill.py` in the background through the SessionStart hook's `maybe_distill`, in its own session, with `--since` 30 days back (or earlier, when a failed run still owes prompts from before that), even when the hook's weekly stamp is fresh, and writes that marker once the run has started; it rewrites `.brain/.distill-stamp`, and a failed run records there where to resume. When the marker exists, a setup run already started one, and it starts nothing. Done when it printed `distill started` or `distill not started`, and `.brain/.distill-setup` and `.brain/.distill-stamp` exist.

7. **Commit.** If the repo is a git repository, make one local commit of the files setup created or changed: the paths in `git status --porcelain -uall` now that were not in the list saved before phase 1. `git add` each new file by name, then `git commit -m "Set up dotbrain" -- <paths>`. Push nothing. Done when `git status --porcelain -uall` lists none of those paths.

8. **Report.** Tell the user, in a few lines: what setup wrote or changed, each file it kept on their answer, each `missing` prerequisite with its fix, and that distill's proposals file will appear in a later session's digest for review. If `/brain:adapt` is in your skill listing, offer it. Done when the report is given.
