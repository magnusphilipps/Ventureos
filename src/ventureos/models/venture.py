"""VentureProfile — everything VentureOS knows about one company at intake.

Every value carries provenance. Things we know we don't know go in `unknowns`,
which later feeds the Due Diligence engine.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import field_validator, model_validator

from .common import Claim, Fact, Provenance, Sourced, StrictModel, is_currency, validate_slug


class Stage(StrEnum):
    PRE_SEED = "pre_seed"
    SEED = "seed"
    SERIES_A = "series_a"
    SERIES_B_PLUS = "series_b_plus"


class BusinessModel(StrEnum):
    B2B_SAAS = "b2b_saas"
    ENTERPRISE_LICENCE = "enterprise_licence"
    MARKETPLACE = "marketplace"
    CONSUMER_SUBSCRIPTION = "consumer_subscription"
    TRANSACTIONAL = "transactional"
    HARDWARE = "hardware"
    SERVICES = "services"
    OTHER = "other"
    UNKNOWN = "unknown"


class Instrument(StrEnum):
    EQUITY = "equity"
    SAFE = "safe"
    CONVERTIBLE_NOTE = "convertible_note"
    UNKNOWN = "unknown"


# The financial inputs VentureOS understands, and the kind of unit each needs.
# The Metrics Calculator (M2) is built on these names, so a typo like "mmr"
# must fail at intake rather than silently produce "missing input" later.
KNOWN_FINANCIAL_INPUTS: dict[str, tuple[str, str]] = {
    # name: (unit kind, meaning)
    "mrr": ("currency", "monthly recurring revenue at end of period"),
    "revenue": ("currency", "total revenue recognised in the period"),
    "cogs": ("currency", "cost of goods sold in the period"),
    "gross_margin": ("pct", "gross margin for the period, in percentage points"),
    "monthly_net_burn": ("currency", "average net cash outflow per month in the period"),
    "cash_balance": ("currency", "cash in bank at end of period"),
    "sales_marketing_spend": ("currency", "total sales & marketing cost in the period"),
    "customers": ("count", "paying customers at end of period"),
    "new_customers": ("count", "paying customers added in the period"),
    "churned_customers": ("count", "paying customers lost in the period"),
    # The "MRR bridge": how MRR moved during the period. expansion / contraction /
    # churned are needed for GRR and NRR; with new_mrr the bridge can be checked
    # (start + new + expansion − contraction − churned = end).
    "new_mrr": ("currency", "MRR from customers won during the period"),
    "expansion_mrr": ("currency", "MRR added by existing customers (upsells) during the period"),
    "contraction_mrr": ("currency", "MRR lost to downgrades by customers who stayed, during the period"),
    "churned_mrr": ("currency", "MRR lost from customers who left during the period"),
    "users": ("count", "registered users at end of period"),
    "monthly_active_users": ("count", "users active in the last month of the period"),
    "headcount": ("count", "full-time-equivalent staff at end of period"),
}

# "Point" inputs describe a level at the END of their period (cash in the bank
# on 30 Sep). Every other input is a "flow": an amount over the whole period
# (revenue for Q3). The calculator combines the two kinds differently.
POINT_INPUTS: frozenset[str] = frozenset(
    {"mrr", "cash_balance", "customers", "users", "monthly_active_users", "headcount"}
)

# Every input must be >= 0, except these two:
# - monthly_net_burn < 0 means the company generated cash in the period;
# - gross_margin < 0 means it costs more to deliver the product than it earns.
NEGATIVE_ALLOWED: frozenset[str] = frozenset({"monthly_net_burn", "gross_margin"})


class FinancialInput(Fact):
    """A named financial number, e.g. MRR of 42,000 USD for 2026-10."""

    name: str

    @model_validator(mode="after")
    def _check_name_and_unit(self) -> "FinancialInput":
        if self.name not in KNOWN_FINANCIAL_INPUTS:
            known = ", ".join(sorted(KNOWN_FINANCIAL_INPUTS))
            raise ValueError(f"unknown financial input '{self.name}'. Known inputs: {known}")
        kind, _ = KNOWN_FINANCIAL_INPUTS[self.name]
        ok = is_currency(self.unit) if kind == "currency" else self.unit == kind
        if not ok:
            expected = "a 3-letter currency code like USD" if kind == "currency" else f"'{kind}'"
            raise ValueError(f"'{self.name}' needs unit {expected}, got '{self.unit}'")
        if self.value < 0 and self.name not in NEGATIVE_ALLOWED:
            raise ValueError(f"'{self.name}' cannot be negative, got {self.value}")
        if self.name == "gross_margin" and self.value > 100:
            raise ValueError(f"'gross_margin' is in percentage points and cannot exceed 100, got {self.value}")
        return self


def _require_currency(fact: Fact | None, field: str) -> None:
    if fact is not None and not is_currency(fact.unit):
        raise ValueError(f"'{field}' must be in a currency (e.g. USD), got unit '{fact.unit}'")
    if fact is not None and fact.value < 0:
        raise ValueError(f"'{field}' cannot be negative, got {fact.value}")


class VentureMember(Sourced):
    """A person's role in this venture.

    `person_id` points to a FounderProfile file. It may be empty when we know
    someone exists but not who they are (e.g. 'the founders' in a press release
    naming only one) — then `description` must say what we know.
    """

    person_id: str | None = None
    role: str
    description: str | None = None
    equity_pct: Fact | None = None
    full_time: bool | None = None

    @model_validator(mode="after")
    def _unidentified_needs_description(self) -> "VentureMember":
        if self.person_id is None and not self.description:
            raise ValueError("a team member without person_id needs a 'description' of what is known")
        return self

    @model_validator(mode="after")
    def _equity_is_a_percentage(self) -> "VentureMember":
        e = self.equity_pct
        if e is not None and (e.unit != "pct" or not 0 <= e.value <= 100):
            raise ValueError(f"'equity_pct' must have unit 'pct' and lie between 0 and 100, got {e.value} {e.unit}")
        return self


class FundingRound(Sourced):
    stage: Stage
    announced: date | None = None
    amount: Fact | None = None
    instrument: Instrument = Instrument.UNKNOWN
    pre_money: Fact | None = None
    lead_investors: list[str] = []
    other_investors: list[str] = []

    @model_validator(mode="after")
    def _currencies(self) -> "FundingRound":
        _require_currency(self.amount, "amount")
        _require_currency(self.pre_money, "pre_money")
        return self


class Raise(StrictModel):
    """The round the company is raising now (if any)."""

    target_amount: Fact | None = None
    instrument: Instrument = Instrument.UNKNOWN
    pre_money: Fact | None = None
    use_of_funds: list[Claim] = []

    @model_validator(mode="after")
    def _currencies(self) -> "Raise":
        _require_currency(self.target_amount, "target_amount")
        _require_currency(self.pre_money, "pre_money")
        return self


class VentureProfile(StrictModel):
    id: str
    name: str
    website: str | None = None
    headquarters: str | None = None
    stage: Stage
    sector: str
    business_model: BusinessModel
    # Usually the founder doesn't literally say "we are B2B SaaS" — we classify.
    business_model_provenance: Provenance = Provenance.INFERENCE
    founded_year: int | None = None
    description: Claim
    team: list[VentureMember]
    financials: list[FinancialInput] = []
    current_raise: Raise | None = None
    funding_history: list[FundingRound] = []
    founder_claims: list[Claim] = []
    unknowns: list[str] = []
    sources: list[str] = []

    @field_validator("id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        return validate_slug(v)

    @field_validator("team")
    @classmethod
    def _team_not_empty(cls, v: list[VentureMember]) -> list[VentureMember]:
        if not v:
            raise ValueError("a venture needs at least one team member")
        return v

    @model_validator(mode="after")
    def _no_duplicate_financials(self) -> "VentureProfile":
        seen: set[tuple[str, str | None]] = set()
        for f in self.financials:
            key = (f.name, f.period)
            if key in seen:
                raise ValueError(f"financial input '{f.name}' appears twice for period {f.period}")
            seen.add(key)
        return self

    def series(self, name: str) -> list[FinancialInput]:
        """All values of one financial input, oldest period first."""
        return sorted((f for f in self.financials if f.name == name), key=lambda f: f.period or "")
