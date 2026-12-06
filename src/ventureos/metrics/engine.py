"""The metrics stage: run every calculator in the registry for one venture.

    compute_all(venture) -> MetricsReport

This is a plain function with typed inputs and output, the shape every
pipeline stage has (ADR 0004).
"""

from __future__ import annotations

from ventureos.models import BusinessModel, Provenance, VentureProfile, weakest

from .calculators import Context, Outcome
from .periods import Period
from .registry import REGISTRY, MetricSpec
from .result import MetricResult, MetricsReport, MetricStatus


def compute_all(venture: VentureProfile, as_of: str | None = None) -> MetricsReport:
    """Calculate every metric from the venture's inputs.

    `as_of` (e.g. "2026-09") ignores anything recorded after that period.
    By default, each metric uses the latest data available.
    """
    ctx = Context(venture, Period.parse(as_of) if as_of else None)
    for spec in REGISTRY:
        ctx.results[spec.id] = _build(spec, _run(spec, ctx), venture)
    return MetricsReport(venture_id=venture.id, as_of=as_of, results=list(ctx.results.values()))


def _run(spec: MetricSpec, ctx: Context) -> Outcome:
    if spec.recurring_only and not ctx.recurring:
        model = ctx.venture.business_model
        if model == BusinessModel.UNKNOWN:
            reason = f"{spec.name} needs a recurring-revenue business model, and this venture's model is unknown"
        else:
            reason = f"{spec.name} needs a recurring-revenue business model; this venture is '{model.value}'"
        return Outcome(MetricStatus.NOT_APPLICABLE, reason=reason)
    return spec.fn(ctx)


def _build(spec: MetricSpec, o: Outcome, venture: VentureProfile) -> MetricResult:
    is_ok = o.status == MetricStatus.OK
    return MetricResult(
        metric=spec.id,
        name=spec.name,
        status=o.status,
        value=o.value if is_ok else None,
        unit=o.unit or spec.unit,
        period=o.period,
        formula=o.formula or spec.formula,
        inputs=o.inputs,
        # A calculated metric is only as trustworthy as its weakest input (ADR 0002).
        provenance=weakest(*(i.provenance for i in o.inputs)) if is_ok else Provenance.UNKNOWN,
        missing=o.missing,
        flags=o.flags,
        reason=o.reason,
        stage_note=spec.stage_notes.get(venture.stage),
        extra_values=o.extra_values if is_ok else {},
    )
