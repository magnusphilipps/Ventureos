# VentureOS — Roadmap

The step-by-step plan for VentureOS V1: what each milestone builds, why it comes where it does, and where it stands.

- **Source of truth for scope:** [`brief.md`](brief.md).
- **Technical detail:** [`stack-and-architecture.md`](stack-and-architecture.md).
- **Each milestone's reasoning:** its briefing and summary in [`milestones/`](milestones/).

## The goal
An evidence-based **Venture Qualification Engine**. It analyses an early-stage company and writes a VC-style investment memo, in which every statement traces back to labelled evidence.

> **The one rule:** the memo can only say what the evidence ledger supports.

## The pipeline
Each milestone adds one stage. A stage reads only the outputs of the stages before it.

```
 Venture Intake ─► Metrics ─► Evidence ─► Founder ─► Market ─► Company/USP ─► Traction ─► Investment ─► Due Diligence ─► Memo
      M1             M2          M3         M4         M5          M6            M7           M8             M9            M10
 └──────────── deterministic: no AI ─────────────┘ └──────────────────── AI extracts, then judges from the ledger ────────────────────┘
```

## How each milestone is built
1. **Brief.** A briefing explains the plan, the new concepts and the decisions to make. It is committed before any code is written.
2. **Approve.** The owner answers the decisions. The answers are recorded in the briefing and committed.
3. **Build.** Implement and test, on the milestone's own branch.
4. **Summarise.** A summary explains what was built and how. The roadmap and README are updated.
5. **Publish.** The branch is merged into `main` and pushed, only with the owner's go-ahead.

## Status
| # | Milestone | Status |
|---|---|---|
| M0 | Skeleton | ✓ done |
| M1 | Venture Intake | ✓ done |
| M2 | Metrics & Valuation Calculator | ✓ done |
| M3 | Evidence Framework | ✓ done |
| M4 | Founder Signal Engine | next |
| M5 | Market Attractiveness Engine | |
| M6 | Company / USP Engine | |
| M7 | Traction / Evidence Engine | |
| M8 | Investment Engine | |
| M9 | Due Diligence / Gap Detection | |
| M10 | Investment Memo | |

---

## The steps

### M0 — Skeleton ✓
- **Builds:** an installable Python project (uv), tests (pytest), a command-line tool (Typer), and append-only run folders.
- **Why first:** everything later needs a place to run, a way to test, and a record of every run that is never overwritten.
- **Docs:** [summary](milestones/M00-M01-skeleton-and-intake/summary.md) (shared with M1).

### M1 — Venture Intake ✓
- **Builds:** data models for ventures and people; YAML input files; validation (errors vs warnings); the first real test case, Akro.
- **Key idea:** every value carries a *provenance* label (verified / external / founder claim / inference / unknown) from the moment it enters the system.
- **Docs:** [summary](milestones/M00-M01-skeleton-and-intake/summary.md).

### M2 — Metrics & Valuation Calculator ✓
- **Builds:** 20 exact calculators (MRR, ARR, growth, churn, NRR/GRR, CAC, LTV, burn multiple, Rule of 40, valuation, dilution).
- **Key idea:** if a number can be calculated, calculate it. Never ask an AI to do arithmetic. A metric that can't be calculated says why.
- **Docs:** [briefing](milestones/M02-metrics-calculator/briefing.md) · [summary](milestones/M02-metrics-calculator/summary.md) · [ADR 0005](decisions/0005-metric-definitions.md).

### M3 — Evidence Framework ✓
- **Builds:** the evidence ledger, one list of everything known about a venture:
  - stable IDs that later stages must cite;
  - subjects (venture, person, funding round);
  - sources marked independent or not;
  - known unknowns;
  - consistency checks (MRR bridge, customer roll-forward, reported vs calculated).
- **Why here:** before any AI writes anything, there has to be something to cite and a way to reject citations that don't exist.
- **Docs:** [briefing](milestones/M03-evidence-framework/briefing.md) · [summary](milestones/M03-evidence-framework/summary.md) · [ADR 0006](decisions/0006-evidence-ledger.md).

### M4 — Founder Signal Engine
- **Builds:** the first AI stage. It extracts evidence about founders from their backgrounds (experience, domain expertise, technical and commercial capability, previous startups) into the ledger.
- **Key idea:** *extract first, judge later.* M4 introduces `Finding`, a judgement that must cite ledger IDs, and the provider-neutral `llm/` interface, with prompts stored as files.
- **Akro test:** identify and research the unnamed co-founder; assess founder–market fit for regulated-industry document AI.

### M5 — Market Attractiveness Engine
- **Builds:** the first web-research loop (search → read → "is this enough?" → search again), with cached results. Also market definition, size, growth, competition, regulation, why now, and bull and bear cases.
- **Key idea:** research the *actual* target market, not generic commentary. Market subjects enter the ledger.
- **Also:** decide whether to adopt LangGraph for the research loop (ADR 0004).

### M6 — Company / USP Engine
- **Builds:** problem, solution, product, business model, direct and indirect competitors, existing alternatives, defensibility.
- **Key idea:** actively challenge the claimed USP.
- **Akro test:** "higher extraction accuracy than frontier AI models", with no benchmark disclosed.

### M7 — Traction / Evidence Engine
- **Builds:** traction analysis over time (metric history, customer concentration, pilots vs paying customers) and **stage benchmarks** (`stage_profiles.yaml`). Metrics are judged against the company's stage for the first time here.
- **Also:** cash reconciliation (cash at start − burn + funding = cash at end).

### M8 — Investment Engine
- **Builds:** the investment thesis, reasons to invest and not to invest, key risks and assumptions, critical unknowns, timing, and bull and bear cases.
- **Key idea:** no single opaque score.

### M9 — Due Diligence / Gap Detection
- **Builds:** `Gap`. It turns the ledger's unknowns into the questions that would most change the decision, ordered by what they block. It consolidates overlapping unknowns. Founders' answers update the analysis.
- **Example:** known: 12 enterprise customers → unknown: concentration → risk: dependence on a few clients → question: what share of ARR comes from the top three?

### M10 — Investment Memo
- **Builds:** the full VC-style memo in 15 sections, from the executive summary to the investment assessment.
- **Key idea:** written from the structured outputs of M2–M9, never from one giant prompt. Every statement cites the ledger.

---

## After V1
[`later-stage-vision.md`](later-stage-vision.md) describes possible later directions (founder self-submission, readiness scores, matching, outcome tracking). It is **context only**. None of it is built in V1 unless explicitly decided.
