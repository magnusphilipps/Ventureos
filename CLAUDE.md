# Working on VentureOS (instructions for Claude Code)

Read first: `docs/brief.md` (V1 scope, source of truth), `docs/stack-and-architecture.md`, `docs/decisions/`.
`docs/later-stage-vision.md` is context only. **Do not build anything from it unless explicitly asked.**

## Milestone process (mandatory)
Every milestone follows `docs/milestones/README.md`:
1. **Briefing first** (`/brief MNN`): on the milestone's own branch, write `docs/milestones/MNN-name/briefing.md` from the template and commit it. Then **stop and wait for the owner's explicit approval**. No implementation code before approval. Record the owner's answers in the briefing and commit it again.
2. **Build**: implement, test and fix. If a decision comes up that the briefing didn't cover, stop and ask.
3. **Summary after** (`/summary MNN`): write `summary.md` from the template, update the roadmap status and the README's general "Milestones" entry, and commit.
4. **Never push or merge without asking the owner first.** Briefings and summaries are always committed, so they can be read on GitHub.

The owner is learning AI systems, software architecture and venture analysis. Explain *why*, not just *what*, in briefings, summaries and chat.

## Rules
- One milestone at a time, in the roadmap order. Don't implement later milestones early.
- Every value carries `provenance`. Never add a field that holds a bare, unlabelled number or claim.
- Deterministic maths lives in `metrics/`. LLMs never do arithmetic.
- LLM work: extract first, then judge using only extracted evidence. Prompts are files, and outputs are Pydantic models.
- Runs are append-only. Never modify an existing `runs/*` folder.
- No databases, auth, web UI, marketplace or matching features unless explicitly requested.
- Every important decision gets a short note in `docs/decisions/NNNN-title.md`.

## Commands
```
uv sync                                   # install
uv run pytest                             # all tests must pass before committing
uv run ventureos validate data/ventures/akro
uv run ventureos metrics data/ventures/akro
uv run ventureos evidence data/ventures/akro
uv run ventureos run data/ventures/akro
```

## Testing
Every new function gets tests for normal inputs, edge cases (zero, negative, missing values) and bad inputs. The Akro case (`data/ventures/akro`) must always validate.
