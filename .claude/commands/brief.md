---
description: Write the briefing for a milestone before any code is written (e.g. /brief M2)
argument-hint: <milestone, e.g. M2>
---

Write the **briefing** for milestone $ARGUMENTS.

1. Read `CLAUDE.md`, `docs/brief.md`, `docs/stack-and-architecture.md` (roadmap §8), `docs/decisions/`, and the previous milestone's `summary.md` in `docs/milestones/`.
2. Create `docs/milestones/<MNN-short-name>/briefing.md` following `docs/milestones/_templates/briefing.md` exactly.
3. Write for a smart reader who is still learning software architecture and VC analysis:
   - explain every new concept in plain English, with an example based on the Akro test case;
   - give a recommendation and the reasoning for every decision.
4. List the questions the owner must answer in "Decisions for you".
5. **Do not write any implementation code.**
6. If you're on `main`, first create the milestone branch (e.g. `m2/metrics-calculator`). Commit `briefing.md` alone, with a message like `MNN: <name> — briefing`. Do not push.
7. End by summarising the briefing in a few lines in chat, then ask the owner to review, answer the decisions, and approve. Once they answer, record the answers in the briefing, set its status to *approved*, and commit it again (`MNN: <name> — briefing approved`) before writing any code.
