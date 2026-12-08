"""Tests for the Metrics & Valuation Calculator (M2).

Every expected value is worked out by hand in a comment, never copied from
the code's output, so a bug and its test can't simply agree with each other.
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from typer.testing import CliRunner

from conftest import REPO, minimal_venture
from ventureos.cli import app
from ventureos.intake import load_venture
from ventureos.metrics import REGISTRY, MetricResult, MetricStatus, compute_all
from ventureos.models import KNOWN_FINANCIAL_INPUTS, VentureProfile

OK = MetricStatus.OK
MISSING = MetricStatus.MISSING_INPUTS
NA = MetricStatus.NOT_APPLICABLE
INVALID = MetricStatus.INVALID_INPUTS
MEANINGLESS = MetricStatus.NOT_MEANINGFUL

DEMO = REPO / "tests" / "fixtures" / "ventures" / "demo-saas"
AKRO = REPO / "data" / "ventures" / "akro"


# --- helpers ----------------------------------------------------------------------------

def fi(name: str, value, period: str | None, unit: str | None = None,
       provenance: str = "founder_claim", source: str = "test") -> dict:
    """One financial input as it would appear in venture.yaml."""
    if unit is None:
        kind = KNOWN_FINANCIAL_INPUTS[name][0]
        unit = "USD" if kind == "currency" else kind
    d = {"name": name, "value": value, "unit": unit, "provenance": provenance, "source": source}
    if period is not None:
        d["period"] = period
    return d


def venture(*financials: dict, **overrides) -> VentureProfile:
    v = minimal_venture()
    v["financials"] = list(financials)
    v.update(overrides)
    return VentureProfile.model_validate(v)


def metric(metric_id: str, *financials: dict, as_of: str | None = None, **overrides) -> MetricResult:
    return compute_all(venture(*financials, **overrides), as_of).get(metric_id)


def approx(actual: Decimal | None, expected: str | int) -> bool:
    """Decimal division of e.g. 1/13 is rounded at the 28th digit, so compare to 1e-9."""
    return actual is not None and abs(actual - Decimal(expected)) < Decimal("1e-9")


def money(value, unit="USD"):
    return {"value": value, "unit": unit, "provenance": "founder_claim", "source": "test"}


@pytest.fixture(scope="module")
def demo():
    loaded, report = load_venture(DEMO)
    assert report.ok, report.errors
    return compute_all(loaded.venture)


# --- Registry and the two golden cases -----------------------------------------------

def test_registry_has_twenty_unique_metrics():
    ids = [s.id for s in REGISTRY]
    assert len(ids) == 20 and len(set(ids)) == 20


# Demo SaaS: every expected value is worked out by hand from tests/fixtures/ventures/demo-saas.
@pytest.mark.parametrize("metric_id,expected,unit,period,provenance", [
    ("mrr", "42000", "USD", "2026-10", "founder_claim"),
    ("arr", "504000", "USD", "2026-10", "founder_claim"),                 # 42,000 × 12
    ("mom_growth", "5", "pct", "2026-10", "founder_claim"),              # 42,000 / 40,000 − 1
    ("yoy_growth", "50", "pct", "2026-10", "founder_claim"),             # 42,000 / 28,000 − 1
    ("cagr", "100", "pct", "2026-10", "founder_claim"),                  # (42,000 / 10,500)^(1/2) − 1 = 2 − 1
    ("gross_margin", "80", "pct", "2026-Q3", "verified"),                # (126,000 − 25,200) / 126,000
    ("net_burn", "16800", "USD", "2026-Q3", "verified"),
    ("runway", "12", "months", "2026-09", "verified"),                   # 201,600 / 16,800
    ("cac", "10000", "USD", "2026-10", "founder_claim"),                 # 20,000 / 2; verified spend + claimed count
    ("logo_churn", str(Decimal(100) / 13), "pct", "2026-10", "founder_claim"),  # 1 / (14 − 2 + 1)
    ("ltv", "31200", "USD", "2026-10", "founder_claim"),                 # (42,000/14) × 0.8 / (1/13) = 2,400 × 13
    ("ltv_cac", "3.12", "ratio", "2026-10", "founder_claim"),            # 31,200 / 10,000
    ("cac_payback", str(Decimal(10000) / 2400), "months", "2026-10", "founder_claim"),  # 10,000 / (3,000 × 0.8)
    ("grr", "95", "pct", "2026-10", "founder_claim"),                    # (40,000 − 500 − 1,500) / 40,000
    ("nrr", "102.5", "pct", "2026-10", "founder_claim"),                 # (40,000 + 3,000 − 2,000) / 40,000
    ("burn_multiple", "0.6", "ratio", "2026-Q3", "founder_claim"),       # 16,800 × 3 / ((40,000 − 33,000) × 12)
    ("rule_of_40", "20", "points", "2026-Q3", "verified"),               # 60% growth + (−40%) margin
    ("pre_money", "8000000", "USD", None, "founder_claim"),
    ("post_money", "10000000", "USD", None, "founder_claim"),            # 8M + 2M
    ("investor_ownership", "20", "pct", None, "founder_claim"),          # 2M / 10M
])
def test_demo_saas_golden_values(demo, metric_id, expected, unit, period, provenance):
    r = demo.get(metric_id)
    assert r.status == OK, r.reason
    assert approx(r.value, expected), (r.value, expected)
    assert (r.unit, r.period, r.provenance.value) == (unit, period, provenance)


def test_demo_saas_calculates_all_twenty(demo):
    assert demo.count(OK) == 20


def test_akro_every_metric_explains_why_it_is_missing():
    loaded, report = load_venture(AKRO)
    assert report.ok
    r = compute_all(loaded.venture)
    assert r.count(MISSING) == 20
    for res in r.results:
        assert res.reason and res.missing and res.value is None
        assert res.provenance.value == "unknown"
    assert r.get("runway").missing == ["cash_balance", "monthly_net_burn"]
    assert r.get("post_money").missing == ["pre_money"]
    # Metrics built on revenue per customer list MRR and customers too, not just their dependencies' needs.
    for m in ("ltv", "ltv_cac", "cac_payback"):
        assert {"mrr", "customers"} <= set(r.get(m).missing), m
    assert "2026-06-30" in r.get("post_money").reason   # names the real round it looked at


# --- Provenance ----------------------------------------------------------------------------

def test_verified_and_founder_claim_inputs_give_founder_claim():
    r = metric("cac", fi("sales_marketing_spend", 1000, "2026-10", provenance="verified"),
               fi("new_customers", 4, "2026-10", provenance="founder_claim"))
    assert r.provenance.value == "founder_claim"


def test_all_verified_inputs_stay_verified():
    r = metric("runway", fi("cash_balance", 1000, "2026-10", provenance="verified"),
               fi("monthly_net_burn", 100, "2026-10", provenance="verified"))
    assert r.provenance.value == "verified"


def test_derived_metric_carries_weakest_provenance_of_its_dependencies(demo):
    # LTV uses verified gross margin but founder-claimed MRR, customers and churn.
    assert demo.get("gross_margin").provenance.value == "verified"
    assert demo.get("ltv").provenance.value == "founder_claim"


def test_result_lists_every_input_it_used(demo):
    names = {i.name for i in demo.get("runway").inputs}
    assert names == {"cash_balance", "monthly_net_burn"}
    assert "metric:logo_churn" in {i.name for i in demo.get("ltv").inputs}


# --- MetricResult rules ----------------------------------------------------------------------

def test_ok_result_needs_a_value():
    with pytest.raises(ValueError):
        MetricResult(metric="x", name="X", status=OK, unit="pct", formula="f")


def test_failed_result_cannot_carry_a_value_or_skip_the_reason():
    with pytest.raises(ValueError):
        MetricResult(metric="x", name="X", status=MISSING, value=Decimal(1), unit="pct", formula="f", reason="r")
    with pytest.raises(ValueError):
        MetricResult(metric="x", name="X", status=MISSING, unit="pct", formula="f")


# --- 1–5 revenue and growth -------------------------------------------------------------------

def test_mrr_uses_latest_period_across_mixed_formats():
    r = metric("mrr", fi("mrr", 30000, "2026-Q3"), fi("mrr", 31000, "2026-10"))
    assert r.value == 31000 and r.period == "2026-10"


def test_recurring_metrics_not_applicable_to_marketplace():
    r = metric("arr", fi("mrr", 1000, "2026-10"), business_model="marketplace")
    assert r.status == NA and "marketplace" in r.reason


def test_unknown_business_model_is_explained():
    r = metric("mrr", fi("mrr", 1000, "2026-10"), business_model="unknown")
    assert r.status == NA and "unknown" in r.reason


def test_enterprise_licence_counts_as_recurring():   # decision 8
    assert metric("arr", fi("mrr", 1000, "2026-10"), business_model="enterprise_licence").status == OK


def test_input_without_a_period_is_invalid():
    r = metric("mrr", fi("mrr", 1000, None))
    assert r.status == INVALID and "without a period" in r.reason


def test_mom_growth_can_be_negative():
    r = metric("mom_growth", fi("mrr", 1000, "2026-09"), fi("mrr", 900, "2026-10"))
    assert approx(r.value, "-10")  # 900 / 1,000 − 1


def test_mom_growth_names_the_missing_month():
    r = metric("mom_growth", fi("mrr", 1000, "2026-08"), fi("mrr", 900, "2026-10"))
    assert r.status == MISSING and r.missing == ["mrr for 2026-09"]


def test_mom_growth_needs_monthly_data():
    r = metric("mom_growth", fi("mrr", 1000, "2026-Q2"), fi("mrr", 1100, "2026-Q3"))
    assert r.status == MISSING and "monthly" in r.reason


def test_mom_growth_from_zero_is_not_meaningful():
    r = metric("mom_growth", fi("mrr", 0, "2026-09"), fi("mrr", 500, "2026-10"))
    assert r.status == MEANINGLESS


def test_growth_rejects_mixed_currencies():
    r = metric("mom_growth", fi("mrr", 1000, "2026-09", unit="SGD"), fi("mrr", 1100, "2026-10"))
    assert r.status == INVALID and "currency" in r.reason


def test_yoy_growth_uses_revenue_for_non_recurring_models():
    r = metric("yoy_growth", fi("revenue", 100, "2025"), fi("revenue", 150, "2026"), business_model="marketplace")
    assert approx(r.value, "50") and "revenue" in r.formula


def test_yoy_growth_missing_year_earlier():
    r = metric("yoy_growth", fi("mrr", 1000, "2026-10"))
    assert r.status == MISSING and r.missing == ["mrr for 2025-10"]


def test_cagr_over_exactly_one_year_equals_yoy():
    fs = (fi("revenue", 80, "2025"), fi("revenue", 100, "2026"))
    assert approx(metric("cagr", *fs).value, "25") and approx(metric("yoy_growth", *fs).value, "25")


def test_cagr_over_eighteen_months():
    # (225 / 100)^(1 / 1.5) − 1 = 2.25^(2/3) − 1 = 1.7171… − 1
    r = metric("cagr", fi("revenue", 100, "2025-Q1"), fi("revenue", 225, "2026-Q3"),
               business_model="marketplace")
    assert approx(r.value, str((Decimal("2.25") ** (Decimal(2) / Decimal(3)) - 1) * 100))


def test_cagr_needs_a_full_year():
    r = metric("cagr", fi("revenue", 100, "2026-Q1"), fi("revenue", 200, "2026-Q3"))
    assert r.status == MISSING


def test_cagr_from_zero_is_not_meaningful():
    r = metric("cagr", fi("revenue", 0, "2025"), fi("revenue", 100, "2026"))
    assert r.status == MEANINGLESS and "start value is 0" in r.reason


# --- 6–8 margins and cash ------------------------------------------------------------------------

def test_gross_margin_can_be_negative():
    r = metric("gross_margin", fi("revenue", 100, "2026-Q3"), fi("cogs", 150, "2026-Q3"))
    assert approx(r.value, "-50")  # (100 − 150) / 100


def test_reported_gross_margin_is_used_when_it_cant_be_calculated():
    r = metric("gross_margin", fi("gross_margin", 70, "2026-Q3"))
    assert r.value == 70 and r.formula == "reported by the company"


def test_reported_vs_calculated_mismatch_is_flagged(demo):     # decision 10
    r = demo.get("gross_margin")
    assert r.value == 80 and any("82.0%" in f for f in r.flags)


def test_small_gross_margin_difference_is_not_flagged():
    r = metric("gross_margin", fi("revenue", 100, "2026-Q3"), fi("cogs", 20, "2026-Q3"),
               fi("gross_margin", "80.5", "2026-Q3"))
    assert r.flags == []


def test_gross_margin_with_zero_revenue_is_not_meaningful():
    r = metric("gross_margin", fi("revenue", 0, "2026-Q3"), fi("cogs", 10, "2026-Q3"))
    assert r.status == MEANINGLESS


def test_gross_margin_inputs_must_cover_the_same_period():
    r = metric("gross_margin", fi("revenue", 300, "2026-Q3"), fi("cogs", 50, "2026-09"))
    assert r.status == INVALID and "line up" in r.reason


def test_gross_margin_missing_lists_what_is_absent():
    r = metric("gross_margin", fi("revenue", 300, "2026-Q3"))
    assert r.status == MISSING and r.missing == ["cogs"]


def test_negative_burn_is_flagged_as_cash_generation():
    r = metric("net_burn", fi("monthly_net_burn", -5000, "2026-10"))
    assert r.value == -5000 and "generated cash" in r.flags[0]


def test_runway_with_quarterly_burn_and_month_end_cash():
    r = metric("runway", fi("cash_balance", 90000, "2026-09"), fi("monthly_net_burn", 10000, "2026-Q3"))
    assert r.value == 9 and r.period == "2026-09"


@pytest.mark.parametrize("burn", [0, -1000])
def test_runway_not_applicable_when_not_burning(burn):
    r = metric("runway", fi("cash_balance", 1000, "2026-10"), fi("monthly_net_burn", burn, "2026-10"))
    assert r.status == NA


def test_runway_periods_must_line_up():
    r = metric("runway", fi("cash_balance", 1000, "2026-10"), fi("monthly_net_burn", 100, "2026-Q3"))
    assert r.status == INVALID


def test_runway_rejects_mixed_currencies():
    r = metric("runway", fi("cash_balance", 1000, "2026-10", unit="SGD"), fi("monthly_net_burn", 100, "2026-10"))
    assert r.status == INVALID and "currency" in r.reason


# --- 9–13 unit economics and churn --------------------------------------------------------------

def test_cac_with_no_new_customers_is_not_meaningful():
    r = metric("cac", fi("sales_marketing_spend", 1000, "2026-10"), fi("new_customers", 0, "2026-10"))
    assert r.status == MEANINGLESS


def test_cac_small_sample_flag_threshold():                    # decision 13
    small = metric("cac", fi("sales_marketing_spend", 1900, "2026-10"), fi("new_customers", 19, "2026-10"))
    large = metric("cac", fi("sales_marketing_spend", 2000, "2026-10"), fi("new_customers", 20, "2026-10"))
    assert small.flags and not large.flags


def churn_inputs(end, new, churned, period="2026-10"):
    return (fi("customers", end, period if "Q" not in period else "2026-09"),
            fi("new_customers", new, period), fi("churned_customers", churned, period))


def test_zero_churn_is_a_valid_value():
    assert metric("logo_churn", *churn_inputs(10, 2, 0)).value == 0


def test_churn_annualises_by_compounding():                     # decision 1
    # 1 lost from 13 → monthly 1/13; annual = 1 − (12/13)^12 ≈ 61.73%, not 12/13 ≈ 92%
    r = metric("logo_churn", *churn_inputs(14, 2, 1))
    expected = (1 - (Decimal(12) / 13) ** 12) * 100
    assert approx(r.extra_values["annualised_pct"], str(expected))


def test_quarterly_churn_is_converted_to_monthly():
    # start = 90 − 10 + 20 = 100; quarterly rate 20% → monthly 1 − 0.8^(1/3)
    r = metric("logo_churn", *churn_inputs(90, 10, 20, period="2026-Q3"))
    assert approx(r.value, str((1 - Decimal("0.8") ** (Decimal(1) / 3)) * 100))
    assert approx(r.extra_values["annualised_pct"], str((1 - Decimal("0.8") ** 4) * 100))


def test_churn_with_no_starting_customers_is_not_meaningful():
    assert metric("logo_churn", *churn_inputs(3, 3, 0)).status == MEANINGLESS


def test_churn_inputs_implying_negative_start_are_invalid():
    assert metric("logo_churn", *churn_inputs(5, 10, 0)).status == INVALID


def test_more_churned_than_existed_is_invalid():
    # start = 5 − 8 + 10 = 7, but 10 churned
    assert metric("logo_churn", *churn_inputs(5, 8, 10)).status == INVALID


def test_ltv_with_zero_churn_is_not_meaningful():                # decision 3
    r = metric("ltv", *churn_inputs(10, 2, 0), fi("mrr", 10000, "2026-10"), fi("gross_margin", 80, "2026-10"))
    assert r.status == MEANINGLESS and "infinite" in r.reason


def test_ltv_reports_what_its_dependencies_are_missing():
    r = metric("ltv", *churn_inputs(14, 2, 1))
    assert r.status == MISSING and "revenue" in r.missing and "Gross margin" in r.reason


def test_ltv_does_not_ask_for_inputs_that_are_present():
    r = metric("ltv", *churn_inputs(14, 2, 1), fi("mrr", 14000, "2026-10"))
    assert r.status == MISSING and "mrr" not in r.missing and "customers" not in r.missing


def test_extra_value_labels_are_readable():
    from ventureos.metrics.result import format_extra

    assert format_extra("demo-founder:stake_after_round_pct", Decimal(48)) == "demo-founder stake after round: 48.0%"
    assert format_extra("fcf_margin_pct", Decimal(-40)) == "FCF margin: -40.0%"


def test_ltv_with_zero_customers_at_end_is_not_meaningful():
    # start = 0 − 0 + 5 = 5, all 5 churned; revenue per customer is 0 / 0
    r = metric("ltv", *churn_inputs(0, 0, 5), fi("mrr", 0, "2026-10"), fi("gross_margin", 80, "2026-10"))
    assert r.status == MEANINGLESS


def test_ltv_cac_with_free_acquisition_is_not_meaningful():
    r = metric("ltv_cac", *churn_inputs(14, 2, 1), fi("mrr", 14000, "2026-10"), fi("gross_margin", 80, "2026-10"),
               fi("sales_marketing_spend", 0, "2026-10"))
    assert r.status == MEANINGLESS and "CAC is 0" in r.reason


def test_cac_payback_with_negative_margin_is_never_paid_back():
    r = metric("cac_payback", fi("sales_marketing_spend", 1000, "2026-10"), fi("new_customers", 1, "2026-10"),
               fi("mrr", 1000, "2026-10"), fi("customers", 1, "2026-10"), fi("gross_margin", -10, "2026-10"))
    assert r.status == MEANINGLESS and "never paid back" in r.reason


# --- 14–17 retention and efficiency -------------------------------------------------------------

def bridge(start, expansion, contraction, churned, period="2026-10", start_period="2026-09"):
    return (fi("mrr", start, start_period), fi("expansion_mrr", expansion, period),
            fi("contraction_mrr", contraction, period), fi("churned_mrr", churned, period))


def test_nrr_above_100_and_grr_capped_at_100():
    fs = bridge(1000, 300, 0, 0)
    assert metric("nrr", *fs).value == 130 and metric("grr", *fs).value == 100


def test_retention_names_the_missing_starting_mrr():
    r = metric("nrr", *bridge(1000, 0, 0, 0, start_period="2026-07"))
    assert r.status == MISSING and r.missing == ["mrr for 2026-09"]


def test_retention_rejects_losing_more_than_existed():
    assert metric("grr", *bridge(1000, 0, 600, 600)).status == INVALID


def test_monthly_nrr_is_labelled_not_annualised(demo):              # decision 6
    r = demo.get("nrr")
    assert r.value == Decimal("102.5") and "not annualised" in r.flags[0]


def test_annual_window_needs_no_label():
    # 2026 movements, starting MRR at the end of 2025-12
    r = metric("nrr", *bridge(1000, 100, 0, 0, period="2026", start_period="2025-12"))
    assert r.value == 110 and r.flags == []


def test_quarterly_retention_uses_mrr_before_the_quarter():
    r = metric("grr", *bridge(1000, 0, 50, 50, period="2026-Q3", start_period="2026-06"))
    assert r.value == 90 and "quarterly" in r.flags[0]


def test_burn_multiple_when_arr_shrinks_is_flagged():              # decision 4
    r = metric("burn_multiple", fi("monthly_net_burn", 1000, "2026-10"),
               fi("mrr", 5000, "2026-09"), fi("mrr", 4000, "2026-10"))
    assert r.status == MEANINGLESS and "flat or shrinking" in r.flags[0]


def test_burn_multiple_not_applicable_when_cash_generative():
    r = metric("burn_multiple", fi("monthly_net_burn", -100, "2026-10"),
               fi("mrr", 4000, "2026-09"), fi("mrr", 5000, "2026-10"))
    assert r.status == NA


def test_burn_multiple_monthly():
    # burned 12,000 in October; ARR grew (11,000 − 10,000) × 12 = 12,000 → 1.0
    r = metric("burn_multiple", fi("monthly_net_burn", 12000, "2026-10"),
               fi("mrr", 10000, "2026-09"), fi("mrr", 11000, "2026-10"))
    assert r.value == 1


def test_rule_of_40_names_missing_inputs():
    r = metric("rule_of_40", fi("revenue", 100, "2026"))
    assert r.status == MISSING and r.missing == ["revenue for 2025", "monthly_net_burn for 2026"]


def test_rule_of_40_with_zero_prior_revenue_is_not_meaningful():
    r = metric("rule_of_40", fi("revenue", 0, "2025"), fi("revenue", 100, "2026"), fi("monthly_net_burn", 1, "2026"))
    assert r.status == MEANINGLESS


def test_rule_of_40_stage_note_never_hides_the_value(demo):        # decision 7
    r = demo.get("rule_of_40")
    assert r.status == OK and "Series A" in r.stage_note


# --- 18–20 valuation ------------------------------------------------------------------------------

def test_founder_dilution(demo):
    # 60% before × (1 − 20%) = 48%
    assert demo.get("investor_ownership").extra_values["demo-founder:stake_after_round_pct"] == 48


def test_safe_round_not_applicable():                                # decision 11
    r = metric("post_money", current_raise={"target_amount": money(500000), "instrument": "safe",
                                            "pre_money": money(5000000)})
    assert r.status == NA and "safe" in r.reason


def test_unknown_instrument_is_flagged():
    r = metric("post_money", current_raise={"target_amount": money(700000), "pre_money": money(5000000)})
    assert r.value == 5700000 and "instrument unknown" in r.flags[0]


def test_valuation_rejects_mixed_currencies():
    r = metric("post_money", current_raise={"target_amount": money(1, "SGD"), "instrument": "equity",
                                            "pre_money": money(10)})
    assert r.status == INVALID


def test_no_round_recorded_is_missing():
    assert metric("pre_money").status == MISSING


def test_latest_round_is_used_and_as_of_ignores_later_rounds():
    rounds = [
        {"stage": "seed", "announced": "2026-03-01", "amount": money(2000000), "instrument": "equity",
         "pre_money": money(8000000), "provenance": "founder_claim", "source": "t"},
        {"stage": "pre_seed", "announced": "2025-01-15", "amount": money(500000), "instrument": "equity",
         "pre_money": money(2000000), "provenance": "founder_claim", "source": "t"},
    ]
    assert metric("post_money", funding_history=rounds).value == 10000000
    early = metric("investor_ownership", funding_history=rounds, as_of="2025-12")
    assert early.value == 20 and early.period == "2025-01"   # 0.5M / 2.5M


def test_as_of_ignores_later_inputs(demo):
    loaded, _ = load_venture(DEMO)
    r = compute_all(loaded.venture, as_of="2026-09")
    assert r.get("mrr").value == 40000
    assert r.get("mom_growth").missing == ["mrr for 2026-08"]


# --- Intake rules added in M2 (decision 12) --------------------------------------------------------

@pytest.mark.parametrize("name,value", [("customers", -1), ("revenue", -10), ("cash_balance", -1)])
def test_negative_inputs_rejected(name, value):
    with pytest.raises(ValueError, match="cannot be negative"):
        venture(fi(name, value, "2026-10"))


def test_negative_burn_and_margin_allowed():
    venture(fi("monthly_net_burn", -100, "2026-10"), fi("gross_margin", -20, "2026-10"))


def test_gross_margin_over_100_rejected():
    with pytest.raises(ValueError, match="cannot exceed 100"):
        venture(fi("gross_margin", 101, "2026-10"))


def test_negative_pre_money_rejected():
    with pytest.raises(ValueError, match="cannot be negative"):
        venture(current_raise={"pre_money": money(-1)})


def test_equity_over_100_rejected():
    v = minimal_venture()
    v["team"][0]["equity_pct"] = {"value": 120, "unit": "pct", "provenance": "founder_claim"}
    with pytest.raises(ValueError, match="between 0 and 100"):
        VentureProfile.model_validate(v)


# --- CLI and runs ---------------------------------------------------------------------------------

runner = CliRunner()


def test_cli_metrics_on_demo():
    result = runner.invoke(app, ["metrics", str(DEMO)])
    assert result.exit_code == 0 and "20 ok" in result.output and "USD 504,000" in result.output


def test_cli_metrics_on_akro():
    result = runner.invoke(app, ["metrics", str(AKRO)])
    assert result.exit_code == 0 and "20 missing inputs" in result.output


def test_cli_metrics_json_keeps_exact_decimals():
    result = runner.invoke(app, ["metrics", str(DEMO), "--json"])
    data = json.loads(result.output)
    arr = next(r for r in data["results"] if r["metric"] == "arr")
    assert arr["value"] == "504000"   # a string, so no float rounding


def test_cli_metrics_rejects_bad_as_of():
    assert runner.invoke(app, ["metrics", str(DEMO), "--as-of", "2026-13"]).exit_code == 1


def test_cli_run_writes_metrics_json(data_dir):
    vdir = data_dir()
    assert runner.invoke(app, ["run", str(vdir)]).exit_code == 0
    (run_dir,) = (vdir / "runs").iterdir()
    assert json.loads((run_dir / "run.json").read_text())["stages_completed"] == ["intake", "metrics", "evidence"]
    metrics = json.loads((run_dir / "metrics.json").read_text())
    assert metrics["venture_id"] == "testco" and len(metrics["results"]) == 20


def test_create_run_rejects_unsafe_output_names(data_dir):
    from ventureos.runs import create_run

    loaded, _ = load_venture(data_dir())
    with pytest.raises(ValueError):
        create_run(loaded, ["intake"], outputs={"../escape.json": "{}"})
