# M2 — Metrics & Valuation Calculator: Briefing

**Status:** approved · **Date:** 2026-12-06

> **Owner's answers (2026-12-06):** "Accept all". Every recommendation in §6 (decisions 1–13) is accepted as written.

## 1. In one paragraph
M2 adds VentureOS's **calculator**: about 20 small, exact functions that turn the numbers recorded at intake (MRR, customers, burn, cash…) into the metrics investors use (ARR, growth, churn, runway, CAC, LTV, NRR, valuation…). It is the second box in the pipeline, between **Venture Intake** (M1) and the **Evidence Framework** (M3). None of it uses an LLM.

Each result says three things:
- **what the number is**;
- **how it was calculated**: the formula, plus the exact inputs and periods it used;
- **how far you can trust it**: the weakest provenance among its inputs.

A metric that can't be calculated is not silently skipped. It returns a status saying *why*: inputs missing, not applicable to this business model, or mathematically meaningless. For Akro, that "why" turns out to be the most useful output.

## 2. Why it matters
- **Brief, principle 2 (deterministic calculations before LLM reasoning).** LLMs are unreliable at arithmetic and will invent a plausible number rather than admit one is missing. From M4 onwards, every number an engine or the memo mentions must match a `MetricResult` from M2, and a post-check enforces this (architecture §5).
- **Brief, principle 1 (evidence before opinion).** "LTV:CAC is 3.1" is only half a statement. M2 always adds "…calculated from founder-claimed MRR and verified bank-statement spend, so its provenance is *founder_claim*."
- **Later milestones depend on it:**
  - **M3 (Evidence):** each `MetricResult` becomes an evidence item.
  - **M7 (Traction):** it reads growth, churn, NRR and unit economics.
  - **M8 (Investment):** it reads valuation and dilution.
  - **M9 (Due diligence):** every `missing_inputs` result is a ready-made diligence question, e.g. "We can't calculate runway: what is your cash balance and monthly burn?"

## 3. Concepts you'll meet

> **About the numbers.** Akro has published almost no financials. Where the examples below show Akro numbers, they are **made up for illustration** and are labelled *(illustrative)*. They are never written into Akro's data file.

### Venture / VC side

**MRR and ARR.**
- **MRR** (monthly recurring revenue) is the subscription revenue a company can expect every month.
- **ARR** (annual recurring revenue) is MRR × 12.
- They only make sense for recurring business models. A one-off consulting fee is revenue but not *recurring* revenue.
- *Example (illustrative):* Akro MRR $42,000 in Oct 2026 → ARR $504,000.

**Growth: month-on-month (MoM), year-on-year (YoY) and CAGR.**
- **MoM** = this month ÷ last month − 1. Example: MRR $40,000 → $42,000 is **5.0%**.
- **YoY** compares with the same month a year earlier.
- **CAGR** (compound annual growth rate) is the steady yearly rate that would produce the same overall growth.
  - Formula: (end ÷ start)^(1 ÷ years) − 1.
  - Example: ARR $100k → $504k over 2 years is a CAGR of **124.5%** per year. It is *not* 202% a year (404% total growth ÷ 2 years), because growth compounds.

**Gross margin.**
- The share of revenue left after the direct cost of delivering the product (COGS: hosting, model inference, support).
- Example: revenue $126k, COGS $25.2k → **80%**.
- For an AI company like Akro, inference costs can push gross margin far below the ~75–80% typical of traditional SaaS. That makes it a metric to watch closely.

**Burn rate and runway.**
- **Net burn** is how much cash the company loses per month.
- **Runway** = cash ÷ net burn: how many months until the money runs out.
- Example (illustrative): $600k cash ÷ $50k/month = **12.0 months**.
- A company that isn't burning (it's profitable) has no runway problem. That's reported as a status, not as "infinity".

**CAC (customer acquisition cost).**
- Sales & marketing spend ÷ new customers won in the same period.
- Example: $60k spent in a quarter, 6 new customers → **$10,000** per customer.

**Churn.**
- **Logo churn** is the share of customers lost.
  - Example: start a month with 13 customers, lose 1 → **7.7% monthly**.
  - Compounded over a year that's **61.7%** of the customer base, not 92% (7.7% × 12).
- **Revenue churn** is the share of revenue lost, which is what GRR and NRR measure.

**LTV and LTV:CAC.**
- **LTV** (lifetime value) is the gross profit a customer is expected to bring in before they churn.
  - Formula: (MRR per customer × gross margin) ÷ monthly churn.
  - Example: $3,000/month × 80% ÷ 7.7% ≈ **$31,200**.
- **LTV:CAC** compares that with the cost of winning the customer: $31,200 ÷ $10,000 = **3.1**.
- LTV is an *extrapolation*: it assumes today's churn continues for years. With few customers (as at pre-seed) it's very noisy, so M2 will flag small samples.

**CAC payback.**
- How many months of a customer's gross profit it takes to earn back their CAC.
- Example: $10,000 ÷ ($3,000 × 80%) = **4.2 months**.

**GRR and NRR (gross and net revenue retention).**
- Start with the revenue you had from existing customers at the beginning of a period. Ignore new customers.
  - **GRR** subtracts downgrades and churned revenue. It can never exceed 100%.
  - **NRR** also adds upsells. It *can* exceed 100%, which means existing customers grow faster than they leave.
- Example: start MRR $40,000, upsells +$3,000, downgrades −$500, churned −$1,500.
  - GRR = 38,000 ÷ 40,000 = **95%**.
  - NRR = 41,000 ÷ 40,000 = **102.5%**.

**Burn multiple.**
- Net burn ÷ net new ARR over the same period: how many dollars burnt to add one dollar of ARR. Lower is better.
- Example: burnt $150k in a quarter while ARR grew $108k → **1.39**.
- If ARR didn't grow, or shrank, the ratio is meaningless (dividing by zero or by a negative), and that is itself a red flag.

**Rule of 40.**
- Revenue growth % + profit margin %. A rough health test for *later-stage* software companies.
- Example: 60% growth with a −40% margin scores **20**, below the 40 bar.
- Meaningless at pre-seed: a company growing from $1k to $10k "grows" 900%.

**Pre-money, post-money and dilution.**
- **Pre-money** is the company's agreed value before new money comes in.
- **Post-money** = pre-money + investment.
- The new investor owns investment ÷ post-money, and every existing shareholder is diluted by that same share.
- Example (Akro's raise was real; the $5M pre-money is **illustrative**, because the real figure is undisclosed):
  - $5.0M pre + $0.7M = **$5.7M post**.
  - The investors own **12.3%**.
  - A founder with 80% before the round has **70.2%** after it.

### Software / AI side

**Pure functions.**
- A function whose output depends *only* on its inputs: no files, no clock, no network, no hidden state.
- Each calculator is one pure function. That makes it trivial to test (same input → same output, every time) and safe to reuse later, for example when M7 asks for "churn in each month of 2026".

**A result object instead of "a number or nothing".**
- Each calculator returns a `MetricResult` with a **status**:

  | status | means | Akro example |
  |---|---|---|
  | `ok` | calculated | none yet |
  | `missing_inputs` | relevant, but the numbers aren't there; lists exactly which are missing | runway: needs `cash_balance`, `monthly_net_burn` |
  | `not_applicable` | doesn't fit this business model | GMV for a non-marketplace (not in M2's 20, but same idea) |
  | `invalid_inputs` | inputs contradict each other or break the maths | currencies don't match (MRR in USD, burn in SGD) |
  | `not_meaningful` | the maths works but the answer would mislead | LTV when churn is 0, burn multiple when ARR shrank |

- *Why:* if a function returns `None`, nobody downstream knows whether that means "unknown", "irrelevant" or "broken". Each of those leads to a different action in diligence.

**Provenance propagation.**
- A calculated metric is only as trustworthy as its weakest input (ADR 0002; `weakest()` already exists in `models/common.py`).
- Example: CAC = verified S&M spend ÷ founder-claimed new customers → provenance **founder_claim**.

**Registry pattern.**
- One list in `metrics/registry.py` names every calculator, its inputs and which business models it applies to.
- Running "all metrics" means looping over the list. Adding metric 21 later means adding one entry, not editing a chain of `if`s.

**Golden values in tests.**
- Every expected number in the tests is worked out *by hand*, with the arithmetic in a comment, never copied from what the code printed.
- Otherwise a bug and its test would simply agree with each other.

**Period arithmetic.**
- Intake allows `2026-06` (month), `2026-Q2` (quarter), `2026` and `FY2026` (year).
- M2 needs to know that 2026-Q2 lasts 3 months, that 2026-05 comes just before 2026-06, and that "same month last year" for 2026-06 is 2025-06.
- A small `Period` helper handles this. Today's `series()` sorts periods as plain text, which would mis-order mixed formats.

## 4. Proposed design

### New files
```
src/ventureos/metrics/
  __init__.py
  periods.py      Period: parse "2026-Q2" → start month + length; previous(), same_month_last_year()
  result.py       MetricResult, MetricInput, MetricStatus (Pydantic)
  calculators.py  ~20 pure functions, grouped: revenue & growth · margins & cash · unit economics · retention · efficiency · valuation
  registry.py     the list of metrics: id, name, unit, required inputs, applicable business models, stage note
  engine.py       compute_all(venture, as_of=None) -> MetricsReport   (the stage function; shape matches ADR 0004)
tests/test_periods.py  tests/test_metrics.py
tests/fixtures/ventures/demo-saas/venture.yaml     synthetic seed-stage SaaS with a full set of numbers
tests/fixtures/people/demo-founder.yaml
docs/decisions/0005-metric-definitions.md          the definitions you settle in §6
```

### Changes to existing files
- **`models/venture.py`:**
  - Add three inputs to `KNOWN_FINANCIAL_INPUTS`: `expansion_mrr`, `contraction_mrr` and `churned_mrr`. NRR and GRR can't be calculated without them.
  - Add sign checks (decision 12).
- **`runs.py`:** `create_run` can write stage outputs (`metrics.json`) when it creates the folder. It still never writes to an existing folder.
- **`cli.py`:**
  - New command, `ventureos metrics <venture_dir>`, prints the metrics table without creating a run.
  - `ventureos run` now also runs the metrics stage.

### Data model
```python
class MetricInput(StrictModel):           # one number the metric used, copied with its label
    name: str; period: str | None; value: Decimal; unit: str
    provenance: Provenance; source: str | None

class MetricResult(StrictModel):
    metric: str                            # "cac_payback_months"
    status: MetricStatus                   # ok | missing_inputs | not_applicable | invalid_inputs | not_meaningful
    value: Decimal | None                  # unrounded; set only when status == ok
    unit: str                              # "USD", "pct", "ratio", "months", "count"
    period: str | None                     # the period the value describes
    formula: str                           # "CAC ÷ (ARPA × gross margin)"
    inputs: list[MetricInput]              # every number used, including other metrics' results
    provenance: Provenance                 # weakest(inputs); UNKNOWN unless status == ok
    missing: list[str] = []                # e.g. ["cash_balance"]
    flags: list[str] = []                  # e.g. "small sample: fewer than 20 customers"
    reason: str | None                     # plain-English explanation for any non-ok status
```

### How data flows
`venture.yaml` → intake (M1) → `VentureProfile` → `compute_all()` → `MetricsReport` (a list of `MetricResult`) → `runs/<id>/metrics.json`, plus a table in the terminal.

Some metrics use other metrics. For example, LTV uses churn and gross margin. The registry lists metrics in dependency order, and each calculator receives the results computed so far, so nothing is ever calculated twice in two different ways.

### The 20 metrics and their inputs
| # | Metric | Formula (summary) | Inputs |
|---|---|---|---|
| 1 | MRR | reported | `mrr` |
| 2 | ARR | MRR × 12 | `mrr` |
| 3 | MoM growth | MRR(m) ÷ MRR(m−1) − 1 | `mrr` for two consecutive months |
| 4 | YoY growth | value(p) ÷ value(p − 1 year) − 1 | `mrr` or `revenue` one year apart |
| 5 | CAGR | (end ÷ start)^(1/years) − 1 | `mrr` or `revenue` ≥ 1 year apart; start > 0 |
| 6 | Gross margin | (revenue − COGS) ÷ revenue | `revenue` + `cogs`, or reported `gross_margin` |
| 7 | Net burn | reported, per month | `monthly_net_burn` |
| 8 | Runway | cash ÷ net burn | `cash_balance`, `monthly_net_burn` |
| 9 | CAC | S&M spend ÷ new customers | `sales_marketing_spend`, `new_customers` |
| 10 | LTV | ARPA × gross margin ÷ monthly logo churn | `mrr`, `customers`, #6, #13 |
| 11 | LTV:CAC | LTV ÷ CAC | #10, #9 |
| 12 | CAC payback | CAC ÷ (ARPA × gross margin) | #9, #6, `mrr`, `customers` |
| 13 | Logo churn (monthly) | churned ÷ customers at start, per month | `customers`, `new_customers`, `churned_customers` |
| 14 | GRR | (start MRR − contraction − churned MRR) ÷ start MRR | `mrr` (previous period), `contraction_mrr`, `churned_mrr` |
| 15 | NRR | (start MRR + expansion − contraction − churned MRR) ÷ start MRR | as #14, plus `expansion_mrr` |
| 16 | Burn multiple | net burn in period ÷ net new ARR in period | `monthly_net_burn`, `mrr` at start and end |
| 17 | Rule of 40 | YoY revenue growth % + FCF margin % | #4, `revenue`, `monthly_net_burn` |
| 18 | Pre-money | reported | `pre_money` on the raise or round |
| 19 | Post-money | pre-money + investment | `pre_money`, `amount` / `target_amount` |
| 20 | Investor ownership / dilution | investment ÷ post-money; founder stake after | #19, plus `equity_pct` if present |

**A trick worth knowing (#13).**
- Customers at the *start* of a period don't need their own input. They follow from the period's own numbers: start = end − new + churned.
- Example: 14 at the end, 2 new, 1 churned → 13 at the start.
- This means churn can be calculated from a single period of data.

### Example output: Akro (real data, pre-seed)
```
$ uv run ventureos metrics data/ventures/akro
  MRR               missing_inputs   needs: mrr
  Runway            missing_inputs   needs: cash_balance, monthly_net_burn
  CAC               missing_inputs   needs: sales_marketing_spend, new_customers
  Post-money        missing_inputs   needs: pre_money (round: pre_seed 2026-06-30, USD 700,000 founder_claim)
  Rule of 40        missing_inputs   needs: revenue, monthly_net_burn   [note: rarely meaningful at pre-seed]
  ...
✓ Akro: 0 calculated, 20 missing inputs, 0 not applicable
```
That output says, precisely, that **nothing about Akro's economics can yet be calculated from evidence**. It's the right answer, and in M9 it becomes the list of diligence questions.

### Example output: synthetic `demo-saas` (seed, every input present)
```
  ARR               USD 504,000     2026-10   founder_claim   MRR × 12
  Runway            12.0 months     2026-10   verified        cash ÷ net burn
  LTV:CAC           3.1             2026-10   founder_claim   LTV ÷ CAC        [flag: small sample: 14 customers]
  NRR               102.5%          2026-10   founder_claim   monthly window (not annual)
```

## 5. Options considered

**A. Where the maths lives**

| Option | Pros | Cons |
|---|---|---|
| **A1. Our own pure functions over `Decimal` (recommended)** | Exact; every definition is visible and documented in one place; no new dependency | We write about 20 small functions ourselves |
| A2. pandas / a finance library | Handy for time series | Uses floats (0.1 + 0.2 ≠ 0.3); each library defines metrics its own way; a large dependency for a few divisions |
| A3. Let the LLM calculate | No code to write | Breaks principle 2; it can't be tested and it invents numbers |

Why A1: the definitions *are* the product. Investors disagree on how to compute churn or CAC, so VentureOS has to state its own definitions, and code we own is the clearest place to state them.

**B. When a metric can't be calculated**

| Option | Pros | Cons |
|---|---|---|
| **B1. Return a result with a status and a reason (recommended)** | Downstream code and the memo can tell missing, irrelevant and broken apart; feeds gap detection | Slightly larger result objects |
| B2. Return `None` / leave it out | Simplest | "Unknown" and "irrelevant" look the same, and the gap is lost |
| B3. Raise an exception | Loud | One missing number would stop the whole pipeline, which at pre-seed is the normal case |

**C. Which period to report**

| Option | Pros | Cons |
|---|---|---|
| **C1. Latest available period by default, with an optional `as_of` argument (recommended)** | Simple output; M7 can still request any period, because the functions take `as_of` | No full history table in M2 |
| C2. Every metric for every period | Rich history | Large noisy output, and mostly unnecessary before M7 |

## 6. Decisions for you
Reply with the numbers you disagree with, or with **"accept all recommendations"**. Most of these settle the open definitions in architecture §10. Each one is a choice investors genuinely disagree on, so there is no single "correct" answer. What matters is choosing one, writing it down, and applying it consistently.

1. **Churn basis.** Report **monthly logo churn** as the base number, and show the annualised figure next to it using compounding (7.7% monthly → 61.7% annual). Revenue churn is covered by GRR/NRR (#14–15).
   *Recommendation: yes.* Monthly is what early-stage companies can actually measure, and compounding avoids the 7.7% × 12 = 92% error.

2. **CAC loading.** Use **fully loaded, blended CAC**: *all* sales & marketing cost (including salaries) ÷ *all* new customers.
   *Recommendation: yes.* It's the conservative VC convention, and it matches our existing input (`sales_marketing_spend` is defined as the total). "Paid-only CAC" makes a company look cheaper to grow than it is.

3. **LTV when churn is 0.** Return `not_meaningful` with the reason "no churn observed — LTV would be infinite". Don't apply an arbitrary cap such as "assume 5 years".
   *Recommendation: yes.* A cap is an invented assumption dressed up as a calculation. Zero churn over a few months with a handful of customers is itself worth flagging.

4. **Burn multiple when ARR didn't grow.**
   - Net new ARR ≤ 0 → `not_meaningful`, plus the flag "burning cash while ARR is flat or shrinking".
   - Net burn ≤ 0 (cash-generative) → `not_applicable`.
   *Recommendation: yes.*

5. **Rule of 40 margin.** Use **free-cash-flow margin, approximated from net burn**: −(monthly net burn × 12) ÷ annual revenue. Combine it with **YoY revenue growth**.
   *Recommendation: yes.* We don't collect EBITDA, and adding a profit input just for this metric is premature. Burn is what early-stage investors actually look at. The formula text will say "FCF margin approximated from net burn".

6. **NRR / GRR window.**
   - Use the "MRR bridge" over whatever period the founder supplies (start MRR, expansion, contraction, churned MRR).
   - Label the window ("monthly NRR, 2026-10"), and call it *annual* only when the window really is 12 months.
   - Never annualise it automatically.
   - Add the three new inputs `expansion_mrr`, `contraction_mrr` and `churned_mrr`.
   *Recommendation: yes.* Annual cohort NRR is the gold standard, but it needs per-customer data that early-stage companies rarely share. Silently annualising a monthly 102.5% into 134% would overstate it.

7. **Stage relevance.**
   - Business-model mismatches → `not_applicable`. For example, MRR, ARR, churn, LTV, GRR and NRR need a recurring model: `b2b_saas`, `consumer_subscription` or `enterprise_licence`.
   - **Stage never hides a number.** If the inputs exist, calculate the metric and attach a note such as "Rule of 40 is rarely meaningful before Series A".
   *Recommendation: yes.* Principle 1 says show what we know. Deciding whether a number is *good* for the stage is judgement, which belongs in M3 and later (see Out of scope).

8. **Is Akro's `enterprise_licence` model recurring?** Treat enterprise licences as recurring, so subscription metrics apply.
   *Recommendation: yes.* Most AI enterprise licences are annual and renew, and the business model is already labelled as an inference. If it later turns out to be per-document pricing, the business model changes and the metrics follow automatically.

9. **Where the synthetic test venture lives.** `tests/fixtures/ventures/demo-saas/`, named "Demo SaaS (synthetic)", not in `data/ventures/`.
   *Recommendation: yes.* `data/` is for real companies. A fictional company sitting next to real ones could one day be mistaken for real evidence. The CLI still works on it: `uv run ventureos metrics tests/fixtures/ventures/demo-saas`.

10. **Gross margin given both ways.** If the founder gives a `gross_margin` figure *and* revenue + COGS:
    - the calculated figure wins;
    - a difference of more than 1 percentage point adds the flag "reported gross margin 82% ≠ calculated 80%".
    *Recommendation: yes.* Founders often quote an optimistic margin. A mismatch between their headline number and their own figures is exactly what an analyst wants to see.

11. **SAFEs and convertible notes.** In M2, calculate valuation and dilution for **priced equity rounds only**. For a SAFE or a convertible note, return `not_applicable` with the reason "conversion maths not yet supported".
    *Recommendation: yes.* SAFE conversion depends on the valuation cap, the discount, pre- vs post-money SAFE terms and the next round, and the brief lists it as "later". Akro's instrument is `unknown`, so its ownership will show as `missing_inputs` (no pre-money), not as a guess.

12. **Sign checks at intake.**
    - Counts and most currency inputs must be ≥ 0. A negative customer count becomes an intake *error*.
    - `monthly_net_burn` may be negative, meaning the company generated cash.
    - *Why the exception:* a cash-generating company has negative burn. Recording that honestly beats forcing a separate "profit" input.
    *Recommendation: yes.* This tightens M1's validation, which today accepts `customers: -5`.

13. **Small-sample flag.** Flag churn, LTV, LTV:CAC and CAC when the denominator is fewer than **20 customers**.
    *Recommendation: yes, with 20 as the threshold.* One churned customer out of 13 already swings churn by 7.7 points. The threshold is a judgement call, and it will be written down in ADR 0005.

## 7. Out of scope
- **Judging whether a number is good**, e.g. "NRR 102% is weak for Series A". Benchmarks, `config/stage_profiles.yaml` and stage expectations come in M3 and later.
- **Currency conversion.** Inputs in mixed currencies → `invalid_inputs`.
- SAFE / convertible-note conversion, option pools, liquidation preferences, cap tables.
- Company-type-specific metrics: GMV, take rate, ARPU, DAU/MAU, cohort retention, contribution margin, revenue multiples.
- Cohort-based (per-customer) NRR.
- Full metric history over time (C2). That's for M7.
- **Adding numbers to Akro.** Its data file stays as it is. The illustrative numbers in this briefing never enter it.
- LLMs, web research, the evidence ledger.

## 8. Definition of done
- [ ] `uv run pytest`: all tests pass, the 45 existing plus the new ones.
- [ ] `uv run ventureos validate data/ventures/akro` still passes, with the same two warnings.
- [ ] `uv run ventureos metrics data/ventures/akro` shows all 20 metrics, each with a status and a reason. None crash.
- [ ] `uv run ventureos metrics tests/fixtures/ventures/demo-saas` calculates all 20, each matching a hand-worked value.
- [ ] `uv run ventureos run data/ventures/akro` writes `metrics.json` into the new run folder; `stages_completed` is `["intake", "metrics"]`.
- [ ] Tests for **every** calculator covering:
  - **normal inputs**, with golden values;
  - **edge cases**: zero churn, zero revenue, zero or negative burn, ARR flat or shrinking, exactly 12 months for CAGR, start value 0 for CAGR, a single data point for growth, mixed period lengths;
  - **bad inputs**: currency mismatch, negative counts, gross margin > 100%, missing previous period, quarter vs month mismatch;
  - **provenance propagation**: verified + founder_claim → founder_claim.
- [ ] `periods.py` tests: parse, previous period, same month last year, month counts, ordering of mixed formats.
- [ ] Docs:
  - ADR `0005-metric-definitions.md` records every answer from §6;
  - `stack-and-architecture.md` §4, §8 and §10 are updated;
  - the README gets the new command;
  - the milestone `summary.md` is written.

## 9. Risks / open questions
- **Definitions vary between investors.** A founder may report "NRR 120%" calculated differently from ours. *Mitigation:* every result shows its formula, and ADR 0005 is the reference. M3 will be able to record "founder-reported NRR" and "VentureOS-calculated NRR" side by side.
- **Mixed periods.** Founders mix monthly, quarterly and annual numbers. M2 only combines inputs whose periods line up, and returns `invalid_inputs` with a clear reason otherwise. Some numbers that could be pro-rated won't be. That's deliberately conservative.
- **The "latest period" can differ between metrics.** For example, MRR is known for October but burn only for Q3. Every result states its own period, so nothing is mixed silently, but the table can show different periods side by side.
- **`Decimal` and fractional powers.** CAGR needs (end/start)^(1/years). Python's `Decimal` supports this to 28 significant digits. Rounding happens only for display, never in stored values.
- **`metrics.json` stores numbers as strings** (`"504000"`), so the exact `Decimal` values survive. Anything that later reads the file must convert them back. This will be documented.
