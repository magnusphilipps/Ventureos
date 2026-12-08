# VentureOS — Stack & Architecture

**Status:** v0.5 (2026-12-08). M0, M1, M2 and M3 are built.
**Companion docs:**
- `brief.md`: source of truth for V1 scope.
- `later-stage-vision.md`: architectural context only. **Nothing in it gets built in V1.**
- `decisions/`: one short note per design decision.

**Changes since v0.2:**
- LangGraph decision added (§2, ADR 0004).
- Notes on performance (§2).
- First test case chosen: Akro (§7).
- Roadmap progress updated (§8); open questions resolved (§11).

---

## 1. The idea, sharpened

**What VentureOS is:** a structured underwriting pipeline. The LLM does the research and the writing, but it is never the source of truth. The source of truth is an **evidence ledger** plus **deterministic calculations**.

> The memo can only say what the ledger supports.

Every claim in the memo traces back to a *Finding*. Every Finding cites *Evidence* items. Every Evidence item has a *provenance* (verified / founder claim / external / inference / unknown).

**Where the value actually is:**
1. **Evidence discipline:** it's always clear what's known and what's only claimed.
2. **Stage-aware judgement:** the same fact carries different weight at pre-seed and at Series A.
3. **Gap detection:** it finds the questions that would actually change the decision.
4. **Calibration over time:** it records assessments and later compares them with real outcomes (vision, Stage 11).

**V1 success test.** An experienced investor reading the memo should:
(a) find no fabricated facts,
(b) agree the key risks are the right ones, and
(c) recognise the diligence questions as the ones they would ask.

---

## 2. Stack

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.12+** | Strongest ecosystem for data and LLM work. Readable. |
| Environment | **uv** | One tool for venv, dependencies and running commands. |
| Data models | **Pydantic v2** | Every input and output is a typed, validated schema. The same schemas validate LLM output and could later serve as API schemas. |
| Money/maths | `decimal.Decimal` | Exact financial arithmetic. |
| Tests | **pytest** | 222 tests in about 0.6 s at M3. |
| Interface | **CLI (Typer)**, as a thin layer over the library | A web API could later call the same functions. |
| Inputs | **YAML**: one file per venture, one per person | Easy to hand-edit, diff and version. |
| Outputs | **JSON** per stage, plus **Markdown** memo | Every intermediate result can be inspected. |
| Storage | **Plain folders + git** | No database. Runs are append-only. |
| LLM | **Anthropic Python SDK** behind a provider-neutral `llm.complete()` | Only one module knows it's Claude. |
| Research | Claude's server-side web search tool; raw results cached per run | Reproducible, cheap to re-run, citable. |
| Orchestration | **Plain Python functions for now. Evaluate LangGraph at M5** (ADR 0004) | Stages are shaped like LangGraph nodes, so adopting it later is a wrap, not a rewrite. |

**Deliberately not used yet:** LangChain model wrappers, vector databases, web UI, a database, auth, async job queues, a second LLM provider.

### Performance

Python is not the bottleneck for VentureOS:
- **Validating a venture:** about 0.3 s end to end, almost all of it Python start-up time.
- **The 20 metric calculations (M2):** simple arithmetic, microseconds in total.
- **LLM and web-research calls (from M4):** each takes seconds to a minute. Those network waits are where the time goes, whatever the language.

**Plan for speed:**
- Run independent engines (Founder, Market, Company) at the same time, using async calls or LangGraph parallel nodes.
- Cache research results so re-runs skip completed searches.
- Use smaller, faster models for extraction steps.

Slowness in a typical Python backend usually comes from row-by-row loops over large data or from calls that wait on the network one at a time. VentureOS has very little of the first. The second is handled by running calls concurrently.

---

## 3. Architecture

### Repository layout (current + planned)

```
ventureos/
  pyproject.toml  README.md  CLAUDE.md  .env.example
  docs/  brief.md  later-stage-vision.md  stack-and-architecture.md  decisions/
  config/stage_profiles.yaml          # planned (M7, with benchmarks)
  src/ventureos/
    models/        common.py (Provenance, Fact, Claim, Sourced), person.py, venture.py, run.py   ✓
    intake/        loader.py: YAML → models, errors vs quality warnings                         ✓
    runs.py        append-only run folders + RunRecord                                           ✓
    cli.py         validate, run                                                                 ✓
    metrics/       periods.py, result.py (MetricResult), calculators.py, registry.py, engine.py              ✓
    evidence/      models.py (EvidenceItem, Source, Ledger), ids.py, build.py, checks.py                     ✓
    research/      M5: search + fetch + cache, no judgement
    engines/       M4–M9
    llm/           M4: interface.py + anthropic.py + prompts/*.md
    memo/          M10
  data/
    people/marcus-quek.yaml                                                                      ✓
    ventures/akro/venture.yaml, sources/, runs/<timestamp>_<hash>/                               ✓
  tests/                                                                                         ✓
```

### Three separate layers

| Layer | Modules | May use the LLM for | May NOT do |
|---|---|---|---|
| Research | `research/` | searching, fetching, extracting raw facts with sources | judge or score |
| Analysis | `metrics/`, `evidence/`, `engines/` | judging, using only the ledger | fetch new web content |
| Presentation | `memo/` | wording | add claims not present in Findings |

### Pipeline shape

```python
def run(venture: VentureProfile, founders: dict[str, FounderProfile], upstream: RunOutputs) -> StageOutput
```

- Stages read only upstream outputs, so there's no hidden shared state.
- A re-run creates a new run folder (ADR 0003).

---

## 4. Core data model

Implemented at M1: `Provenance`, `Sourced`, `Claim`, `Fact`, `FinancialInput`, `FounderProfile` (`Role`, `Education`), `VentureProfile` (`VentureMember`, `FundingRound`, `Raise`), `RunRecord`. The source is in `src/ventureos/models/`.

**Rules enforced by validation at intake:**
- Every value has a `provenance`.
- `verified` and `external` require a `source`.
- A Fact can't be `unknown`; unknowns go in `venture.unknowns`.
- A press release is a `founder_claim`, not `external` (ADR 0002).
- Financial input names come from a fixed list (`KNOWN_FINANCIAL_INPUTS`), and each unit is checked (currency / count / pct).
- Periods look like `2026`, `2026-06`, `2026-Q2` or `FY2026`.
- Field-name typos are errors (`extra="forbid"`).
- An unidentified team member must carry a `description`.

**Quality warnings** (valid but weak, and an early form of gap detection):
- unidentified founders;
- unsourced founder claims;
- missing financials, judged by stage: normal at pre-seed, a material gap from seed onwards;
- financials that are all founder claims;
- no unknowns recorded.

**Implemented at M2:** `MetricResult` (status + value + formula + inputs + weakest provenance + reason + flags + stage note) and `MetricsReport`. New financial inputs: `expansion_mrr`, `contraction_mrr`, `churned_mrr`. New intake rules: no negative inputs except `monthly_net_burn` and `gross_margin` (≤ 100); equity 0–100.

**Implemented at M3:** `EvidenceItem` (stable ID, kind, subject, topic, statement, value, provenance, sources, `derived_from`, `blocks`, `contradicts`), `Source` (independence), `CheckResult`, `Discrepancy` and `Ledger` with `check_citations()` and `validate_integrity()` (ADR 0006). New financial input: `new_mrr`.

**Planned for M4–M9:**
- `Finding`: separate `founder_claim` and `assessment` fields.
- `Gap`: with `evidence_that_would_resolve`.

---

## 5. Rules for using the LLM

1. **One provider-neutral interface.** It records the model, the prompt hash and the raw response in the run folder.
2. **No arithmetic by the LLM.**
3. **Extract first, then judge.** Judgement uses only the evidence extracted.
4. **Deterministic post-checks:**
   - cited evidence IDs must exist;
   - numbers must match Facts or MetricResults;
   - `external` evidence needs a source.
   A failed check fails the stage loudly.
5. **Prompts are files**, and their hashes go in `run.json`.

---

## 6. Stage awareness

`config/stage_profiles.yaml` (planned) records what's expected and what's material at each stage. Benchmarks start marked `unsourced` until they're cited. At M1, stage awareness appears in a single quality warning: missing financials. At M2, metrics carry a `stage_note` (e.g. "Rule of 40 is rarely meaningful before Series A") but stage never hides a value.

---

## 7. Testing & evaluation

- **Unit tests** for every rule. Currently 222 tests covering models, intake, periods, all 20 metrics, the evidence ledger, runs and the CLI.
- **Synthetic case for maths:** `tests/fixtures/ventures/demo-saas` has a full set of numbers, so every calculator is tested against a hand-worked value. It lives under `tests/`, never `data/`, so it can't be mistaken for a real company.
- **First golden case: Akro** (`data/ventures/akro`).
  - Singapore, pre-seed, $700k (June 2026), AI document intelligence for regulated industries.
  - Chosen because it is recent (after the model's training data), so the model can't know how it turns out.
  - It has a sharp claim to challenge: "more accurate than frontier models".
  - It has an unnamed co-founder, almost no financials and 10 recorded unknowns. That makes it a strong test of evidence labelling and gap detection.
- **Backup cases:** OrtCloud (Singapore, $1.7M pre-seed, deterministic VM infrastructure) and TacnIQ.ai (Singapore/California, physical-AI tactile models, $3M pre-seed).
- **Contamination rule:** famous companies may be used for extraction tests only, never for judgement tests.

---

## 8. Roadmap

| # | Milestone | Status |
|---|---|---|
| M0 | Skeleton: uv, pytest, Typer CLI, RunRecord, append-only runs | ✓ done |
| M1 | Venture Intake: profiles, provenance, validation, quality warnings, Akro case | ✓ done |
| M2 | Metrics & Valuation Calculator: 20 calculators, applicability, full tests | ✓ done |
| M3 | Evidence Framework: ledger, provenance propagation, evidence subjects | ✓ built (summary pending) |
| M4 | Founder Signal Engine: first LLM stage, extraction only | |
| M5 | Market Attractiveness Engine: first research loop; LangGraph evaluation | |
| M6 | Company / USP Engine | |
| M7 | Traction / Evidence Engine | |
| M8 | Investment Engine | |
| M9 | Due Diligence / Gap Detection | |
| M10 | Investment Memo | |

---

## 9. Designing for the long-term vision without building it

| Vision stage | Done in V1 (cheap) | Deliberately not done |
|---|---|---|
| 1. Founder self-submission | Reusable profile schemas; the library is callable without the CLI | Upload forms, accounts |
| 2. Investment readiness | `Gap.evidence_that_would_resolve`; stage-adjusted materiality | Readiness score, roadmap output |
| 3. Co-founder matching | People stored separately (ADR 0001); missing capabilities as structured fields | Candidate profiles, fit scoring |
| 4–6. Marketplace, matching, intros | Structured Findings → a "venture card" is just a different presentation | Investor profiles, matching, sharing |
| 7. Deal room | Evidence has a subject and sources | Document storage, permissions |
| 8. Funding infrastructure | Nothing | Everything (separate legal project) |
| 9. Studio / 10. Fund-LP | Nothing | Everything |
| 11. Outcome intelligence | Append-only runs + RunRecord (ADR 0003) | Outcome tracking |

**Product risks to keep in mind:**
- Founder-submitted data is adversarial by default.
- Founder fees create a conflict of interest, as with credit-rating agencies.
- Marketplace, intro and transaction features may count as regulated investment intermediation (in Singapore, under the MAS).

---

## 10. Metric definitions (settled in M2)

Settled by the owner in the M2 briefing and recorded in [ADR 0005](decisions/0005-metric-definitions.md): churn basis, CAC loading, LTV with zero churn, burn multiple when ARR shrinks, Rule of 40 margin, NRR/GRR window, stage relevance, valuation scope, sign rules and the small-sample threshold.

## 11. Resolved questions (2026-12-06)

1. **Python experience:** used before; the concern was speed, addressed in §2.
2. **Code location:** both local and GitHub.
3. **Anthropic API key:** available, stored in a git-ignored `.env` file, needed from M4.
4. **Test case:** Akro (§7).
