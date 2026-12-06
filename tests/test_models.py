"""Unit tests for the core models: the rules that keep evidence honest."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from ventureos.models import (
    Claim, Fact, FinancialInput, FounderProfile, Provenance, VentureMember, weakest,
)


# --- Provenance -------------------------------------------------------------

def test_weakest_provenance_wins():
    assert weakest(Provenance.VERIFIED, Provenance.FOUNDER_CLAIM) == Provenance.FOUNDER_CLAIM
    assert weakest(Provenance.EXTERNAL, Provenance.VERIFIED) == Provenance.EXTERNAL
    assert weakest() == Provenance.UNKNOWN


@pytest.mark.parametrize("prov", ["verified", "external"])
def test_strong_provenance_requires_source(prov):
    with pytest.raises(ValidationError, match="requires a 'source'"):
        Claim(statement="x", provenance=prov)


def test_founder_claim_without_source_is_allowed():
    assert Claim(statement="We have no competitors", provenance="founder_claim").source is None


def test_unknown_provenance_rejected_on_fact():
    with pytest.raises(ValidationError, match="unknowns"):
        Fact(value=1, unit="USD", provenance="unknown")


def test_bad_provenance_value_rejected():
    with pytest.raises(ValidationError):
        Claim(statement="x", provenance="probably_true")


# --- Facts & numbers ----------------------------------------------------------

def test_fact_values_are_exact_decimals():
    f = Fact(value=0.1, unit="USD", provenance="founder_claim")
    assert f.value == Decimal("0.1")
    assert f.value + Decimal("0.2") == Decimal("0.3")


@pytest.mark.parametrize("period", ["2026", "2026-06", "2026-Q2", "FY2026"])
def test_valid_periods(period):
    assert Fact(value=1, unit="USD", period=period, provenance="founder_claim").period == period


@pytest.mark.parametrize("period", ["2026-13", "June 2026", "26-06", "2026-Q5"])
def test_invalid_periods(period):
    with pytest.raises(ValidationError, match="period"):
        Fact(value=1, unit="USD", period=period, provenance="founder_claim")


def test_non_numeric_value_rejected():
    with pytest.raises(ValidationError):
        Fact(value="about 40k", unit="USD", provenance="founder_claim")


# --- Financial inputs ---------------------------------------------------------

def test_unknown_financial_input_name_is_an_error():
    with pytest.raises(ValidationError, match="unknown financial input 'mmr'"):
        FinancialInput(name="mmr", value=1, unit="USD", provenance="founder_claim")


def test_currency_input_needs_currency_unit():
    with pytest.raises(ValidationError, match="currency"):
        FinancialInput(name="mrr", value=1, unit="count", provenance="founder_claim")


def test_count_input_needs_count_unit():
    with pytest.raises(ValidationError, match="'count'"):
        FinancialInput(name="customers", value=12, unit="USD", provenance="founder_claim")


def test_lowercase_currency_rejected():
    with pytest.raises(ValidationError):
        FinancialInput(name="mrr", value=1, unit="usd", provenance="founder_claim")


# --- People & team ------------------------------------------------------------

def test_unidentified_member_needs_description():
    with pytest.raises(ValidationError, match="description"):
        VentureMember(role="CTO", provenance="inference")
    m = VentureMember(role="CTO", description="mentioned on website, unnamed", provenance="inference")
    assert m.person_id is None


@pytest.mark.parametrize("bad_id", ["Jane Tan", "jane_tan", "-jane", "JANE"])
def test_person_id_must_be_slug(bad_id):
    with pytest.raises(ValidationError, match="lowercase"):
        FounderProfile(id=bad_id, name="Jane")


def test_typo_in_field_name_is_an_error():
    with pytest.raises(ValidationError, match="provenence"):
        Claim(statement="x", provenence="founder_claim")  # type: ignore[call-arg]
