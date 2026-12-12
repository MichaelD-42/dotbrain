# docs/factory-loop.md explains the loop and points to the skill for the protocol
kind: feature
done when: `wc -w docs/factory-loop.md` is at most 600, `rg -n 'status:|round:|fix check' docs/factory-loop.md` prints nothing, and the file links to plugins/brain/skills/factory/SKILL.md
spec: none

The doc repeats the skill's protocol, so every factory change edits both. Keep: the overview paragraph, the loop diagram, "Running it", "Staying on the loop", "Scope", and one line linking to plugins/brain/skills/factory/SKILL.md for the steps, reports and review protocol. Cut the step lists, report formats, the reviewer order and the queue-file example (refine's SKILL.md holds the format). Check README links into the doc still resolve.
No plugin version bump: the doc is not in plugins/.
Tests: none; the done-when commands are the check.
Tunable: none
