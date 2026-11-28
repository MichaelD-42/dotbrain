# Backlog

<!-- `- [ ] item` open, `- [x] item` done. Newest open items at the top. -->

- [ ] Retrieval eval: 15-20 real questions answered from .brain/, scored fresh session with vs without the digest (reuse retrieval-bakeoff's recall@k harness)
- [ ] Trigger eval for the brain skill: does a session journal, add glossary terms and log decisions unprompted? RED/GREEN scenarios as in recording-decisions
- [ ] Measure the digest's token cost on a repo with a month of entries; tighten CAPS if it passes ~1.5k tokens
- [ ] Check whether Claude Code's Grep tool searches hidden dirs without an explicit path (plain rg does not; verified 2026-11-28)
- [ ] Fix recording-decisions: move its hooks from SKILL.md frontmatter to hooks/hooks.json with ${CLAUDE_PLUGIN_ROOT}
- [ ] Try the plugin on one real repo for two weeks before adding any capture hook
