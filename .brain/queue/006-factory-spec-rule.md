# CLAUDE.md asks for a spec before a factory protocol change
kind: feature
done when: CLAUDE.md has the line below under its own `### Factory changes` heading
spec: none

Add to CLAUDE.md, after the existing sections:

### Factory changes

A change to the factory's steps, report formats or review protocol gets a short spec in `.brain/specs/` before it is built, and a loop run on the new version before the next protocol change.

No plugin version bump.
Tests: none; read the file.
Tunable: none
