"""The output of the calculator: one MetricResult per metric.

A metric that can't be calculated still produces a result. Its `status` says
why, because "unknown", "irrelevant" and "broken" each lead to a different
action in due diligence. See the M2 briefing, §3.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import model_validator

from ventureos.models import Provenance
from ventureos.models.common import StrictModel


class MetricStatus(StrEnum):
    OK = "ok"                            # calculated
    MISSING_INPUTS = "missing_inputs"    # relevant, but the numbers aren't there
    NOT_APPLICABLE = "not_applicable"    # doesn't fit this business model or instrument
    INVALID_INPUTS = "invalid_inputs"    # inputs contradict each other or don't line up
    NOT_MEANINGFUL = "not_meaningful"    # the maths works, but the answer would mislead


class MetricInput(StrictModel):
    """One number a metric used, copied together with its provenance.

    Inputs that are themselves metrics are named `metric:<id>`, e.g. LTV
    uses `metric:logo_churn`.
    """

    name: str
    period: str | None = None
    value: Decimal
    unit: str
    provenance: Provenance
    source: str | None = None


class MetricResult(StrictModel):
    metric: str                     # e.g. "cac_payback"
    name: str                       # e.g. "CAC payback"
    status: MetricStatus
    value: Decimal | None = None    # unrounded; only set when status is ok
    unit: str                       # a currency code, "pct", "ratio", "months" or "points"
    period: str | None = None       # the period the value describes
    formula: str
    inputs: list[MetricInput] = []
    provenance: Provenance = Provenance.UNKNOWN  # weakest input when ok, otherwise unknown
    missing: list[str] = []         # e.g. ["cash_balance"]
    flags: list[str] = []           # cautions about an ok value, e.g. small samples
    reason: str | None = None       # plain-English explanation of any status other than ok
    stage_note: str | None = None   # context about the venture's stage; never hides a value
    extra_values: dict[str, Decimal] = {}  # secondary figures, same provenance; keys ending _pct are percentages

    @model_validator(mode="after")
    def _status_matches_value(self) -> "MetricResult":
        if self.status == MetricStatus.OK:
            if self.value is None:
                raise ValueError(f"{self.metric}: an ok result needs a value")
        else:
            if self.value is not None or self.extra_values:
                raise ValueError(f"{self.metric}: only an ok result may carry a value")
            if self.provenance != Provenance.UNKNOWN:
                raise ValueError(f"{self.metric}: a result without a value has provenance 'unknown'")
            if not self.reason:
                raise ValueError(f"{self.metric}: a '{self.status}' result must explain why in 'reason'")
        return self

    @property
    def ok(self) -> bool:
        return self.status == MetricStatus.OK

    def display_value(self) -> str:
        """Rounded for people. Stored values are never rounded."""
        if self.value is None:
            return "—"
        return format_value(self.value, self.unit)


def format_extra(key: str, value: Decimal) -> str:
    """'annualised_pct' -> 'annualised: 61.7%'; 'demo-founder:stake_after_round_pct' ->
    'demo-founder stake after round: 48.0%'."""
    is_pct = key.endswith("_pct")
    label = key.removesuffix("_pct").replace(":", " ").replace("_", " ")
    label = label.replace("fcf", "FCF")
    return f"{label}: {value:,.1f}%" if is_pct else f"{label}: {value:,.2f}"


def format_value(value: Decimal, unit: str) -> str:
    if unit == "pct":
        return f"{value:,.1f}%"
    if unit == "months":
        return f"{value:,.1f} months"
    if unit == "ratio":
        return f"{value:,.2f}"
    if unit == "points":
        return f"{value:,.1f} points"
    return f"{unit} {value:,.0f}"   # a currency


class MetricsReport(StrictModel):
    """Everything the metrics stage produced for one venture."""

    venture_id: str
    as_of: str | None = None        # None = latest available data
    results: list[MetricResult]

    def get(self, metric: str) -> MetricResult:
        for r in self.results:
            if r.metric == metric:
                return r
        raise KeyError(metric)

    def count(self, status: MetricStatus) -> int:
        return sum(1 for r in self.results if r.status == status)
