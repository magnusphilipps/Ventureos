# M0 + M1 — Skeleton & Venture Intake: Summary

**Status:** complete · **Date:** 2026-12-06 · **Commit:** 36afac0
*(These two were built together, in the planning chat, before the briefing/summary process existed. From M2 onwards, every milestone gets a briefing first.)*

## 1. What was built
- A Python project you can install with one command and test with another.
- Data models for **ventures** and **people** where every piece of information must say where it came from (its *provenance*).
- A **validator**. It loads a venture folder and its founder files, then reports:
  - *errors*: the data is broken;
  - *warnings*: the data is valid but weak.
- **Run folders.** Each `ventureos run` creates a dated, never-overwritten snapshot of the inputs.
- The first real test case: **Akro**, a Singapore pre-seed AI document-intelligence company.

## 2. Try it
```bash
uv sync
uv run pytest                                  # 45 passed in ~0.2s
uv run ventureos validate data/ventures/akro
#   WARNING  team[1] (Co-Founder(s)) is unidentified: ...
#   WARNING  every financial input is a founder claim — none verified or externally corroborated
#   ✓ Akro (pre_seed) — 2 team member(s), 1 financial input(s), 8 claim(s), 10 unknown(s), 2 warning(s)
uv run ventureos run data/ventures/akro        # creates data/ventures/akro/runs/<timestamp>_<hash>/
```
To see validation catch a mistake, change `name: headcount` to `name: headcont` in `data/ventures/akro/venture.yaml` and validate again. Then change it back.

## 3. How it works (read in this order)

**`src/ventureos/models/common.py`: the foundation.**
- `Provenance` is the five-way label from the brief (verified / external / founder_claim / inference / unknown).
- `Sourced` is a base class that adds `provenance`, `source` and `as_of` to anything. Its validator enforces the rule:
  ```python
  if self.provenance in (Provenance.VERIFIED, Provenance.EXTERNAL) and not self.source:
      raise ValueError(...)
  ```
- `weakest()` will be used in M2: a metric is only as trustworthy as its least trustworthy input.
- `StrictModel` sets `extra="forbid"`, so a misspelt field in a YAML file is an error rather than being silently ignored.

**`models/venture.py`: what a venture looks like.**
- `KNOWN_FINANCIAL_INPUTS` is the list of numbers VentureOS understands (`mrr`, `monthly_net_burn`, `customers`…), each with the type of unit it needs. The M2 calculator is built on these names.
- `VentureMember` can have no `person_id`, for a founder we know exists but can't name. Then it must have a `description`. Akro uses this.

**`models/person.py`.** `FounderProfile` lives in its own file, so one person can belong to several ventures (ADR 0001).

**`intake/loader.py`: YAML → validated models.**
- `load_venture()` reads `venture.yaml`, then each referenced person file. It turns Pydantic errors into readable lines such as `venture.yaml: financials.0: unknown financial input 'mmr'`.
- `quality_warnings()` holds the "valid but weak" checks. One of them is the first piece of **stage awareness**: missing financials are "common" at pre-seed but a "material gap" at seed and later.

**`runs.py`: append-only history.**
- `create_run()` hashes the exact input files, makes `runs/<UTC time>_<hash>/` with `mkdir(exist_ok=False)` (so it refuses to overwrite), copies the inputs in, and writes `run.json`.

**`cli.py`.** About 60 lines. It only parses arguments and calls the functions above. A future web app would call the same functions.

## 4. Design decisions made
| Decision | Why | Note |
|---|---|---|
| People stored separately from ventures | Several founders per venture; co-founder matching later | ADR 0001 |
| Provenance required from intake, not from M3 | Otherwise M2 metrics lose track of where their numbers came from | ADR 0002 |
| **Press releases = `founder_claim`** | A news site repeating the company's statement is still the company speaking | ADR 0002 |
| Runs are append-only | Lets us compare past assessments with real outcomes later (vision Stage 11) | ADR 0003 |
| Plain Python now, LangGraph evaluated at M5 | Nothing to orchestrate until there's an LLM research loop | ADR 0004 |
| `Decimal`, not `float` | `0.1 + 0.2` must equal `0.3` in financial maths | |
| Percentages stored as points (72 = 72%) | Matches how founders and investors write them | |

## 5. Tests
45 tests in about 0.2 s, in `tests/test_models.py` and `tests/test_intake.py`:
- **Normal inputs:** a valid venture loads; the Akro golden case validates.
- **Edge cases:** pre-seed vs seed warnings; unidentified team members; duplicate periods; empty files.
- **Bad inputs:**
  - typos in field names and metric names;
  - wrong units and lowercase currency codes;
  - invalid periods (`2026-13`, `June 2026`) and non-numeric values;
  - missing person files and mismatched ids;
  - broken YAML.
- **Runs:** frozen inputs; never overwriting; the hash changes when inputs change.
- **CLI:** exit code 0 on success and 1 on failure.

## 6. What you should now understand
1. **Provenance is a data-model rule, not a prompt instruction.** The system cannot store a "verified" fact without a source. That's stronger than asking an AI to be careful.
2. **Errors vs warnings.** Errors block the pipeline. Warnings are early due-diligence questions: Akro's two warnings are exactly what an analyst would ask first.
3. **Validate at the boundary.** All the strictness happens when data comes in. Code downstream can trust what it receives and stay simple.
4. **Reproducibility.** Every run records exactly what went in. That's what makes historical assessments trustworthy later.
5. **Not all public information is independent.** A press article is mostly the founder speaking. For Akro, nothing is yet independently corroborated.

## 7. Known limitations
- `config/stage_profiles.yaml` doesn't exist yet. Stage awareness is a single warning for now.
- There's no `Evidence` ledger yet (M3). Claims sit directly on the venture.
- Founder backgrounds aren't researched; Marcus Quek's profile holds only his Akro role (M4).
- `founded_year` and the business model classification for Akro are inferences.
- No LLM, no web research, no metrics yet.

## 8. What's next
**M2: Metrics & Valuation Calculator.** Run `/brief M2`. The briefing must settle the metric definitions listed in `stack-and-architecture.md` §10 (churn basis, CAC loading, LTV with zero churn, burn multiple when ARR is shrinking, Rule of 40 margin). Note that Akro has almost no financials, so M2 also needs a **second, synthetic test venture** with a full set of numbers to exercise every calculator.
