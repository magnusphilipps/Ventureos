# Milestone process

Every milestone has two documents, kept together in `docs/milestones/MNN-short-name/`:

| Document | When | Purpose |
|---|---|---|
| `briefing.md` | **Before any code is written** | So you understand what is about to be built, why, and which decisions are yours to make |
| `summary.md` | **After tests pass** | So you understand what was built, how it works, and what you learned |

Both documents are **always committed**, so every milestone's briefing and summary can be read in this folder on GitHub.

## The flow

Each milestone is built on its own branch, e.g. `m2/metrics-calculator`, created from `main`.

1. **Brief.** In Claude Code, run `/brief M2` (or ask for the briefing). Claude writes `briefing.md`, commits it (`M2: <name> — briefing`) and **stops**.
2. **Review.** You read the briefing, answer its "Decisions for you" questions, and ask anything that's unclear. Claude records your answers in the briefing, sets its status to *approved*, and commits it again (`M2: <name> — briefing approved`).
3. **Approve.** You say "approved" (or similar). Only then does implementation start.
4. **Build.** Claude implements, tests and fixes. If a decision comes up that the briefing didn't anticipate, Claude stops and asks.
5. **Summarise.** Run `/summary M2`. Claude writes `summary.md`, updates the roadmap status and the project `README.md`, and commits.
6. **Publish.** Claude asks before pushing the branch or merging it into `main`. Nothing reaches GitHub without your yes.

## Where things are written

| Document | Level of detail |
|---|---|
| `briefing.md` | Full detail *before* building: concepts, options, decisions and the reasoning behind them |
| `summary.md` | Full detail *after* building: how the code works, file by file, and what changed from the briefing |
| Project `README.md` | **General.** One short entry per milestone in its "Milestones" section: what was built, how it works in a sentence or two, and the key decisions, linking to the ADRs and to that milestone's briefing and summary |

Templates: `_templates/briefing.md` and `_templates/summary.md`.
