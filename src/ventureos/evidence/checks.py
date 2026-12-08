"""Consistency checks: do numbers that should add up, add up?

Each check runs only when all of its inputs exist. A missing input means the
check is skipped, not failed. A gap beyond the tolerance becomes a
Discrepancy linking the evidence items that disagree (decision 6).
"""

from __future__ import annotations

from decimal import Decimal

from ventureos.metrics import MetricsReport, Period
from ventureos.metrics.calculators import Context
from ventureos.models import FinancialInput

from .ids import discrepancy_id
from .models import CheckResult, Discrepancy

REVENUE_TOLERANCE = Decimal("0.01")      # 1% of the expected value
CUSTOMER_TOLERANCE = Decimal(1)          # more than 1 customer apart
GROSS_MARGIN_TOLERANCE = Decimal(1)      # 1 percentage point, as in ADR 0005 (decision 10)

# (input name, period) -> evidence ID, built by build.py
EvidenceIndex = dict[tuple[str, str | None], str]


def run_checks(ctx: Context, metrics: MetricsReport, index: EvidenceIndex
               ) -> tuple[list[CheckResult], list[Discrepancy]]:
    checks: list[CheckResult] = []
    discrepancies: list[Discrepancy] = []
    for check in (_reported_vs_calculated, _mrr_bridge, _customer_roll_forward):
        for result, dx in check(ctx, metrics, index):
            checks.append(result)
            if dx is not None:
                discrepancies.append(dx)
    return checks, discrepancies


def _ids(index: EvidenceIndex, *facts: FinancialInput) -> list[str]:
    return [index[(f.name, f.period)] for f in facts]


def _record(check, period, passed, detail, ids, expected, actual, unit):
    result = CheckResult(check=check, period=period, passed=passed, detail=detail)
    if passed:
        return result, None
    return result, Discrepancy(id=discrepancy_id(check, ids, period), check=check, period=period,
                               evidence_ids=ids, expected=expected, actual=actual, unit=unit,
                               explanation=detail)


def _reported_vs_calculated(ctx: Context, metrics: MetricsReport, index: EvidenceIndex):
    """The company's own gross-margin figure against the one calculated from its revenue and COGS."""
    gm = metrics.get("gross_margin")
    if not gm.ok or gm.formula == "reported by the company":
        return
    reported = ctx.at("gross_margin", Period.parse(gm.period))
    if reported is None:
        return
    passed = abs(reported.value - gm.value) <= GROSS_MARGIN_TOLERANCE
    detail = (f"gross margin: reported {reported.value:.1f}% vs {gm.value:.1f}% calculated "
              f"from revenue and COGS ({gm.period})")
    ids = [index[(reported.name, reported.period)], index[("metric:gross_margin", gm.period)]]
    yield _record("reported_vs_calculated", gm.period, passed, detail, ids, gm.value, reported.value, "pct")


def _mrr_bridge(ctx: Context, metrics: MetricsReport, index: EvidenceIndex):
    """start MRR + new + expansion − contraction − churned MRR = end MRR."""
    for p, new in ctx.series("new_mrr"):
        if p.kind == "fiscal_year":
            continue
        moves = [ctx.at(n, p) for n in ("expansion_mrr", "contraction_mrr", "churned_mrr")]
        start, end = ctx.level_at("mrr", p.start_index - 1), ctx.level_at("mrr", p.end_index)
        if start is None or end is None or any(m is None for m in moves):
            continue
        expansion, contraction, churned = moves
        facts = [start, new, expansion, contraction, churned, end]
        if len({f.unit for f in facts}) > 1:
            continue  # currencies differ: no conversion in V1, so nothing to compare
        expected = start.value + new.value + expansion.value - contraction.value - churned.value
        passed = abs(end.value - expected) <= abs(expected) * REVENUE_TOLERANCE
        detail = (f"MRR bridge {p}: {start.value:,} + {new.value:,} new + {expansion.value:,} expansion "
                  f"− {contraction.value:,} contraction − {churned.value:,} churned = {expected:,}; "
                  f"reported end MRR {end.value:,}")
        yield _record("mrr_bridge", str(p), passed, detail, _ids(index, *facts), expected, end.value, end.unit)


def _customer_roll_forward(ctx: Context, metrics: MetricsReport, index: EvidenceIndex):
    """customers before the period + new − churned = customers at its end."""
    for p, new in ctx.series("new_customers"):
        if p.kind == "fiscal_year":
            continue
        churned = ctx.at("churned_customers", p)
        start, end = ctx.level_at("customers", p.start_index - 1), ctx.level_at("customers", p.end_index)
        if churned is None or start is None or end is None:
            continue
        expected = start.value + new.value - churned.value
        passed = abs(end.value - expected) <= CUSTOMER_TOLERANCE
        detail = (f"customers {p}: {start.value} + {new.value} new − {churned.value} churned = {expected}; "
                  f"reported {end.value}")
        yield _record("customer_roll_forward", str(p), passed, detail,
                      _ids(index, start, new, churned, end), expected, end.value, "count")
