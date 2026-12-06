"""The list of metrics VentureOS calculates, in the order they are computed.

Order matters: a metric may use the results of metrics listed above it
(LTV uses churn and gross margin). Adding metric 21 means adding one entry
here and one function in calculators.py.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ventureos.models import Stage

from . import calculators as c

PRE_SEED_AND_SEED = (Stage.PRE_SEED, Stage.SEED)


@dataclass(frozen=True)
class MetricSpec:
    id: str
    name: str
    unit: str                      # default unit; currency metrics use the input's currency
    formula: str
    fn: Callable[[c.Context], c.Outcome]
    recurring_only: bool = False   # decision 7: needs a recurring-revenue business model
    stage_notes: dict[Stage, str] = field(default_factory=dict)  # context only; never hides a value


def _note(stages: tuple[Stage, ...], text: str) -> dict[Stage, str]:
    return {s: text for s in stages}


REGISTRY: list[MetricSpec] = [
    # 1–5 revenue and growth
    MetricSpec("mrr", "MRR", "currency", "reported monthly recurring revenue", c.mrr, recurring_only=True),
    MetricSpec("arr", "ARR", "currency", "MRR × 12", c.arr, recurring_only=True),
    MetricSpec("mom_growth", "MoM growth", "pct", "MRR(m) ÷ MRR(m − 1) − 1", c.mom_growth, recurring_only=True),
    MetricSpec("yoy_growth", "YoY growth", "pct", "value(p) ÷ value(p − 1 year) − 1", c.yoy_growth),
    MetricSpec("cagr", "CAGR", "pct", "(end ÷ start)^(1/years) − 1", c.cagr),
    # 6–8 margins and cash
    MetricSpec("gross_margin", "Gross margin", "pct", "(revenue − COGS) ÷ revenue", c.gross_margin),
    MetricSpec("net_burn", "Net burn", "currency", "reported average net cash outflow per month", c.net_burn),
    MetricSpec("runway", "Runway", "months", "cash ÷ monthly net burn", c.runway),
    # 9–13 unit economics and churn
    MetricSpec("cac", "CAC", "currency", "all sales & marketing spend ÷ all new customers (fully loaded, blended)",
               c.cac),
    MetricSpec("logo_churn", "Logo churn (monthly)", "pct", "churned ÷ customers at start", c.logo_churn,
               recurring_only=True),
    MetricSpec("ltv", "LTV", "currency", "MRR per customer × gross margin ÷ monthly logo churn", c.ltv,
               recurring_only=True,
               stage_notes=_note((Stage.PRE_SEED,), "LTV relies on churn history most pre-seed companies don't yet have")),
    MetricSpec("ltv_cac", "LTV:CAC", "ratio", "LTV ÷ CAC", c.ltv_cac, recurring_only=True,
               stage_notes=_note((Stage.PRE_SEED,), "LTV relies on churn history most pre-seed companies don't yet have")),
    MetricSpec("cac_payback", "CAC payback", "months", "CAC ÷ (MRR per customer × gross margin)", c.cac_payback,
               recurring_only=True),
    # 14–17 retention and efficiency
    MetricSpec("grr", "GRR", "pct", "(start MRR − contraction − churned MRR) ÷ start MRR", c.grr,
               recurring_only=True,
               stage_notes=_note((Stage.PRE_SEED,), "retention needs customers who have been paying for a while")),
    MetricSpec("nrr", "NRR", "pct", "(start MRR + expansion − contraction − churned MRR) ÷ start MRR", c.nrr,
               recurring_only=True,
               stage_notes=_note((Stage.PRE_SEED,), "retention needs customers who have been paying for a while")),
    MetricSpec("burn_multiple", "Burn multiple", "ratio", "net burn in period ÷ net new ARR in period",
               c.burn_multiple, recurring_only=True,
               stage_notes=_note((Stage.PRE_SEED,), "burn multiple is noisy before meaningful ARR exists")),
    MetricSpec("rule_of_40", "Rule of 40", "points",
               "YoY revenue growth % + FCF margin % (FCF margin approximated from net burn)", c.rule_of_40,
               stage_notes=_note(PRE_SEED_AND_SEED, "Rule of 40 is rarely meaningful before Series A")),
    # 18–20 valuation
    MetricSpec("pre_money", "Pre-money", "currency", "reported", c.pre_money),
    MetricSpec("post_money", "Post-money", "currency", "pre-money + investment", c.post_money),
    MetricSpec("investor_ownership", "Investor ownership", "pct",
               "investment ÷ post-money; existing holders are diluted by the same share", c.investor_ownership),
]
