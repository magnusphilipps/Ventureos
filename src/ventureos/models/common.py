"""Shared building blocks used by every VentureOS model.

The central idea of VentureOS lives in this file: every piece of information
carries a `Provenance` label saying where it came from. Nothing enters the
system as a bare value.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class StrictModel(BaseModel):
    """Base for all VentureOS models.

    `extra="forbid"` means a misspelt field in a YAML file (e.g. `provenence:`)
    is an error instead of being silently ignored. For a system whose whole
    point is accuracy, silent typos are the worst kind of bug.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Provenance(StrEnum):
    """Where a piece of information came from. See the brief, principle 1."""

    VERIFIED = "verified"            # checked against a primary source (bank statement, registry, contract)
    EXTERNAL = "external"            # independent third-party source found during research
    FOUNDER_CLAIM = "founder_claim"  # stated by the company/founder (incl. press releases), not checked
    INFERENCE = "inference"          # VentureOS reasoning
    UNKNOWN = "unknown"              # we know that we don't know


# Higher = stronger. Used to propagate provenance through calculations:
# a metric is only as strong as its weakest input.
PROVENANCE_STRENGTH: dict[Provenance, int] = {
    Provenance.VERIFIED: 4,
    Provenance.EXTERNAL: 3,
    Provenance.FOUNDER_CLAIM: 2,
    Provenance.INFERENCE: 1,
    Provenance.UNKNOWN: 0,
}


def weakest(*provenances: Provenance) -> Provenance:
    """Return the weakest provenance. weakest(VERIFIED, FOUNDER_CLAIM) == FOUNDER_CLAIM."""
    if not provenances:
        return Provenance.UNKNOWN
    return min(provenances, key=PROVENANCE_STRENGTH.__getitem__)


Confidence = Literal["high", "medium", "low"]

# Accepted period formats: 2026, 2026-06, 2026-Q2, FY2026
_PERIOD_RE = re.compile(r"^(\d{4}(-(0[1-9]|1[0-2]))?|\d{4}-Q[1-4]|FY\d{4})$")
_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def validate_period(value: str | None) -> str | None:
    if value is not None and not _PERIOD_RE.match(value):
        raise ValueError(f"period '{value}' must look like 2026, 2026-06, 2026-Q2 or FY2026")
    return value


def validate_slug(value: str) -> str:
    if not _SLUG_RE.match(value):
        raise ValueError(f"id '{value}' must be lowercase letters/digits separated by hyphens, e.g. 'jane-tan'")
    return value


def is_currency(unit: str) -> bool:
    return bool(_CURRENCY_RE.match(unit))


class Sourced(StrictModel):
    """Mixin for anything that needs a provenance label.

    Rule enforced here: if you say something is VERIFIED or EXTERNAL, you must
    say where it came from. A founder claim *should* have a source too, but it
    is only a warning (founders often say things in calls with no document).
    """

    provenance: Provenance
    source: str | None = None
    as_of: date | None = None

    @model_validator(mode="after")
    def _source_required_for_strong_provenance(self) -> "Sourced":
        if self.provenance in (Provenance.VERIFIED, Provenance.EXTERNAL) and not self.source:
            raise ValueError(f"provenance '{self.provenance}' requires a 'source'")
        return self


ClaimTopic = Literal["product", "market", "competition", "traction", "team", "financials", "other"]


class Claim(Sourced):
    """A piece of text information, e.g. 'We have no competitors.'"""

    statement: str
    topic: ClaimTopic = "other"


class Fact(Sourced):
    """A number with a unit, a period and a provenance.

    Values are Decimal, not float, so that 0.1 + 0.2 == 0.3 in financial maths.
    Write numbers in YAML as plain numbers (700000) or quoted strings ("0.1").
    Percentages are stored as percentage points: 72 means 72%.
    """

    value: Decimal
    unit: str            # ISO currency code (USD, SGD), "count" or "pct"
    period: str | None = None
    note: str | None = None

    @field_validator("period")
    @classmethod
    def _check_period(cls, v: str | None) -> str | None:
        return validate_period(v)

    @model_validator(mode="after")
    def _no_unknown_values(self) -> "Fact":
        if self.provenance == Provenance.UNKNOWN:
            raise ValueError(
                "a Fact with a value cannot have provenance 'unknown' — "
                "record missing information in the venture's 'unknowns' list instead"
            )
        return self
