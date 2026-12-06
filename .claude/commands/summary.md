---
description: Write the summary after a milestone is built and tested (e.g. /summary M2)
argument-hint: <milestone, e.g. M2>
---

Write the **summary** for milestone $ARGUMENTS.

1. Confirm `uv run pytest` passes and that `uv run ventureos validate data/ventures/akro` still works. If either fails, stop and report instead of writing the summary.
2. Re-read that milestone's `briefing.md` and `git log` / `git diff` for the milestone's commits.
3. Create `summary.md` in the same folder, following `docs/milestones/_templates/summary.md` exactly:
   - "How it works" walks through the actual files in reading order and quotes the few lines that matter most;
   - "Design decisions made" calls out anything that differs from the briefing, and why.
4. Update the roadmap status table in `docs/stack-and-architecture.md` §8.
5. Commit with a message like `MNN: <name> — summary`.
6. In chat, give a 5-line recap and say what the next milestone is. Don't start it until the owner asks for its briefing.
