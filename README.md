# VentureOS

An evidence-based **Venture Qualification Engine**: it analyses an early-stage company and, eventually, writes a VC-style investment memo in which every statement traces back to labelled evidence.

> **The one rule:** the memo can only say what the evidence ledger supports.

Status: **M0 (skeleton), M1 (Venture Intake), M2 (Metrics & Valuation Calculator) and M3 (Evidence Framework)** done. Next: M4 (Founder Signal Engine). **Step-by-step plan: [docs/roadmap.md](docs/roadmap.md).**

Each milestone has a briefing (before) and a summary (after) in `docs/milestones/`. In Claude Code, use `/brief M2` and `/summary M2`.

## Quick start

```bash
# one-time: install uv (https://docs.astral.sh/uv/) then
uv sync                                   # creates .venv and installs everything

uv run ventureos validate data/ventures/akro   # check a venture + its founders
uv run ventureos metrics data/ventures/akro    # calculate the 20 metrics (no run folder)
uv run ventureos metrics tests/fixtures/ventures/demo-saas   # a synthetic company with every number
uv run ventureos evidence data/ventures/akro   # the evidence ledger: every item, its source and checks
uv run ventureos run data/ventures/akro        # validate + metrics + evidence, saved in a new append-only run folder
uv run pytest                                  # run the test suite
```

## Key ideas (read these first)

**Provenance on everything.** Every value has a `provenance` label:

| Label | Meaning |
|---|---|
| `verified` | checked against a primary source (bank statement, registry, contract) |
| `external` | independent third-party source found by research |
| `founder_claim` | stated by the company — including in press releases |
| `inference` | VentureOS's own reasoning |
| `unknown` | we know we don't know (goes in the venture's `unknowns` list) |

`verified` and `external` must name a `source`. A calculated metric is only as strong as its weakest input.

**People are separate from ventures.** Founders live in `data/people/<id>.yaml`. Ventures list them by `person_id`. One person can be on many ventures, or on none yet.

**Errors vs warnings.** `validate` *errors* mean the data is malformed, and nothing can run. *Warnings* mean the data is valid but weak (unsourced claims, unidentified founders). Warnings are early due-diligence questions.

**Runs are append-only.** Each `ventureos run` creates `runs/<timestamp>_<hash>/` containing a frozen copy of the inputs and a `run.json` (code version, input hash, and later the model and prompt versions). Old runs are never edited.

## Milestones

One short entry per milestone. The full reasoning is in each milestone's briefing (written before building) and summary (written after), in [`docs/milestones/`](docs/milestones/).

### M0 + M1 — Skeleton & Venture Intake ✓
- **What was built:** an installable Python project with a CLI, data models for ventures and people, a validator, append-only run folders, and the first real test case (Akro).
- **How it works:** `venture.yaml` and the founder files are loaded into Pydantic models. Malformed data is an *error*; valid but weak data is a *warning*. Each run freezes a copy of its inputs in a new folder.
- **Key decisions:** people are stored separately from ventures ([ADR 0001](docs/decisions/0001-people-separate-from-ventures.md)); provenance is required from intake onwards, and press releases count as founder claims ([0002](docs/decisions/0002-provenance-from-intake.md)); runs are never edited ([0003](docs/decisions/0003-append-only-runs.md)); plain Python now, LangGraph evaluated at M5 ([0004](docs/decisions/0004-orchestration-plain-python-langgraph-later.md)).
- **Docs:** [summary](docs/milestones/M00-M01-skeleton-and-intake/summary.md). Built before the briefing process existed, so it has no briefing.

### M2 — Metrics & Valuation Calculator ✓
- **What was built:** 20 exact calculators (MRR, ARR, growth, churn, NRR/GRR, CAC, LTV, burn multiple, Rule of 40, valuation and dilution), a `ventureos metrics` command, `metrics.json` in every run, and a synthetic Demo SaaS company for testing the maths.
- **How it works:** each calculator is a small pure function over `Decimal` that returns a result with its value, formula, inputs and provenance (the weakest of its inputs). When it can't calculate, it says why: inputs missing, not applicable, inputs inconsistent, or not meaningful. For Akro, all 20 come back as "missing inputs", which is the list of questions to ask the founders.
- **Key decisions:** one written definition per metric, e.g. fully loaded CAC, monthly churn annualised by compounding, NRR never auto-annualised, no LTV when churn is 0, priced equity only for valuation ([ADR 0005](docs/decisions/0005-metric-definitions.md)). Stage adds notes but never hides a number. Inputs from mismatched periods or currencies are refused, not guessed.
- **Docs:** [briefing](docs/milestones/M02-metrics-calculator/briefing.md) · [summary](docs/milestones/M02-metrics-calculator/summary.md).

### M3 — Evidence Framework ✓
- **What was built:** an evidence ledger listing everything VentureOS knows about a venture (claims, facts, founder profiles, metrics and known unknowns), a `ventureos evidence` command, `evidence.json` in every run, and consistency checks on the numbers.
- **How it works:** each item gets a stable ID derived from its content, a subject (venture, person or funding round), a provenance label and links to its sources. Metrics link back to the inputs they were calculated from. A source counts as independent only if nobody cites it as a founder claim. For Akro, all 38 items rest on one source, which isn't independent. Checks such as the MRR bridge record any contradictions as discrepancies, and an integrity check rejects references to IDs that don't exist. This is the gate that M4's AI output will have to pass.
- **Key decisions:** the ledger is rebuilt for each run; IDs are content hashes, so citations never move; there is no confidence score on evidence, because confidence belongs to judgements; findings and gaps wait for M4 and M9; benchmarks moved to M7 ([ADR 0006](docs/decisions/0006-evidence-ledger.md)).
- **Docs:** [briefing](docs/milestones/M03-evidence-framework/briefing.md) · [summary](docs/milestones/M03-evidence-framework/summary.md).

## Layout

```
src/ventureos/
  models/       Pydantic schemas: common (Provenance, Fact, Claim), person, venture, run
  intake/       YAML loading + validation + quality warnings
  metrics/      the 20 calculators, their registry and MetricResult
  evidence/     the evidence ledger: stable IDs, sources, consistency checks
  runs.py       append-only run folders
  cli.py        thin command-line layer
data/
  people/       one YAML file per person
  ventures/     one folder per venture: venture.yaml, sources/, runs/
docs/           brief, vision, architecture, decisions/ (one file per design decision)
tests/          incl. fixtures/: the synthetic Demo SaaS company
```

## Adding a venture

1. Copy `data/ventures/akro/venture.yaml` into `data/ventures/<new-id>/` and edit it.
2. Add a `data/people/<person-id>.yaml` for each identified founder.
3. Run `uv run ventureos validate data/ventures/<new-id>` until there are no errors.

Financial input names must come from `KNOWN_FINANCIAL_INPUTS` in `src/ventureos/models/venture.py` (e.g. `mrr`, `monthly_net_burn`, `customers`). A typo is an error, not a silent gap.

## Secrets

Copy `.env.example` to `.env` and add your `ANTHROPIC_API_KEY` (needed from M4). `.env` is git-ignored. Never paste the key into chat or commit it.
