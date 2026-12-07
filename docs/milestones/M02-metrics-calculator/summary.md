# M2 — Metrics & Valuation Calculator: Summary

**Status:** complete · **Date:** 2026-12-07 · **Commit:** 26b0a7b (build), fbb8f25 (fixes)
*Briefing: [briefing.md](briefing.md), approved with all 13 recommendations. Definitions: [ADR 0005](../../decisions/0005-metric-definitions.md).*

## 1. What was built
- **20 calculators**, from MRR and ARR to valuation and dilution, using exact `Decimal` maths and no LLM.
- **Every result explains itself:**
  - the value, the formula, and the exact inputs and periods used;
  - how far it can be trusted: the weakest provenance among its inputs.
- **Reasons instead of blanks.** When a metric can't be calculated, the result says why:
  - `missing_inputs`, naming exactly what's missing;
  - `not_applicable`;
  - `invalid_inputs`;
  - `not_meaningful`.
- **Warnings next to the numbers:**
  - small samples (fewer than 20 customers);
  - a reported gross margin that disagrees with the calculated one;
  - inputs from different periods combined in one metric;
  - a retention window shorter than a year;
  - stage notes that add context without hiding the value.
- **A new command:**
  - `ventureos metrics` prints the table;
  - `--as-of 2026-09` looks back in time;
  - `--json` gives the full machine-readable report.
- **`ventureos run` now saves `metrics.json`** in each new run folder.
- **Stricter intake.** Negative customer counts, revenue or cash are now errors. Three new inputs, for the MRR bridge: `expansion_mrr`, `contraction_mrr` and `churned_mrr`.
- **A synthetic test company**, *Demo SaaS*, with a full set of numbers. It lives in `tests/fixtures/`, kept apart from real companies.

## 2. Try it
```bash
uv run pytest                                              # 174 passed in ~0.5s
uv run ventureos metrics tests/fixtures/ventures/demo-saas
#   ARR                  USD 504,000        2026-10  founder_claim  MRR × 12
#   Runway               12.0 months        2026-09  verified       cash ÷ monthly net burn
#   LTV:CAC              3.12               2026-10  founder_claim  LTV ÷ CAC
#                        flag: small sample: 2 new customers
#   ✓ Demo SaaS (synthetic): 20 ok
uv run ventureos metrics data/ventures/akro
#   Runway               missing_inputs     needs: cash_balance, monthly_net_burn
#   Pre-money            missing_inputs     the pre_seed round announced 2026-06-30 has no pre-money valuation
#   ✓ Akro: 20 missing inputs
uv run ventureos metrics tests/fixtures/ventures/demo-saas --as-of 2026-09   # MRR 40,000; MoM growth needs 2026-08
uv run ventureos run data/ventures/akro                    # new run folder now includes metrics.json
```
**To watch the rules work:** in `tests/fixtures/ventures/demo-saas/venture.yaml`, change the 2026-10 `churned_customers` from `1` to `0` and run `metrics` again.
- Logo churn becomes 0%.
- LTV becomes `not_meaningful`: "no churn observed: LTV would be infinite".

Then change it back.

## 3. How it works (read in this order)

**`src/ventureos/metrics/periods.py`: when is a number?**
- Every period is placed on one continuous month scale, so comparisons are integer maths. 2026-Q2 ends at the same month as 2026-06.
- `lines_up()` holds the rule for combining inputs:
  ```python
  if a_is_flow and b_is_flow:
      return a == b                      # revenue and COGS must cover the same period
  return a.end_index == b.end_index      # cash at 2026-09 lines up with burn for 2026-Q3
  ```
- A *flow* is an amount over a period (revenue). A *point* is a level at the period's end (cash). `POINT_INPUTS` in `models/venture.py` says which inputs are points.

**`src/ventureos/metrics/result.py`: what comes out.**
- `MetricStatus` has five values.
- `MetricResult`'s validator enforces three rules:
  - only an `ok` result may carry a value;
  - every other status must give a `reason`;
  - a result without a value has provenance `unknown`.
- `extra_values` holds secondary figures, such as annualised churn or a founder's stake after the round.
- `MetricsReport` is the list of results for one venture.

**`src/ventureos/metrics/calculators.py`: the 20 functions.**
- Each calculator takes a `Context` (the venture's inputs, plus results computed so far) and returns an `Outcome`.
- Small helpers keep each calculator short:
  - `find_aligned()` returns the latest period where all of a metric's inputs line up, or explains why none does;
  - `deps()` fetches earlier metrics;
  - `same_currency()` refuses mixed currencies.
- The churn calculator shows the "start = end − new + churned" trick, and compounding:
  ```python
  start = end.value - new.value + churned.value   # customers at the start of the period
  monthly = ONE - (ONE - period_rate) ** (ONE / Decimal(p.months))
  annual = ONE - (ONE - monthly) ** 12
  ```

**`src/ventureos/metrics/registry.py`: the list.**
- Each metric is one line: id, name, unit, formula text, function, whether it needs recurring revenue, and its stage notes.
- The order matters. LTV is listed after churn and gross margin because it uses them.

**`src/ventureos/metrics/engine.py`: the stage.**
- `compute_all(venture, as_of)` loops over the registry and applies the business-model rule.
- It stamps each result's provenance:
  ```python
  provenance=weakest(*(i.provenance for i in o.inputs)) if is_ok else Provenance.UNKNOWN,
  ```

**`runs.py` and `cli.py`.**
- `create_run()` accepts `outputs`, such as `{"metrics.json": ...}`, and writes them while the folder is being created. It never writes to the folder again.
- The CLI only formats. All the logic stays in the library.

## 4. Design decisions made
All 13 decisions in the briefing were accepted as recommended and are recorded in [ADR 0005](../../decisions/0005-metric-definitions.md).

**Settled during the build** (not spelled out in the briefing; each one errs on the conservative side):

| Decision | Why |
|---|---|
| A round with an **unknown instrument** is treated as priced equity, with a flag | Refusing would block every early round we read about in the press. The flag keeps the assumption visible |
| **Runway when not burning** → `not_applicable` | The briefing said "a status, not infinity"; this is the same rule as burn multiple (decision 4) |
| **Inputs without a period** → `invalid_inputs` | A number that can't be placed in time can't be combined safely |
| **"Latest" = the latest period where all inputs line up** | Taking each input's latest separately would silently mix periods. Every result states its own period, so nothing is hidden |
| **Gross margin ≤ 100; equity 0–100; funding amounts ≥ 0** at intake | Extends decision 12 to the other numbers that can't be negative or above 100% |
| **Founder equity counts toward investor ownership's provenance** | This keeps the ownership label conservative: weaker, never stronger |
| **Derived metrics inherit their key flags** (LTV inherits churn's small-sample flag; payback inherits CAC's), but not every flag | The first version copied all flags and the output became noise |
| **Missing lists are complete.** LTV and payback also list `mrr` and `customers` (fixed in `fbb8f25`) | These lists become founder questions in M9, and asking one question at a time wastes a round trip |
| Added `--as-of` and `--json` to the CLI, and the unit `points` for Rule of 40 | Cheap, and they make the output testable and inspectable |

**Small differences from the briefing's examples.**
- The Demo SaaS numbers differ slightly from the briefing's illustrations. For example, runway is 201,600 ÷ 16,800 for 2026-09, rather than 600k ÷ 50k. They were chosen so every metric has a round, hand-checkable answer.
- The Akro run committed in `df5bcf1` was made before the missing-list fix. Runs are never edited (ADR 0003), so its `metrics.json` keeps the shorter lists.

## 5. Tests
**174 tests in about 0.5 s** (45 before M2):

| File | Tests |
|---|---|
| `test_periods.py` | 24 |
| `test_metrics.py` | 105 |
| `test_models.py` | 26 |
| `test_intake.py` | 19 |

**Golden values.** All 20 Demo SaaS metrics are checked against values worked out by hand, with the arithmetic in a comment, together with their unit, period and provenance.

**Normal inputs:**
- growth on MRR and on revenue;
- quarterly burn against month-end cash;
- annual, quarterly and monthly retention windows;
- the latest round chosen by date;
- `as_of` looking back in time.

**Edge cases:**
- zero churn;
- zero revenue, and growth from zero;
- negative and zero burn;
- ARR flat or shrinking;
- CAGR over exactly 12 months (equals YoY) and over 18 months;
- a single data point;
- the small-sample threshold at 19 vs 20;
- negative gross margin;
- 0 customers at the start or end of a period.

**Bad inputs:**
- mixed currencies;
- periods that don't line up;
- inputs without a period;
- more customers churned than existed;
- more MRR lost than existed;
- negative counts and gross margin above 100% (now intake errors);
- a bad `--as-of`;
- unsafe output file names in run folders.

**Provenance:** verified + founder_claim gives founder_claim; all-verified stays verified; a derived metric takes the weakest of its dependencies.

**Golden case:** Akro gives 20 × `missing_inputs`, each with a reason. LTV, LTV:CAC and payback list `mrr` and `customers`.

## 6. What you should now understand
1. **A metric is a claim, not just a number.** "LTV:CAC 3.12" means little on its own. The useful version is "3.12, from founder-claimed MRR and customers, a 13-customer base, and gross margin from a different period". VentureOS always carries the second version.
2. **Definitions are a choice.** Churn, CAC, NRR and the Rule of 40 are all defined differently by different investors. Writing ours down (ADR 0005) and showing the formula on every result matters more than which definition we picked.
3. **"Can't calculate" is information.** Akro's 20 `missing_inputs` results are an exact list of what to ask the founders. That's the first real output of gap detection.
4. **Pure functions and golden values.** Because the calculators have no hidden state, every one can be tested with a hand-built company and a hand-worked answer. When a test fails, either the code or the arithmetic in the comment is wrong. They can't both be wrong in the same way.
5. **Time is a data-modelling problem.** Most of the subtlety in M2 isn't the maths. It's knowing which numbers describe the same moment (flows vs points, months vs quarters, fiscal years).

## 7. Known limitations
- **Only the latest period is reported.** A full metric history over time is left for M7. The calculators already accept `as_of`, so M7 can ask for any period.
- **No benchmarks or judgement.** Whether NRR 102.5% is good for a seed company isn't assessed. `config/stage_profiles.yaml` still doesn't exist.
- **Not supported yet:** SAFE and convertible-note conversion, option pools, currency conversion, cohort NRR, and company-type metrics (GMV, take rate, DAU/MAU, ARPU).
- **Rule of 40 approximates FCF margin from net burn.** That's fine early on, but rough for profitable companies with large non-cash items.
- **The MRR bridge relies on the founder's own split** between expansion, contraction and churned MRR. Nothing reconciles it against the change in total MRR yet. A reconciliation check would be a good candidate for M3.
- `metrics.json` stores numbers as strings so they stay exact. Any reader must convert them back to `Decimal`.

## 8. What's next
**M3: Evidence Framework.** Run `/brief M3`.

What M2 revealed for M3:
- Each `MetricResult` is already shaped like an evidence item: a subject, a value, a provenance and a source trail. M3 should wrap it rather than duplicate it.
- M3 is the natural place for **founder-reported vs VentureOS-calculated** figures to sit side by side (e.g. the 82% vs 80% gross margin), and for a **reconciliation check on the MRR bridge**.
- Stage benchmarks (`stage_profiles.yaml`) remain unbuilt. M3's briefing should decide whether they belong there or in M7/M8.
