# A band above the prompt shows the factory's queue progress
kind: feature
done when: `claude plugin validate plugins/brain` and `claude plugin test plugins/brain` pass, and `uv run pytest` passes, with band tests for: hidden on empty state; counts from seeded git output; the stuck count red; a git that cannot start reads as empty; after a `session.end` with reason `clear` and no new `session.start`, the band still draws its last counts; a refresh started while one runs makes no git call
spec: .brain/specs/2026-12-12-factory-blueprint-design.md (the Progress section; band phase 1, git only)

Resume the branch factory/007-factory-band: it holds the band module (`plugins/brain/hooks/band/register.tsx`, its types, `hooks/band.json`, brain 0.9.0), its tests and a CI step. Keep the band, the timer started once at `session.start`, and the catch that reads a git that cannot start as no output.
- Remove the `command.run` hook for /clear, /resume and /branch that commit 0dc5ccc added, and the test that expects it. The engine docs for 2.1.346 say a `$.clock.every` timer runs "until cancelled or until the module reloads", and that /clear ends the session with `reason: 'clear'` and no reload; their own example keeps `let timer` at the file's top, outside `register`. Ponytail's band resets its state at a clear, so state survives one. The first-pass finding that the band is never set up again after /clear, and the fix check's three findings on the restart, rest on the opposite reading. If a reviewer raises them again, answer with this citation, not with code.
- Add one module-level in-flight flag: a refresh that starts while another runs returns at once.
- CI: keep installing `@anthropic-ai/claude-code@2.1.346` on ubuntu-latest, and run both `claude plugin validate plugins/brain` and `claude plugin test plugins/brain` (both pass without a login; checked on 2026-12-12). Before the push, run those two with the local `claude` 2.1.346 instead of the `npm install -g` line, which writes outside the sandbox.
Tests: `plugins/brain/hooks/band/register.test.ts`, run by `claude plugin test`, through the band's hooks as the existing tests do.
Tunable: none
