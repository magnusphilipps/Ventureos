"""Tests for the Evidence Framework (M3): the ledger, its IDs, sources and checks."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from typer.testing import CliRunner

from conftest import REPO, minimal_person, minimal_venture
from ventureos.cli import app
from ventureos.evidence import EvidenceKind, LedgerIntegrityError, build_ledger
from ventureos.evidence.ids import normalise_reference, source_id
from ventureos.evidence.models import EvidenceItem, Ledger, Subject
from ventureos.intake import load_venture
from ventureos.metrics import compute_all

DEMO = REPO / "tests" / "fixtures" / "ventures" / "demo-saas"
AKRO = REPO / "data" / "ventures" / "akro"


def ledger_for(path):
    loaded, report = load_venture(path)
    assert report.ok, report.errors
    return build_ledger(loaded, compute_all(loaded.venture))


def ledger_from(data_dir, venture=None, person=None):
    return ledger_for(data_dir(venture=venture, person=person))


def fi(name, value, period, unit="USD", provenance="founder_claim", source="deck"):
    return {"name": name, "value": value, "unit": unit, "period": period, "provenance": provenance, "source": source}


def with_financials(*fs):
    v = minimal_venture()
    v["financials"] = list(fs)
    return v


@pytest.fixture(scope="module")
def akro():
    return ledger_for(AKRO)


@pytest.fixture(scope="module")
def demo():
    return ledger_for(DEMO)


# --- The two golden cases -------------------------------------------------------------------

def test_akro_rests_on_one_non_independent_source(akro):
    assert len(akro.sources) == 1
    (src,) = akro.sources
    assert not src.independent and src.cited_by == 13
    assert "technode.global" in src.reference


def test_akro_item_counts(akro):
    # 1 description + 8 claims + 1 headcount + 2 team + 1 founder role + 1 round + 10 unknowns + 14 missing inputs
    assert len(akro.items) == 38
    counts = {k: len(akro.by_kind(k)) for k in EvidenceKind}
    assert counts == {EvidenceKind.CLAIM: 9, EvidenceKind.FACT: 2, EvidenceKind.METRIC: 0,
                      EvidenceKind.PROFILE: 3, EvidenceKind.UNKNOWN: 24}


def test_akro_accuracy_claim_is_recorded_as_competition_claim(akro):
    (item,) = [i for i in akro.items if "frontier AI models" in i.statement]
    assert (item.kind, str(item.subject), item.topic, item.provenance.value) == \
           ("claim", "venture:akro", "competition", "founder_claim")


def test_akro_uncited_listed_source_is_a_warning(akro):
    assert any("akro.ai" in w and "not cited" in w for w in akro.warnings)


def test_demo_saas_has_metric_lineage_and_one_discrepancy(demo):
    assert len(demo.by_kind("metric")) == 20
    assert all(m.derived_from for m in demo.by_kind("metric"))
    assert [d.check for d in demo.discrepancies] == ["reported_vs_calculated"]
    assert {(c.check, c.passed) for c in demo.checks} == {
        ("reported_vs_calculated", False), ("mrr_bridge", True), ("customer_roll_forward", True)}


# --- Mapping intake to evidence ----------------------------------------------------------------

def test_every_founder_claim_becomes_a_claim(data_dir):
    v = minimal_venture()
    v["founder_claims"] = [{"statement": "We have no competitors", "topic": "competition",
                            "provenance": "founder_claim", "source": "deck p.9"}]
    ledger = ledger_from(data_dir, v)
    (item,) = [i for i in ledger.items if i.statement == "We have no competitors"]
    assert item.kind == "claim" and item.topic == "competition"
    assert item.origins == ["venture.yaml: founder_claims[0]"]


def test_financial_inputs_become_facts_with_topics(demo):
    mrr = next(i for i in demo.items if i.kind == "fact" and i.statement.startswith("mrr: USD 42,000"))
    burn = next(i for i in demo.items if i.statement.startswith("monthly_net_burn"))
    assert (mrr.topic, mrr.value, mrr.period) == ("traction", Decimal(42000), "2026-10")
    assert (burn.topic, burn.provenance.value) == ("financials", "verified")


def test_person_evidence_has_the_person_as_subject(akro):
    items = akro.by_subject("person:marcus-quek")
    assert {i.kind for i in items} == {EvidenceKind.PROFILE} and len(items) == 2


def test_unidentified_founder_stays_on_the_venture(akro):
    (item,) = [i for i in akro.items if i.statement.startswith("Unidentified team member")]
    assert str(item.subject) == "venture:akro" and item.provenance.value == "inference"


def test_founder_with_no_roles_adds_only_the_team_entry(data_dir):
    p = minimal_person()
    p["roles"] = []
    ledger = ledger_from(data_dir, person=p)
    assert [i.statement for i in ledger.by_subject("person:jane-tan")] == ["CEO of TestCo"]


def test_education_and_skills_are_recorded(data_dir):
    p = minimal_person()
    p["education"] = [{"institution": "NUS", "qualification": "BEng", "year": 2015, "provenance": "founder_claim"}]
    p["skills_claimed"] = [{"statement": "Expert in OCR", "provenance": "founder_claim"}]
    statements = [i.statement for i in ledger_from(data_dir, person=p).by_subject("person:jane-tan")]
    assert "BEng at NUS (2015)" in statements and "Expert in OCR" in statements


def test_funding_round_is_its_own_subject(akro):
    (item,) = akro.by_subject("funding_round:akro/pre_seed-2026-06-30")
    assert item.value == 700000 and "Amigos Venture Capital" in item.statement


def test_current_raise_and_equity(demo):
    raise_items = demo.by_subject("funding_round:demo-saas/current-raise")
    assert {i.value for i in raise_items} == {Decimal(2000000), Decimal(8000000)}
    equity = next(i for i in demo.by_subject("person:demo-founder") if i.kind == "fact")
    assert equity.value == 60 and equity.unit == "pct"


def test_venture_unknowns_and_missing_inputs_are_both_unknowns(akro):
    texts = [i.statement for i in akro.by_kind("unknown")]
    assert "Monthly burn and runway" in texts            # from venture.yaml
    assert "monthly_net_burn is unknown" in texts         # from M2; deliberately not merged (decision 7)


def test_missing_inputs_are_listed_once_with_what_they_block(akro):
    (cash,) = [i for i in akro.items if i.statement == "cash_balance is unknown"]
    assert cash.blocks == ["runway"]
    (mrr,) = [i for i in akro.items if i.statement == "mrr is unknown"]
    assert {"mrr", "arr", "ltv", "burn_multiple"} <= set(mrr.blocks)


def test_metric_lineage_reaches_the_inputs(demo):
    ltv = next(i for i in demo.by_kind("metric") if i.statement.startswith("LTV:"))
    parents = [demo.get(d) for d in ltv.derived_from]
    assert {p.kind for p in parents} == {EvidenceKind.FACT, EvidenceKind.METRIC}
    assert any(p.statement.startswith("Logo churn") for p in parents)


def test_metric_caveats_carry_over(demo):
    cac = next(i for i in demo.by_kind("metric") if i.statement.startswith("CAC:"))
    assert any("small sample" in c for c in cac.caveats)


def test_metrics_cite_sources_only_through_their_inputs(demo):
    assert all(m.source_ids == [] for m in demo.by_kind("metric"))


# --- Stable IDs (decision 5) ----------------------------------------------------------------------

def test_same_input_gives_same_ids(demo):
    again = ledger_for(DEMO)
    assert [i.id for i in again.items] == [i.id for i in demo.items]


def test_reordering_yaml_entries_keeps_ids(data_dir):
    claims = [{"statement": s, "provenance": "founder_claim", "source": "deck"} for s in ("A", "B", "C")]
    v = minimal_venture()
    v["founder_claims"] = claims
    first = {i.statement: i.id for i in ledger_from(data_dir, v).items}
    v["founder_claims"] = list(reversed(claims))
    second = {i.statement: i.id for i in ledger_from(data_dir, v).items}
    assert first == second


def test_changing_a_claim_changes_its_id(data_dir):
    v = minimal_venture()
    v["founder_claims"] = [{"statement": "We have 10 customers", "provenance": "founder_claim"}]
    before = next(i.id for i in ledger_from(data_dir, v).items if "customers" in i.statement)
    v["founder_claims"][0]["statement"] = "We have 12 customers"
    after = next(i.id for i in ledger_from(data_dir, v).items if "customers" in i.statement)
    assert before != after and before.startswith("ev-claim-")


def test_identical_claims_merge_and_keep_both_origins_and_sources(data_dir):
    v = minimal_venture()
    v["founder_claims"] = [
        {"statement": "Best in class", "provenance": "founder_claim", "source": "deck"},
        {"statement": "Best in class", "provenance": "founder_claim", "source": "website"},
    ]
    (item,) = [i for i in ledger_from(data_dir, v).items if i.statement == "Best in class"]
    assert len(item.origins) == 2 and len(item.source_ids) == 2


def test_id_prefixes(demo):
    prefixes = {i.id.split("-")[1] for i in demo.items}
    assert prefixes == {"claim", "fact", "metr", "prof", "unkn"}
    assert all(s.id.startswith("src-") for s in demo.sources)
    assert all(d.id.startswith("dx-") for d in demo.discrepancies)


# --- Sources and independence (decision 4) --------------------------------------------------------

@pytest.mark.parametrize("a,b", [
    ("https://Example.com/a/", "https://example.com/a"),
    ("  https://example.com/a ", "https://example.com/a"),
    ("HTTPS://EXAMPLE.COM/Path", "https://example.com/Path"),   # path case is kept
])
def test_reference_normalisation(a, b):
    assert normalise_reference(a) == b and source_id(a) == source_id(b)


def test_verified_only_source_is_independent(demo):
    bank = next(s for s in demo.sources if s.reference == "synthetic: bank statements")
    deck = next(s for s in demo.sources if s.reference == "synthetic: deck")
    assert bank.independent and not deck.independent


def test_source_cited_both_ways_is_not_independent_and_warns(data_dir):
    v = with_financials(fi("mrr", 1000, "2026-10", source="report.pdf"),
                        fi("cash_balance", 5000, "2026-10", provenance="external", source="report.pdf"))
    ledger = ledger_from(data_dir, v)
    src = next(s for s in ledger.sources if s.reference == "report.pdf")
    assert not src.independent
    assert any("report.pdf" in w and "check its labels" in w for w in ledger.warnings)


def test_venture_with_no_sources(data_dir):
    v = minimal_venture()
    v["description"].pop("source")
    v["team"][0].pop("source")
    v["financials"][0].pop("source")
    p = minimal_person()
    p["roles"][0].pop("source")
    ledger = ledger_from(data_dir, v, p)
    assert ledger.sources == [] and ledger.items


# --- Consistency checks (decision 6) --------------------------------------------------------------

def bridge(end_mrr, start=40000, new=1000, expansion=3000, contraction=500, churned=1500):
    return [fi("mrr", start, "2026-09"), fi("mrr", end_mrr, "2026-10"), fi("new_mrr", new, "2026-10"),
            fi("expansion_mrr", expansion, "2026-10"), fi("contraction_mrr", contraction, "2026-10"),
            fi("churned_mrr", churned, "2026-10")]


def test_mrr_bridge_passes_within_one_percent(data_dir):
    # expected 42,000; 42,400 is 0.95% off
    ledger = ledger_from(data_dir, with_financials(*bridge(42400)))
    assert [c.passed for c in ledger.checks if c.check == "mrr_bridge"] == [True]


def test_mrr_bridge_fails_beyond_one_percent(data_dir):
    ledger = ledger_from(data_dir, with_financials(*bridge(45000)))
    (dx,) = ledger.discrepancies
    assert (dx.check, dx.expected, dx.actual) == ("mrr_bridge", Decimal(42000), Decimal(45000))
    assert len(dx.evidence_ids) == 6
    end = next(i for i in ledger.items if i.statement.startswith("mrr: USD 45,000"))
    assert set(end.contradicts) == set(dx.evidence_ids) - {end.id}


def test_mrr_bridge_skipped_without_new_mrr(data_dir):
    fs = [f for f in bridge(99999) if f["name"] != "new_mrr"]
    ledger = ledger_from(data_dir, with_financials(*fs))
    assert ledger.checks == [] and ledger.discrepancies == []


def customers(start, new, churned, end):
    return [fi("customers", start, "2026-09", unit="count"), fi("new_customers", new, "2026-10", unit="count"),
            fi("churned_customers", churned, "2026-10", unit="count"), fi("customers", end, "2026-10", unit="count")]


@pytest.mark.parametrize("end,passed", [(14, True), (15, True), (16, False), (12, False)])
def test_customer_roll_forward_tolerance_is_one_customer(data_dir, end, passed):
    # 13 + 2 − 1 = 14
    ledger = ledger_from(data_dir, with_financials(*customers(13, 2, 1, end)))
    (check,) = [c for c in ledger.checks if c.check == "customer_roll_forward"]
    assert check.passed is passed and bool(ledger.discrepancies) is not passed


def test_customer_roll_forward_skipped_without_previous_count(data_dir):
    fs = [f for f in customers(13, 2, 1, 20) if f["period"] != "2026-09"]
    assert ledger_from(data_dir, with_financials(*fs)).checks == []


def test_gross_margin_discrepancy_links_fact_and_metric(demo):
    (dx,) = demo.discrepancies
    kinds = {demo.get(e).kind for e in dx.evidence_ids}
    assert kinds == {EvidenceKind.FACT, EvidenceKind.METRIC}
    assert (dx.expected, dx.actual) == (Decimal(80), Decimal(82))


# --- Integrity and citations ----------------------------------------------------------------------

def item(id_, **kw):
    return EvidenceItem(id=id_, kind="claim", subject=Subject(kind="venture", id="x"), topic="other",
                        statement="s", provenance="founder_claim", origins=["test"], **kw)


def test_check_citations_returns_only_unknown_ids(demo):
    real = demo.items[0].id
    assert demo.check_citations([real, "ev-claim-00000000", demo.discrepancies[0].id]) == ["ev-claim-00000000"]


@pytest.mark.parametrize("kw", [{"derived_from": ["ev-fact-missing"]}, {"source_ids": ["src-missing"]},
                                {"contradicts": ["ev-x"]}])
def test_dangling_references_fail_loudly(kw):
    ledger = Ledger(venture_id="x", items=[item("ev-claim-1", **kw)], sources=[])
    with pytest.raises(LedgerIntegrityError):
        ledger.validate_integrity()


def test_duplicate_ids_fail_loudly():
    with pytest.raises(LedgerIntegrityError, match="duplicate"):
        Ledger(venture_id="x", items=[item("ev-claim-1"), item("ev-claim-1")], sources=[]).validate_integrity()


# --- CLI and runs -------------------------------------------------------------------------------------

runner = CliRunner()


def test_cli_evidence_on_akro():
    out = runner.invoke(app, ["evidence", str(AKRO)])
    assert out.exit_code == 0
    assert "38 evidence items · 1 source(s) (0 independent)" in out.output


def test_cli_evidence_filters():
    out = runner.invoke(app, ["evidence", str(AKRO), "--subject", "person:marcus-quek"])
    assert "showing 2 matching item(s)" in out.output and "Sources" not in out.output
    out = runner.invoke(app, ["evidence", str(AKRO), "--kind", "unknown"])
    assert "showing 24 matching item(s)" in out.output


def test_cli_evidence_rejects_bad_kind():
    assert runner.invoke(app, ["evidence", str(AKRO), "--kind", "rumour"]).exit_code == 1


def test_cli_evidence_json_on_demo():
    out = runner.invoke(app, ["evidence", str(DEMO), "--json"])
    data = json.loads(out.output)
    assert data["venture_id"] == "demo-saas" and len(data["discrepancies"]) == 1


def test_cli_run_writes_evidence_json(data_dir):
    vdir = data_dir()
    assert runner.invoke(app, ["run", str(vdir)]).exit_code == 0
    (run_dir,) = (vdir / "runs").iterdir()
    ledger = json.loads((run_dir / "evidence.json").read_text())
    assert ledger["venture_id"] == "testco" and ledger["items"]
