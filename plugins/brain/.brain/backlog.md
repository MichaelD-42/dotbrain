# Backlog

<!-- `- [ ] item` open, `- [x] item` done. Newest open items at the top. -->

- [x] Schedule distill.py weekly for every repo with a .brain/ (done: SessionStart hook on a weekly stamp)
- [ ] Positive-control eval for distill.py: transcripts with known corrections, scored for recall and for false proposals on approvals
- [ ] Proactive eval: give a task that contradicts a recorded decision (e.g. "add an AGENTS.md template") and check whether each arm flags the conflict unprompted. Explicit questions don't separate brain from plugin.
- [ ] Replace regex scoring with a judge (haiku, question + reference answer + candidate): regexes passed 4 floor answers that said "not recorded"
- [ ] Rerun the retrieval eval once a real repo's .brain/ has a month of entries; 6 files is too small for search to be hard

- [x] Retrieval eval: 15-20 real questions answered from .brain/, scored fresh session with vs without the digest (reuse retrieval-bakeoff's recall@k harness)
- [ ] Trigger eval for the brain skill: does a session journal, add glossary terms and log decisions unprompted? RED/GREEN scenarios as in recording-decisions
- [ ] Measure the digest's token cost on a repo with a month of entries; tighten CAPS if it passes ~1.5k tokens
- [x] Check whether Claude Code's Grep tool searches hidden dirs without an explicit path (it does; plain rg does not)
- [ ] Fix recording-decisions: move its hooks from SKILL.md frontmatter to hooks/hooks.json with ${CLAUDE_PLUGIN_ROOT}
- [ ] Try the plugin on one real repo for two weeks before adding any capture hook
