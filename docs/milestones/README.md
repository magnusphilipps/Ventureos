# Milestone process

Every milestone has two documents, kept together in `docs/milestones/MNN-short-name/`:

| Document | When | Purpose |
|---|---|---|
| `briefing.md` | **Before any code is written** | So you understand what is about to be built, why, and which decisions are yours to make |
| `summary.md` | **After tests pass** | So you understand what was built, how it works, and what you learned |

## The flow

1. **Brief.** In Claude Code, run `/brief M2` (or ask for the briefing). Claude writes `briefing.md` and **stops**.
2. **Review.** You read the briefing, answer its "Decisions for you" questions, and ask anything that's unclear. Claude updates the briefing if anything changes.
3. **Approve.** You say "approved" (or similar). Only then does implementation start.
4. **Build.** Claude implements, tests and fixes. If a decision comes up that the briefing didn't anticipate, Claude stops and asks.
5. **Summarise.** Run `/summary M2`. Claude writes `summary.md`, updates the roadmap status, and commits.

Templates: `_templates/briefing.md` and `_templates/summary.md`.
