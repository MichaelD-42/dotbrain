# Pocock's skills replace superpowers in refine, the factory and the guide
kind: feature
done when: `rg -n superpowers plugins/` prints nothing, `rg -n superpowers .brain/glossary.md` prints nothing, and `uv run pytest` passes
spec: none

superpowers is disabled; see the decision "2026-12-12: Pocock's skills replace superpowers in refine and the factory".
- refine step 3: a UI question goes to `mattpocock-skills:prototype` (invoked with the Skill tool) instead of superpowers' brainstorming Visual Companion; if prototype is not listed, sketch the UI in text.
- factory builder brief, feature round: plan inline; drop the superpowers:writing-plans and superpowers:test-driven-development fallbacks.
- brain.py GUIDE: plans and specs go to `.brain/plans/` and `.brain/specs/`, without naming superpowers or docs/superpowers.
- brain SKILL.md table row for plans/specs, the README table row, and the Brain entry in .brain/glossary.md: "plans and specs", without superpowers.
- Keep the README's Acknowledgments line: the existing plans and specs are superpowers output.
Bump the patch version in plugin.json and name it in the capabilities line.
Tests: the existing test_brain.py checks of the context output; adjust any that assert the superpowers wording, and add one asserting the guide still names `.brain/plans/` and `.brain/specs/`.
Tunable: none
