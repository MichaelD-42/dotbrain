# A band above the prompt shows the factory's queue progress
kind: feature
done when: `claude plugin validate plugins/brain` passes, and `claude plugin test plugins/brain` passes with tests for: the band hidden on empty state, the counts drawn from seeded git output, and the stuck count shown red
spec: .brain/specs/2026-12-12-factory-blueprint-design.md (the Progress section; this item is band phase 1 only)

Add a Claude Code band (a `ui.render` hook on `AbovePrompt`) to the brain plugin: a TypeScript module at `plugins/brain/hooks/band/register.tsx`, its state contract, and `plugins/brain/hooks/band.json` with `"modules"`, listed beside `hooks/hooks.json` in `plugin.json` (ponytail's plugin ships its band the same way). Read the plugin-authoring skill's reference and its `band.tsx` example before writing it. The Python hooks stay as they are.
- Data, git only, never fetching (worktrees share `.git`, so the factory's own fetch updates `origin/main` for every session): queued items from `git ls-tree --name-only origin/main .brain/queue/`; the current item is a `factory/*` branch whose queue file is still on `origin/main`; shipped and stuck counts come from today's `factory:` lines in `.brain/journal/<today>.md` on `origin/main` (a line with `stuck at` counts as stuck, any other as shipped).
- One row, refreshed every 30 seconds with `$.clock.every`: `FACTORY ▸ <current item | idle> · <N> queued · <S> shipped · <K> stuck`. The stuck count is red when above 0. Hidden when there is no queue item, no `factory/*` branch and no `factory:` line today, and in a repo without `.brain/`.
- Bump plugin.json to 0.9.0 and name it in the capabilities line.
- CI: add `claude plugin validate plugins/brain` to `.github/workflows/test.yml` if the CLI installs there and validates without a login; otherwise leave CI as it is and say in the README's Contributing section how to run the band's checks locally.
Tests: `*.test.ts` beside the module, run by `claude plugin test`, driving the band through its public render hook with `$.process.run` answering seeded git output: empty state draws nothing; seeded queue, branch and journal give the right counts and current item; a stuck count above 0 is red.
Tunable: none
