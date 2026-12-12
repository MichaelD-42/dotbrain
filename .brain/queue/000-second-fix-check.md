# A fix check that finds only new problems on the fix's own lines gets one more fix round
kind: feature
done when: `uv run pytest` passes, including a test in plugins/brain/tests/test_skills.py that reads plugins/brain/skills/factory/SKILL.md and finds the step-7 sentences, including the new "Done when" sentence, and the reviewer-brief sentence quoted below, word for word
spec: .brain/specs/2026-12-12-factory-blueprint-design.md (the "A second fix check for findings on the fix's own lines" section)

In plugins/brain/skills/factory/SKILL.md step 7, replace "If the fix check lists a Critical or Important finding, go to **Stuck**." with:
"If the fix check repeats a Critical or Important finding as `unfixed:`, go to **Stuck**. Otherwise, if it lists new Critical or Important findings, note the builder's last `head`, send those findings in one `fix:` message, take the round report as in step 6, and run a second fix check with the same reviewers, each with the fix-check form of the brief, reviewing `<that head>..HEAD` against the findings that round answered. If the second fix check lists any Critical or Important finding, go to **Stuck**."
In the same step, replace "Done when the first pass or the fix check lists no Critical or Important finding." with "Done when the first pass, the fix check or the second fix check lists no Critical or Important finding."
In the Reviewer brief's fix-check line, after "Repeat each earlier finding the change leaves unfixed, with its severity.", add: "Start the summary of each repeated finding with `unfixed:`."
In the builder brief's ship step 3 and in **Stuck**, the review and stuck-at values gain `second fix check`.
Update the glossary's `Fix check` entry to say a fix check with only new findings on the fix's lines gets one more fix round and a second fix check. No other wording changes.
Bump the patch version in plugins/brain/.claude-plugin/plugin.json and name it in the capabilities line.
Tests: in plugins/brain/tests/test_skills.py, reading SKILL.md as text, beside the existing tests; show red by running the test before the wording exists.
Tunable: none
