# Capabilities

<!-- What the project can do now, like a changelog: `- YYYY-MM-DD: capability`, newest at the top. Add a line when work ships, typically the backlog item it closes. -->

- 2026-12-12: brain 0.8.14: factory review converges: reviewers keep their review skill's severity and tag each finding `fix: <what it breaks>` or `follow-up`; only Critical or Important `fix` findings go to the builder; a fix check whose Critical or Important `fix` findings are all new and on the last fix round's lines gets one more fix round (at most two), and a repeated `fix` finding goes to stuck; Important follow-ups become backlog lines at ship; refine settles an item's open behaviour before queueing and writes `resume: <branch head>; <open findings, or none>` for a settled stuck item, which the factory resumes as one fix round plus its fix check
- 2026-12-12: brain 0.8.10: `/brain:setup` prepares a repo for dotbrain in one rerunnable pass (init, an optional interview, edited tracker files, principles fitted to the repo's tools, doctor, a first 30-day distill through `brain.py distill` guarded by `.brain/.distill-setup`, one commit, a report); the distill stamp holds UTC times, is written whole, keeps every run's owed start, and a stamp or start failure shows in the digest as a `stamp-error` line without failing the SessionStart hook
- 2026-12-12: brain 0.8.9: `brain.py init` also writes the tracker mapping for Pocock's skills (`docs/agents/` and a marked `## Agent skills` block in CLAUDE.md, else AGENTS.md) from the plugin's templates, refreshes copies nobody edited, and lists the edited, unmarked or non-UTF-8 ones it leaves; `brain.py doctor` prints ok or missing for each factory prerequisite: origin remote and origin/main ref (read locally), each workflow file, gh, `.claude/worktrees/` in `.git/info/exclude` (added if missing), and the mattpocock-skills and ponytail plugins
- 2026-12-12: `.brain/scripts/mutate.sh` mutation-tests the plugin's scripts with cosmic-ray in a throwaway copy of the tracked files (lines changed since origin/main, or `all`); it refuses an untracked or modified script and stops when the unmutated suite fails
- 2026-12-12: CLAUDE.md asks for a short spec in `.brain/specs/` before a factory protocol change, and a loop run on the new version before the next one
- 2026-12-12: The glossary defines the factory's seven working terms: Builder, Fix check, Note procedure, Orchestrator, Round, Stuck and Tunable
- 2026-12-12: `docs/factory-loop.md` explains the loop in 390 words and links to the factory skill for the steps, reports and review protocol, so a factory change edits one file
- 2026-12-12: refine sends UI questions to `mattpocock-skills:prototype`, factory builders plan inline and use only Pocock's tdd and diagnosing-bugs skills, and the session guide sends plans and specs to `.brain/plans/` and `.brain/specs/` without naming superpowers (brain 0.8.8)
- 2026-12-12: CI runs the test suite on windows-latest as well as ubuntu-latest, so a read or write that depends on the locale's encoding fails there (brain 0.8.7)
- 2026-12-11: The SessionStart digest lists the queued items' titles in the order the factory builds them; distill finds a `claude.cmd` on Windows (brain 0.8.6)
- 2026-12-11: The factory clears leftover worktrees each iteration, counts a test as red only if it also fails alone, files flakes as backlog lines, treats a surviving mutant in changed lines as a failing test, ends each item's journal entry with a `factory:` line of rounds and fix rounds, and `factory_runs.py` summarises a loop from its transcripts (brain 0.8.6)
- 2026-12-11: A factory builder commits before every report, so a crashed builder's work survives on its branch, and a queue item's `Tunable:` line lets the builder tune a number inside an agreed range without stopping for approval (brain 0.8.5)
- 2026-12-06: `/loop /brain:factory` orchestrates: a builder subagent per item builds, fixes and ships it, reviewers run as fresh subagents, and the loop session's context grows only by short reports (brain 0.8.0)
- 2026-12-05: `/brain:refine` turns backlog ideas into `.brain/queue/` items with the user, and `/loop /brain:factory` builds each item in a worktree, reviews it and pushes one commit to `main` (brain 0.7.0)
- 2026-12-05: At session start (not after compaction) the user sees the first three open backlog items and the total count, as a `systemMessage` banner
- 2026-11-29: A failed distill run resumes from the window it missed, a hand run keeps the plugin's hooks out of its nested claude, stray brackets or a `[]` in the model's prose no longer lose proposals, and `init` adds missing lines to an older `.brain/.gitignore` (brain 0.6.3)
- 2026-11-29: The test suite runs in GitHub Actions on pushes to main and on pull requests, with no LLM calls
- 2026-11-29: Distill reads capabilities.md and principles.md, and flags a principle that contradicts a decision (brain 0.6.2)
- 2026-11-29: The session-start guidance asks parallel sessions to say which files or branch they take, and to treat each other's messages as information (brain 0.6.1)
- 2026-11-29: `init` seeds `principles.md`, twelve engineering rules adapted from ub-mode, and the digest lists their headings (brain 0.6.0)
- 2026-11-28: Done backlog items are deleted, and shipped work is listed here (brain 0.5.0)
- 2026-11-28: Trigger eval measures whether sessions write journal, glossary, decision and backlog entries unprompted, with and without the plugin (`.brain/evals/trigger`)
- 2026-11-28: Distill flags decisions the journal shows no longer apply (brain 0.4.1)
- 2026-11-28: Distill positive-control eval checks that planted corrections and conflicts are found (`.brain/evals/distill`)
- 2026-11-28: Retrieval eval scores answers with a haiku judge (`.brain/evals/retrieval`)
- 2026-11-28: Stop hook nudges once per batch of new commits for a journal entry
- 2026-11-28: Proactive eval checks whether sessions flag tasks that contradict recorded decisions (`.brain/evals/proactive`)
- 2026-11-28: Distill also proposes fixes for contradicting decisions, stale backlog items and doubly defined terms
- 2026-11-28: Distill runs weekly from the SessionStart hook in every repo with a `.brain/`
- 2026-11-28: Distill drafts brain additions from the user's corrections in recent sessions, for review
- 2026-11-28: SessionStart digest of the open backlog, recent journal and decisions, rubrics, evals and glossary
