"""The 20 calculators. Each is a pure function: Context in, Outcome out.

Reading guide:
- `Context` gives a calculator the venture's inputs (filtered to `as_of`) and
  the results of metrics computed earlier in the registry order.
- Each calculator either returns `ok(...)`, or explains why it can't:
  `missing(...)`, `invalid(...)`, `meaningless(...)` or `not_applicable(...)`.
- All maths uses Decimal. Percentages are percentage points (7.5 = 7.5%).
- Definitions follow docs/decisions/0005-metric-definitions.md.

No calculator reads files, the clock or the network, so every one can be
tested with a hand-built venture and a hand-worked answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ventureos.models import POINT_INPUTS, Fact, FinancialInput, Instrument, VentureProfile
from ventureos.models.venture import BusinessModel

from .periods import Period, lines_up, month_index, month_label
from .result import MetricInput, MetricResult, MetricStatus

HUNDRED = Decimal(100)
TWELVE = Decimal(12)
ONE = Decimal(1)

SMALL_SAMPLE = 20                     # decision 13: flag customer-based metrics below this
GROSS_MARGIN_TOLERANCE = Decimal(1)   # decision 10: flag reported vs calculated gaps above 1 point

# Decision 8: enterprise licences count as recurring revenue.
RECURRING_MODELS = frozenset(
    {BusinessModel.B2B_SAAS, BusinessModel.CONSUMER_SUBSCRIPTION, BusinessModel.ENTERPRISE_LICENCE}
)


# --- What a calculator returns ------------------------------------------------------

@dataclass
class Outcome:
    status: MetricStatus
    value: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    inputs: list[MetricInput] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    reason: str | None = None
    formula: str | None = None        # overrides the registry formula when the basis varies
    extra_values: dict[str, Decimal] = field(default_factory=dict)


def ok(value: Decimal, unit: str, period: str | None, inputs: list[MetricInput], *,
       flags: list[str] | None = None, formula: str | None = None,
       extra: dict[str, Decimal] | None = None) -> Outcome:
    return Outcome(MetricStatus.OK, value, unit, period, inputs, flags=_dedupe(flags or []),
                   formula=formula, extra_values=extra or {})


def missing(*names: str, reason: str | None = None) -> Outcome:
    return Outcome(MetricStatus.MISSING_INPUTS, missing=list(names),
                   reason=reason or f"needs: {', '.join(names)}")


def invalid(reason: str, inputs: list[MetricInput] | None = None) -> Outcome:
    return Outcome(MetricStatus.INVALID_INPUTS, inputs=inputs or [], reason=reason)


def meaningless(reason: str, inputs: list[MetricInput] | None = None, flags: list[str] | None = None) -> Outcome:
    return Outcome(MetricStatus.NOT_MEANINGFUL, inputs=inputs or [], flags=_dedupe(flags or []), reason=reason)


def not_applicable(reason: str) -> Outcome:
    return Outcome(MetricStatus.NOT_APPLICABLE, reason=reason)


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


# --- What a calculator can read -----------------------------------------------------

Dated = tuple[Period, FinancialInput]


@dataclass
class Context:
    venture: VentureProfile
    as_of: Period | None = None
    results: dict[str, MetricResult] = field(default_factory=dict)

    @property
    def recurring(self) -> bool:
        return self.venture.business_model in RECURRING_MODELS

    def series(self, name: str) -> list[Dated]:
        """Every dated value of one input up to `as_of`, oldest first (mixed formats sort correctly)."""
        out = []
        for f in self.venture.financials:
            if f.name != name or f.period is None:
                continue
            p = Period.parse(f.period)
            if self.as_of is None or p.end_index <= self.as_of.end_index:
                out.append((p, f))
        return sorted(out, key=lambda pf: pf[0].sort_key())

    def has_undated(self, name: str) -> bool:
        return any(f.name == name and f.period is None for f in self.venture.financials)

    def at(self, name: str, period: Period) -> FinancialInput | None:
        """The value for exactly this period."""
        return next((f for p, f in self.series(name) if p == period), None)

    def level_at(self, name: str, end_index: int) -> FinancialInput | None:
        """A point value (e.g. MRR) at the end of a given month. A monthly
        figure is preferred over a quarterly one that ends in the same month."""
        hits = [(p, f) for p, f in self.series(name) if p.kind != "fiscal_year" and p.end_index == end_index]
        return min(hits, key=lambda pf: pf[0].months)[1] if hits else None


def inp(f: FinancialInput | Fact, name: str | None = None, period: str | None = None) -> MetricInput:
    """Copy an input, with its provenance, into a result."""
    return MetricInput(
        name=name or getattr(f, "name"),
        period=period if period is not None else getattr(f, "period", None),
        value=f.value, unit=f.unit, provenance=f.provenance, source=f.source,
    )


def from_metric(r: MetricResult) -> MetricInput:
    assert r.value is not None
    return MetricInput(name=f"metric:{r.metric}", period=r.period, value=r.value,
                       unit=r.unit, provenance=r.provenance)


def _absent(ctx: Context, *names: str) -> Outcome:
    """Explain why inputs can't be used: missing entirely, or present without a period."""
    undated = [n for n in names if ctx.has_undated(n)]
    if undated:
        return invalid(f"{', '.join(undated)} given without a period, so it can't be placed in time")
    return missing(*names)


def find_aligned(ctx: Context, anchor: str, others: list[str]) -> tuple[Period, dict[str, FinancialInput]] | Outcome:
    """The latest period of `anchor` where every other input lines up with it.

    Returns the period and the inputs, or an Outcome explaining what's missing
    or why the periods don't line up.
    """
    names = [anchor, *others]
    absent = [n for n in names if not ctx.series(n)]
    if absent:
        return _absent(ctx, *absent)

    for p, f in reversed(ctx.series(anchor)):
        found = {anchor: f}
        for o in others:
            hits = [(q, g) for q, g in ctx.series(o)
                    if lines_up(p, q, a_is_flow=anchor not in POINT_INPUTS, b_is_flow=o not in POINT_INPUTS)]
            if not hits:
                break
            found[o] = min(hits, key=lambda qg: qg[0].months)[1]
        else:
            return p, found

    have = "; ".join(f"{n}: {', '.join(str(p) for p, _ in ctx.series(n))}" for n in names)
    return invalid(f"the periods don't line up ({have})")


def same_currency(*facts: FinancialInput | Fact | MetricResult) -> str | Outcome:
    units = {f.unit for f in facts}
    if len(units) > 1:
        return invalid(f"currency mismatch ({', '.join(sorted(units))}); M2 does no currency conversion")
    return units.pop()


def deps(ctx: Context, *metric_ids: str) -> list[MetricResult] | Outcome:
    """Results of earlier metrics, or an Outcome explaining why one isn't available.

    Priority if several fail: invalid > not applicable > missing > not meaningful.
    """
    rs = [ctx.results[m] for m in metric_ids]
    failed = [r for r in rs if not r.ok]
    if not failed:
        return rs
    for status in (MetricStatus.INVALID_INPUTS, MetricStatus.NOT_APPLICABLE):
        for r in failed:
            if r.status == status:
                return Outcome(status, reason=f"depends on {r.name}: {r.reason}")
    missing_ones = [r for r in failed if r.status == MetricStatus.MISSING_INPUTS]
    if missing_ones:
        names = _dedupe([m for r in missing_ones for m in r.missing])
        return missing(*names, reason=f"depends on {', '.join(r.name for r in missing_ones)}; needs: {', '.join(names)}")
    r = failed[0]
    return meaningless(f"depends on {r.name}: {r.reason}", flags=r.flags)


def _pct_change(new: Decimal, old: Decimal) -> Decimal:
    return (new / old - ONE) * HUNDRED


def _small_sample(count: Decimal, what: str) -> list[str]:
    return [f"small sample: {count:,.0f} {what}"] if count < SMALL_SAMPLE else []


# =====================================================================================
# 1–5  Revenue and growth
# =====================================================================================

def mrr(ctx: Context) -> Outcome:
    s = ctx.series("mrr")
    if not s:
        return _absent(ctx, "mrr")
    p, f = s[-1]
    return ok(f.value, f.unit, str(p), [inp(f)])


def arr(ctx: Context) -> Outcome:
    s = ctx.series("mrr")
    if not s:
        return _absent(ctx, "mrr")
    p, f = s[-1]
    return ok(f.value * TWELVE, f.unit, str(p), [inp(f)])


def mom_growth(ctx: Context) -> Outcome:
    monthly = [(p, f) for p, f in ctx.series("mrr") if p.kind == "month"]
    if not monthly:
        if ctx.series("mrr"):
            return missing("mrr for two consecutive months",
                           reason="needs monthly MRR; only quarterly or annual MRR was given")
        return _absent(ctx, "mrr")
    p, f = monthly[-1]
    prev_p = p.previous()
    prev = ctx.at("mrr", prev_p)
    if prev is None:
        return missing(f"mrr for {prev_p}", reason=f"needs MRR for {prev_p} to compare with {p}")
    inputs = [inp(prev), inp(f)]
    cur = same_currency(prev, f)
    if isinstance(cur, Outcome):
        return cur
    if prev.value == 0:
        return meaningless(f"MRR was 0 in {prev_p}: growth from zero is undefined", inputs)
    return ok(_pct_change(f.value, prev.value), "pct", str(p), inputs)


def _yoy(ctx: Context, name: str) -> Outcome:
    """Growth of the latest value of `name` against the same period one year earlier."""
    s = ctx.series(name)
    if not s:
        return _absent(ctx, name)
    p, f = s[-1]
    earlier_p = p.shift_years(-1)
    earlier = ctx.at(name, earlier_p)
    if earlier is None:
        return missing(f"{name} for {earlier_p}", reason=f"needs {name} for {earlier_p} to compare with {p}")
    inputs = [inp(earlier), inp(f)]
    cur = same_currency(earlier, f)
    if isinstance(cur, Outcome):
        return cur
    if earlier.value == 0:
        return meaningless(f"{name} was 0 in {earlier_p}: growth from zero is undefined", inputs)
    return ok(_pct_change(f.value, earlier.value), "pct", str(p), inputs,
              formula=f"{name}({p}) ÷ {name}({earlier_p}) − 1")


def _bases(ctx: Context) -> list[str]:
    """Growth is measured on MRR for recurring models, falling back to revenue."""
    return [b for b in (["mrr"] if ctx.recurring else []) + ["revenue"] if ctx.series(b)]


def yoy_growth(ctx: Context) -> Outcome:
    attempts = [_yoy(ctx, b) for b in _bases(ctx)]
    for o in attempts:
        if o.status == MetricStatus.OK:
            return o
    if attempts:
        return attempts[0]
    if ctx.recurring:
        return missing("mrr or revenue", reason="needs MRR or revenue for two periods one year apart")
    return _absent(ctx, "revenue")


def _cagr(ctx: Context, name: str) -> Outcome:
    s = ctx.series(name)
    p, f = s[-1]
    earlier = [(q, g) for q, g in s if q.kind == p.kind and p.end_index - q.end_index >= 12]
    if not earlier:
        return missing(f"{name} at least one year before {p}",
                       reason=f"CAGR needs two {name} values at least one year apart; the latest is {p}")
    q, g = earlier[0]  # the earliest comparable value gives the longest window
    inputs = [inp(g), inp(f)]
    cur = same_currency(g, f)
    if isinstance(cur, Outcome):
        return cur
    if g.value <= 0:
        return meaningless(f"{name} was {g.value} in {q}: CAGR is undefined when the start value is 0", inputs)
    years = Decimal(p.end_index - q.end_index) / TWELVE
    value = ((f.value / g.value) ** (ONE / years) - ONE) * HUNDRED
    return ok(value, "pct", str(p), inputs,
              formula=f"({name}({p}) ÷ {name}({q}))^(1/{years.normalize()} years) − 1")


def cagr(ctx: Context) -> Outcome:
    attempts = [_cagr(ctx, b) for b in _bases(ctx)]
    for o in attempts:
        if o.status == MetricStatus.OK:
            return o
    if attempts:
        return attempts[0]
    if ctx.recurring:
        return missing("mrr or revenue", reason="needs MRR or revenue for two periods at least one year apart")
    return _absent(ctx, "revenue")


# =====================================================================================
# 6–8  Margins and cash
# =====================================================================================

def gross_margin(ctx: Context) -> Outcome:
    """Calculated from revenue and COGS where possible; the company's own figure otherwise (decision 10)."""
    calculated: Outcome | None = None
    if ctx.series("revenue") and ctx.series("cogs"):
        found = find_aligned(ctx, "revenue", ["cogs"])
        if isinstance(found, Outcome):
            calculated = found
        else:
            p, f = found
            rev, cogs = f["revenue"], f["cogs"]
            inputs = [inp(rev), inp(cogs)]
            cur = same_currency(rev, cogs)
            if isinstance(cur, Outcome):
                calculated = cur
            elif rev.value == 0:
                calculated = meaningless(f"no revenue in {p}: gross margin is undefined", inputs)
            else:
                value = (rev.value - cogs.value) / rev.value * HUNDRED
                flags = []
                reported = ctx.at("gross_margin", p)
                if reported is not None and abs(reported.value - value) > GROSS_MARGIN_TOLERANCE:
                    flags.append(f"reported gross margin {reported.value:.1f}% ≠ calculated {value:.1f}% for {p}")
                return ok(value, "pct", str(p), inputs, flags=flags)

    reported_series = ctx.series("gross_margin")
    if reported_series:
        p, f = reported_series[-1]
        flags = [f"calculated margin unavailable: {calculated.reason}"] if calculated else []
        return ok(f.value, "pct", str(p), [inp(f)], flags=flags, formula="reported by the company")
    if calculated is not None:
        return calculated
    if ctx.has_undated("gross_margin"):
        return _absent(ctx, "gross_margin")
    absent = [n for n in ("revenue", "cogs") if not ctx.series(n)]
    return missing(*absent, reason=f"needs {' and '.join(absent)} for the same period, or a reported gross_margin")


def net_burn(ctx: Context) -> Outcome:
    s = ctx.series("monthly_net_burn")
    if not s:
        return _absent(ctx, "monthly_net_burn")
    p, f = s[-1]
    flags = [f"negative net burn: the company generated cash in {p}"] if f.value < 0 else []
    return ok(f.value, f.unit, str(p), [inp(f)], flags=flags)


def runway(ctx: Context) -> Outcome:
    found = find_aligned(ctx, "cash_balance", ["monthly_net_burn"])
    if isinstance(found, Outcome):
        return found
    p, f = found
    cash, burn = f["cash_balance"], f["monthly_net_burn"]
    cur = same_currency(cash, burn)
    if isinstance(cur, Outcome):
        return cur
    if burn.value <= 0:
        return not_applicable(f"the company isn't burning cash (net burn {burn.value} in {burn.period}), "
                              "so its runway doesn't run out")
    return ok(cash.value / burn.value, "months", str(p), [inp(cash), inp(burn)])


# =====================================================================================
# 9–13  Unit economics and churn
# =====================================================================================

def cac(ctx: Context) -> Outcome:
    """Fully loaded, blended CAC (decision 2): all S&M cost ÷ all new customers."""
    found = find_aligned(ctx, "sales_marketing_spend", ["new_customers"])
    if isinstance(found, Outcome):
        return found
    p, f = found
    spend, new = f["sales_marketing_spend"], f["new_customers"]
    inputs = [inp(spend), inp(new)]
    if new.value == 0:
        return meaningless(f"no new customers in {p}: CAC is undefined", inputs)
    return ok(spend.value / new.value, spend.unit, str(p), inputs,
              flags=_small_sample(new.value, "new customers"))


def logo_churn(ctx: Context) -> Outcome:
    """Monthly logo churn, with the compounded annual figure alongside (decision 1)."""
    found = find_aligned(ctx, "churned_customers", ["new_customers", "customers"])
    if isinstance(found, Outcome):
        return found
    p, f = found
    churned, new, end = f["churned_customers"], f["new_customers"], f["customers"]
    inputs = [inp(end), inp(new), inp(churned)]
    start = end.value - new.value + churned.value   # customers at the start of the period
    if start < 0:
        return invalid(f"inputs imply {start} customers at the start of {p} (end − new + churned)", inputs)
    if start == 0:
        return meaningless(f"no customers at the start of {p}: churn is undefined", inputs)
    if churned.value > start:
        return invalid(f"{churned.value} customers churned in {p} but only {start} existed at its start", inputs)
    period_rate = churned.value / start
    # A rate over n months, converted to the equivalent monthly rate by compounding.
    monthly = ONE - (ONE - period_rate) ** (ONE / Decimal(p.months))
    annual = ONE - (ONE - monthly) ** 12
    formula = "churned ÷ customers at start (start = end − new + churned)"
    if p.months > 1:
        formula += f", converted from a {p.months}-month rate to a monthly rate by compounding"
    return ok(monthly * HUNDRED, "pct", str(p), inputs, formula=formula,
              flags=_small_sample(start, "customers at start of period"),
              extra={"annualised_pct": annual * HUNDRED})


def _with_arpa_needs(o: Outcome, ctx: Context) -> Outcome:
    """When a dependency is missing, also list what revenue per customer would need,
    so the founder gets one complete list of questions instead of one at a time."""
    if o.status != MetricStatus.MISSING_INPUTS:
        return o
    extra = [n for n in ("mrr", "customers") if not ctx.series(n) and n not in o.missing]
    if not extra:
        return o
    names = o.missing + extra
    head = (o.reason or "").split("; needs:")[0]
    return missing(*names, reason=f"{head} and on revenue per customer (MRR ÷ customers); needs: {', '.join(names)}")


def _arpa(ctx: Context, at: Period | None) -> tuple[Decimal, str, list[MetricInput]] | Outcome:
    """Average MRR per customer at the end of `at` (or the latest aligned month)."""
    if at is None:
        found = find_aligned(ctx, "mrr", ["customers"])
        if isinstance(found, Outcome):
            return found
        _, f = found
        m, c = f["mrr"], f["customers"]
    else:
        m, c = ctx.level_at("mrr", at.end_index), ctx.level_at("customers", at.end_index)
        gaps = [f"{n} for {at.end_label}" for n, v in (("mrr", m), ("customers", c)) if v is None]
        if gaps:
            return missing(*gaps, reason=f"needs MRR and customers at the end of {at} for revenue per customer")
    inputs = [inp(m), inp(c)]
    if c.value == 0:
        return meaningless(f"0 customers at {c.period}: revenue per customer is undefined", inputs)
    return m.value / c.value, m.unit, inputs


def ltv(ctx: Context) -> Outcome:
    """(MRR per customer × gross margin) ÷ monthly churn. Zero churn → not meaningful (decision 3)."""
    d = deps(ctx, "logo_churn", "gross_margin")
    if isinstance(d, Outcome):
        return _with_arpa_needs(d, ctx)
    churn, gm = d
    period = Period.parse(churn.period)
    a = _arpa(ctx, period)
    if isinstance(a, Outcome):
        return a
    arpa, unit, inputs = a
    inputs += [from_metric(gm), from_metric(churn)]
    flags = list(churn.flags)  # churn's small-sample warning carries over; it's what makes LTV fragile
    if Period.parse(gm.period).end_index != period.end_index:
        flags.append(f"combines gross margin from {gm.period} with churn from {churn.period}")
    if gm.value < 0:
        flags.append("negative gross margin: each customer loses money")
    if churn.value == 0:
        return meaningless("no churn observed: LTV would be infinite", inputs, flags)
    value = arpa * (gm.value / HUNDRED) / (churn.value / HUNDRED)
    return ok(value, unit, churn.period, inputs, flags=flags)


def ltv_cac(ctx: Context) -> Outcome:
    d = deps(ctx, "ltv", "cac")
    if isinstance(d, Outcome):
        return d
    ltv_r, cac_r = d
    inputs = [from_metric(ltv_r), from_metric(cac_r)]
    cur = same_currency(ltv_r, cac_r)
    if isinstance(cur, Outcome):
        return cur
    flags = ltv_r.flags + cac_r.flags
    if cac_r.value == 0:
        return meaningless("CAC is 0: the ratio is undefined", inputs, flags)
    if ltv_r.period != cac_r.period:
        flags.append(f"combines LTV from {ltv_r.period} with CAC from {cac_r.period}")
    return ok(ltv_r.value / cac_r.value, "ratio", ltv_r.period, inputs, flags=flags)


def cac_payback(ctx: Context) -> Outcome:
    d = deps(ctx, "cac", "gross_margin")
    if isinstance(d, Outcome):
        return _with_arpa_needs(d, ctx)
    cac_r, gm = d
    period = Period.parse(cac_r.period)
    a = _arpa(ctx, period)
    if isinstance(a, Outcome):
        return a
    arpa, unit, inputs = a
    inputs += [from_metric(cac_r), from_metric(gm)]
    if unit != cac_r.unit:
        return invalid(f"currency mismatch ({cac_r.unit}, {unit}); M2 does no currency conversion", inputs)
    flags = list(cac_r.flags)
    if Period.parse(gm.period).end_index != period.end_index:
        flags.append(f"combines gross margin from {gm.period} with CAC from {cac_r.period}")
    monthly_gross_profit = arpa * gm.value / HUNDRED
    if monthly_gross_profit <= 0:
        return meaningless("gross profit per customer is zero or negative: CAC is never paid back", inputs, flags)
    return ok(cac_r.value / monthly_gross_profit, "months", cac_r.period, inputs, flags=flags)


# =====================================================================================
# 14–17  Retention and efficiency
# =====================================================================================

def _retention(ctx: Context, with_expansion: bool) -> Outcome:
    """GRR / NRR from the MRR bridge over whatever period is supplied (decision 6)."""
    movements = ["churned_mrr", "contraction_mrr"] + (["expansion_mrr"] if with_expansion else [])
    absent = [n for n in ["mrr", *movements] if not ctx.series(n)]
    if absent:
        return _absent(ctx, *absent)
    found = find_aligned(ctx, movements[0], movements[1:])
    if isinstance(found, Outcome):
        return found
    p, f = found
    if p.kind == "fiscal_year":
        return invalid(f"{p} can't be matched to a starting MRR because the fiscal year end is unknown")
    start_label = month_label(p.start_index - 1)
    start = ctx.level_at("mrr", p.start_index - 1)
    if start is None:
        return missing(f"mrr for {start_label}", reason=f"needs MRR at the end of {start_label}, just before {p}")
    inputs = [inp(start)] + [inp(f[n]) for n in movements]
    cur = same_currency(start, *f.values())
    if isinstance(cur, Outcome):
        return cur
    if start.value == 0:
        return meaningless(f"MRR was 0 at the start of {p}: retention is undefined", inputs)
    lost = f["churned_mrr"].value + f["contraction_mrr"].value
    if lost > start.value:
        return invalid(f"MRR lost in {p} ({lost}) exceeds MRR at its start ({start.value})", inputs)
    kept = start.value - lost + (f["expansion_mrr"].value if with_expansion else 0)
    flags = []
    if p.months != 12:
        window = {1: "monthly", 3: "quarterly"}[p.months]
        flags.append(f"{window} window ({p}): not an annual figure, and not annualised")
    return ok(kept / start.value * HUNDRED, "pct", str(p), inputs, flags=flags)


def grr(ctx: Context) -> Outcome:
    return _retention(ctx, with_expansion=False)


def nrr(ctx: Context) -> Outcome:
    return _retention(ctx, with_expansion=True)


def burn_multiple(ctx: Context) -> Outcome:
    """Net burn in a period ÷ net new ARR in the same period (decision 4)."""
    burns = ctx.series("monthly_net_burn")
    if not burns or not ctx.series("mrr"):
        return _absent(ctx, *[n for n in ("monthly_net_burn", "mrr") if not ctx.series(n)])
    for p, burn in reversed(burns):
        if p.kind == "fiscal_year":
            continue
        start = ctx.level_at("mrr", p.start_index - 1)
        end = ctx.level_at("mrr", p.end_index)
        if start is not None and end is not None:
            break
    else:
        p = burns[-1][0]
        return missing(f"mrr for {month_label(p.start_index - 1)}", f"mrr for {p.end_label}",
                       reason=f"needs MRR just before and at the end of {p}, the latest burn period")
    inputs = [inp(burn), inp(start), inp(end)]
    cur = same_currency(burn, start, end)
    if isinstance(cur, Outcome):
        return cur
    if burn.value <= 0:
        return not_applicable(f"the company isn't burning cash in {p} (net burn {burn.value})")
    net_new_arr = (end.value - start.value) * TWELVE
    if net_new_arr <= 0:
        return meaningless(f"net new ARR in {p} was {net_new_arr:,.0f}: the ratio is meaningless",
                           inputs, ["burning cash while ARR is flat or shrinking"])
    return ok(burn.value * p.months / net_new_arr, "ratio", str(p), inputs)


def rule_of_40(ctx: Context) -> Outcome:
    """YoY revenue growth % + FCF margin %, the margin approximated from net burn (decision 5)."""
    revenue = ctx.series("revenue")
    if not revenue:
        return _absent(ctx, *[n for n in ("revenue", "monthly_net_burn") if not ctx.series(n)])
    for p, rev in reversed(revenue):
        prior = ctx.at("revenue", p.shift_years(-1))
        burn = ctx.at("monthly_net_burn", p)
        if prior is not None and burn is not None:
            break
    else:
        p, rev = revenue[-1]
        gaps = [f"revenue for {p.shift_years(-1)}"] if ctx.at("revenue", p.shift_years(-1)) is None else []
        gaps += [f"monthly_net_burn for {p}"] if ctx.at("monthly_net_burn", p) is None else []
        return missing(*gaps, reason=f"needs revenue one year earlier and net burn for the same period as {p}")
    inputs = [inp(prior), inp(rev), inp(burn)]
    cur = same_currency(prior, rev, burn)
    if isinstance(cur, Outcome):
        return cur
    if rev.value == 0 or prior.value == 0:
        return meaningless("revenue was 0 in one of the periods: growth and margin are undefined", inputs)
    growth = _pct_change(rev.value, prior.value)
    annual_revenue = rev.value * TWELVE / p.months
    fcf_margin = -(burn.value * TWELVE) / annual_revenue * HUNDRED
    return ok(growth + fcf_margin, "points", str(p), inputs,
              extra={"revenue_growth_pct": growth, "fcf_margin_pct": fcf_margin})


# =====================================================================================
# 18–20  Valuation
# =====================================================================================

@dataclass
class _Round:
    label: str
    amount: Fact | None
    pre_money: Fact | None
    instrument: Instrument
    period: str | None


def _latest_round(ctx: Context) -> _Round | None:
    """The current raise when looking at today; otherwise the latest round up to `as_of`."""
    v = ctx.venture
    if ctx.as_of is None and v.current_raise is not None:
        r = v.current_raise
        return _Round("current raise", r.target_amount, r.pre_money, r.instrument, None)
    rounds = []
    for i, fr in enumerate(v.funding_history):
        if ctx.as_of is not None:
            if fr.announced is None or month_index(fr.announced.year, fr.announced.month) > ctx.as_of.end_index:
                continue
        rounds.append((fr.announced or date.min, i, fr))
    if not rounds:
        return None
    _, _, fr = max(rounds, key=lambda t: (t[0], t[1]))
    when = f"{fr.announced:%Y-%m}" if fr.announced else None
    label = f"{fr.stage.value} round" + (f" announced {fr.announced}" if fr.announced else "")
    return _Round(label, fr.amount, fr.pre_money, fr.instrument, when)


def _round_or_reason(ctx: Context) -> tuple[_Round, list[str]] | Outcome:
    r = _latest_round(ctx)
    if r is None:
        return missing("current_raise or funding_history", reason="no current raise or funding round recorded")
    if r.instrument in (Instrument.SAFE, Instrument.CONVERTIBLE_NOTE):
        return not_applicable(f"the {r.label} is a {r.instrument.value}: conversion maths not yet supported")
    flags = [f"instrument unknown for the {r.label}: treated as a priced equity round"] \
        if r.instrument == Instrument.UNKNOWN else []
    return r, flags


def pre_money(ctx: Context) -> Outcome:
    rr = _round_or_reason(ctx)
    if isinstance(rr, Outcome):
        return rr
    r, flags = rr
    if r.pre_money is None:
        return missing("pre_money", reason=f"the {r.label} has no pre-money valuation")
    return ok(r.pre_money.value, r.pre_money.unit, r.period, [inp(r.pre_money, "pre_money", r.period)],
              flags=flags, formula=f"reported for the {r.label}")


def post_money(ctx: Context) -> Outcome:
    rr = _round_or_reason(ctx)
    if isinstance(rr, Outcome):
        return rr
    r, flags = rr
    gaps = [n for n, f in (("pre_money", r.pre_money), ("amount", r.amount)) if f is None]
    if gaps:
        return missing(*gaps, reason=f"the {r.label} is missing: {', '.join(gaps)}")
    inputs = [inp(r.pre_money, "pre_money", r.period), inp(r.amount, "amount", r.period)]
    cur = same_currency(r.pre_money, r.amount)
    if isinstance(cur, Outcome):
        return cur
    if r.pre_money.value == 0:
        return meaningless(f"the {r.label} has a pre-money valuation of 0", inputs)
    return ok(r.pre_money.value + r.amount.value, cur, r.period, inputs, flags=flags,
              formula=f"pre-money + investment ({r.label})")


def investor_ownership(ctx: Context) -> Outcome:
    """New investors' share = investment ÷ post-money; every existing holder is diluted by that share."""
    d = deps(ctx, "post_money")
    if isinstance(d, Outcome):
        return d
    (post,) = d
    r = _latest_round(ctx)
    assert r is not None and r.amount is not None  # post_money succeeded, so both exist
    inputs = [inp(r.amount, "amount", r.period), from_metric(post)]
    ownership = r.amount.value / post.value * HUNDRED
    extra = {}
    for m in ctx.venture.team:
        if m.equity_pct is not None:
            who = m.person_id or m.role
            inputs.append(inp(m.equity_pct, f"equity_pct:{who}", m.equity_pct.period))
            extra[f"{who}:stake_after_round_pct"] = m.equity_pct.value * (ONE - ownership / HUNDRED)
    return ok(ownership, "pct", r.period, inputs, flags=list(post.flags), extra=extra)
