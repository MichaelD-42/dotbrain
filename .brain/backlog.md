# Backlog

<!-- `- [ ] item`, newest at the top. Delete an item once it's done or dropped; git history keeps it, and shipped work goes to capabilities.md. -->
- [ ] Factory builders run the repo's mutation testing on the files they changed and report surviving mutants, which count like a failing check, so a test that cannot fail is caught in the build round (the 0.8.3 runs shipped four such tests to review; see journal 2026-12-11)
- [ ] SessionStart digest lists the titles of queued items in `.brain/queue/`, so a session sees what the factory will build next
- [ ] CI runs the pytest suite on windows-latest too, so the UTF-8 fix is checked where cp1252 is the default
