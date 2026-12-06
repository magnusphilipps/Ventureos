# 0005 — Metric definitions for the calculator

**Date:** 2026-12-06 · **Status:** accepted (M2 briefing, decisions 1–13, all accepted by the owner)

**Context.** Investors define the same metric in different ways. "Churn" can be monthly or annual, by customer or by revenue. "CAC" can include salaries or only ad spend. A calculator has to pick one definition per metric, write it down, and apply it everywhere. Otherwise two numbers with the same name can't be compared.

**Decision.** VentureOS uses these definitions (code: `src/ventureos/metrics/`):

| Topic | Definition | Why |
|---|---|---|
| Result statuses | `ok`, `missing_inputs`, `not_applicable`, `invalid_inputs`, `not_meaningful`, each with a plain-English `reason` | "Unknown", "irrelevant" and "broken" lead to different diligence actions |
| Provenance | A metric takes the weakest provenance of all its inputs, including other metrics it uses | ADR 0002 |
| Churn (1) | Monthly **logo** churn = churned ÷ customers at start, where start = end − new + churned. Longer periods are converted to a monthly rate by compounding. The annual figure is shown as 1 − (1 − monthly)^12 | Monthly is what early companies can measure; compounding avoids the "7.7% × 12 = 92%" error |
| CAC (2) | **Fully loaded, blended**: all sales & marketing cost ÷ all new customers | The conservative VC convention; paid-only CAC flatters growth efficiency |
| LTV (3) | MRR per customer × gross margin ÷ monthly logo churn. Zero churn → `not_meaningful`, never a capped estimate | A cap would be an invented assumption |
| Burn multiple (4) | Net burn in a period ÷ net new ARR in the same period. Net new ARR ≤ 0 → `not_meaningful` plus a flag; net burn ≤ 0 → `not_applicable` | Dividing by zero or a negative growth figure produces nonsense |
| Rule of 40 (5) | YoY revenue growth % + FCF margin %, where FCF margin ≈ −(monthly net burn × 12) ÷ annualised revenue | We don't collect EBITDA; burn is what early-stage investors watch |
| NRR / GRR (6) | The MRR bridge over whatever period is supplied: (start MRR [+ expansion] − contraction − churned MRR) ÷ start MRR. Start MRR is the MRR at the end of the month before the period. The window is labelled, never annualised | Cohort NRR needs per-customer data early companies rarely share |
| Applicability (7) | MRR, ARR, MoM growth, churn, LTV, LTV:CAC, CAC payback, GRR, NRR and burn multiple need a recurring business model. Stage never hides a value; it only adds a `stage_note` | Showing what we know is principle 1; judging it is for later milestones |
| Recurring models (8) | `b2b_saas`, `consumer_subscription`, `enterprise_licence` | Enterprise licences usually renew annually |
| Gross margin (10) | Calculated from revenue and COGS where possible; the company's reported figure otherwise. A gap of more than 1 percentage point is flagged | A headline figure that disagrees with the company's own accounts is worth seeing |
| Valuation (11) | Priced equity only: post = pre + investment; investor share = investment ÷ post; existing holders × (1 − investor share). SAFEs and convertible notes → `not_applicable`. Unknown instrument → treated as equity and flagged | SAFE conversion depends on caps, discounts and the next round |
| Signs (12) | Inputs must be ≥ 0, except `monthly_net_burn` (negative = cash-generative) and `gross_margin` (negative = loss-making delivery; maximum 100). Funding amounts ≥ 0; equity 0–100 | A negative customer count is a data error |
| Small samples (13) | Churn (customers at start), CAC (new customers) and metrics built on them are flagged below **20** | One customer out of 13 moves churn by 7.7 points |
| Periods | Flows (revenue, spend, new customers…) combine only over identical periods. Point values (MRR, cash, customers) combine with anything ending in the same month. Fiscal years combine only with the same fiscal year. Otherwise → `invalid_inputs` | Never silently mix a quarter with a month |
| Which period | Each metric uses the latest period where all its inputs line up, up to an optional `as_of` | Simple output; history comes with M7 |
| Currencies | Mixed currencies → `invalid_inputs`. No FX conversion | FX rates would be a new, unsourced input |
| Exactness | `Decimal` throughout; rounding only for display; JSON stores numbers as strings | 0.1 + 0.2 must equal 0.3 |

**Consequences.**
- A founder's "NRR 120%" may be calculated differently from ours. Each `MetricResult` shows its formula, so the difference is visible. From M3, founder-reported and VentureOS-calculated figures can sit side by side.
- Some numbers that could be pro-rated (a quarter of spend against a month of customers) are refused rather than guessed.
- Changing a definition later means changing this note and the matching tests together.
