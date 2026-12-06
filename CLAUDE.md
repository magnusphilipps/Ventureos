# Working on VentureOS (instructions for Claude Code)

Read first: `docs/brief.md` (V1 scope, source of truth), `docs/stack-and-architecture.md`, `docs/decisions/`.
`docs/later-stage-vision.md` is context only. **Do not build anything from it unless explicitly asked.**

## Rules
- One milestone at a time, in the roadmap order. Don't implement later milestones early.
- Before writing code for a feature: state the requirement, propose the simplest design, and explain the key decisions. The owner is learning, so explain *why*.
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
uv run ventureos run data/ventures/akro
```

## Testing
Every new function gets tests for normal inputs, edge cases (zero, negative, missing values) and bad inputs. The Akro case (`data/ventures/akro`) must always validate.
