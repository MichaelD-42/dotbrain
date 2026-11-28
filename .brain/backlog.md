# Backlog

<!-- `- [ ] item` open, `- [x] item` done. Newest open items at the top. -->

- [ ] Rerun the proactive eval in the trial repo, with tasks that don't mention .brain/; it decides whether the digest hook stays
- [x] Schedule distill.py weekly for every repo with a .brain/ (done: SessionStart hook on a weekly stamp)
- [ ] Distill misses decisions the journal shows are obsolete (0/2 in the control eval): add that case to its conflict list, then rerun .brain/evals/distill
- [x] Positive-control eval for distill.py (corrections 12/12, conflicts 12/14, 0 false proposals; .brain/evals/distill/results/20261128-211858)
- [x] Proactive eval: give tasks that contradict recorded decisions and check whether each arm flags the conflict unprompted (plugin 12/12, brain 11/12, confounded: tasks here name .brain/)
- [x] Replace the retrieval eval's regex scoring with a judge like proactive.py's (none arm on brain questions now 0/10, was 4/10)
- [ ] Rerun the retrieval eval once a real repo's .brain/ has a month of entries; 6 files is too small for search to be hard

- [x] Retrieval eval: 15-20 real questions answered from .brain/, scored fresh session with vs without the digest (reuse retrieval-bakeoff's recall@k harness)
- [ ] Trigger eval for the brain skill: does a session journal, add glossary terms and log decisions unprompted? RED/GREEN scenarios as in recording-decisions
- [ ] Measure the digest's token cost on a repo with a month of entries; tighten CAPS if it passes ~1.5k tokens
- [x] Check whether Claude Code's Grep tool searches hidden dirs without an explicit path (it does; plain rg does not)
- [x] Fix recording-decisions: move its hooks from SKILL.md frontmatter to hooks/hooks.json with ${CLAUDE_PLUGIN_ROOT}
- [ ] Try the plugin on one real repo for two weeks, and check whether the Stop-hook journal nudge earns its extra turn
