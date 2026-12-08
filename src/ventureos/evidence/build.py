"""The evidence stage: turn intake (M1) and metrics (M2) into one ledger.

    build_ledger(loaded, metrics) -> Ledger

Plain function, typed inputs and output (ADR 0004). It reads nothing but
its arguments, and the ledger is rebuilt from scratch for every run (ADR 0006).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ventureos.intake import LoadedVenture
from ventureos.metrics import MetricResult, MetricsReport, MetricStatus
from ventureos.metrics.calculators import Context
from ventureos.models import KNOWN_FINANCIAL_INPUTS, Fact, FinancialInput, Provenance, weakest
from ventureos.models.common import ClaimTopic
from ventureos.models.venture import FundingRound, Raise

from .checks import EvidenceIndex, run_checks
from .ids import evidence_id, source_id
from .models import EvidenceItem, EvidenceKind, Ledger, LedgerIntegrityError, Source, Subject

INDEPENDENT_PROVENANCE = {Provenance.VERIFIED, Provenance.EXTERNAL}

TRACTION_INPUTS = {"mrr", "new_mrr", "expansion_mrr", "contraction_mrr", "churned_mrr", "customers",
                   "new_customers", "churned_customers", "users", "monthly_active_users"}
TRACTION_METRICS = {"mrr", "arr", "mom_growth", "yoy_growth", "cagr", "logo_churn", "grr", "nrr"}


def input_topic(name: str) -> ClaimTopic:
    """'mrr' -> traction, 'headcount' -> team, 'cash_balance' -> financials.
    Also accepts M2's missing-input phrases like 'mrr for 2026-09'."""
    base = name.split()[0]
    if base in TRACTION_INPUTS:
        return "traction"
    if base == "headcount":
        return "team"
    return "financials"


# --- Building up the ledger ------------------------------------------------------------

@dataclass
class _Builder:
    items: dict[str, EvidenceItem] = field(default_factory=dict)   # insertion-ordered
    references: dict[str, str] = field(default_factory=dict)       # source id -> first spelling seen
    index: EvidenceIndex = field(default_factory=dict)             # (input name, period) -> evidence id

    def add(self, kind: EvidenceKind, subject: Subject, topic: ClaimTopic, statement: str,
            provenance: Provenance, origin: str, *, sources: list[str | None] = (),
            value: Decimal | None = None, unit: str | None = None, period: str | None = None,
            as_of: date | None = None, derived_from: list[str] = (), blocks: list[str] = (),
            caveats: list[str] = ()) -> str:
        eid = evidence_id(kind.value, str(subject), statement, value, unit, period, provenance.value)
        source_ids = []
        for ref in sources:
            if ref:
                sid = source_id(ref)
                self.references.setdefault(sid, ref.strip())
                source_ids.append(sid)

        existing = self.items.get(eid)
        if existing is not None:
            same = (existing.kind, str(existing.subject), existing.statement, existing.value,
                    existing.unit, existing.period, existing.provenance) == \
                   (kind, str(subject), statement, value, unit, period, provenance)
            if not same:
                raise LedgerIntegrityError(f"ID collision on {eid}: two different items hash to the same ID")
            # Identical item recorded twice: one item, every origin and source kept (decision 5).
            existing.origins = _merge(existing.origins, [origin])
            existing.source_ids = _merge(existing.source_ids, source_ids)
            existing.blocks = _merge(existing.blocks, list(blocks))
            return eid

        self.items[eid] = EvidenceItem(
            id=eid, kind=kind, subject=subject, topic=topic, statement=statement,
            value=value, unit=unit, period=period, provenance=provenance,
            source_ids=_merge([], source_ids), derived_from=list(derived_from), blocks=list(blocks),
            caveats=list(caveats), origins=[origin], as_of=as_of,
        )
        return eid


def _merge(a: list[str], b: list[str]) -> list[str]:
    return list(dict.fromkeys([*a, *b]))


# --- Readable statements -----------------------------------------------------------------

def _amount(value: Decimal, unit: str) -> str:
    if unit == "pct":
        return f"{value:,f}%"
    if unit == "count":
        return f"{value:,}"
    return f"{unit} {value:,}"


def _fact_statement(f: FinancialInput) -> str:
    meaning = KNOWN_FINANCIAL_INPUTS[f.name][1]
    text = f"{f.name}: {_amount(f.value, f.unit)}" + (f" ({f.period})" if f.period else "") + f" — {meaning}"
    return text + (f". Note: {f.note}" if f.note else "")


def _stage(value: str) -> str:
    return value.replace("_", "-")


# --- The stage -----------------------------------------------------------------------------

def build_ledger(loaded: LoadedVenture, metrics: MetricsReport) -> Ledger:
    v = loaded.venture
    b = _Builder()
    venture = Subject(kind="venture", id=v.id)
    C, F, P, U, M = (EvidenceKind.CLAIM, EvidenceKind.FACT, EvidenceKind.PROFILE,
                     EvidenceKind.UNKNOWN, EvidenceKind.METRIC)

    # What the company says about itself
    d = v.description
    b.add(C, venture, d.topic, d.statement, d.provenance, "venture.yaml: description",
          sources=[d.source], as_of=d.as_of)
    for i, c in enumerate(v.founder_claims):
        b.add(C, venture, c.topic, c.statement, c.provenance, f"venture.yaml: founder_claims[{i}]",
              sources=[c.source], as_of=c.as_of)

    # Numbers
    for i, f in enumerate(v.financials):
        eid = b.add(F, venture, input_topic(f.name), _fact_statement(f), f.provenance,
                    f"venture.yaml: financials[{i}]", sources=[f.source], value=f.value, unit=f.unit,
                    period=f.period, as_of=f.as_of)
        b.index[(f.name, f.period)] = eid

    # The team, as the venture describes it
    for i, m in enumerate(v.team):
        if m.person_id:
            subject = Subject(kind="person", id=m.person_id)
            statement = f"{m.role} of {v.name}"
        else:
            subject = venture
            statement = f"Unidentified team member ({m.role}): {m.description}"
        if m.full_time is not None:
            statement += " (full-time)" if m.full_time else " (part-time)"
        b.add(P, subject, "team", statement, m.provenance, f"venture.yaml: team[{i}]",
              sources=[m.source], as_of=m.as_of)
        if m.equity_pct is not None:
            e = m.equity_pct
            eid = b.add(F, subject, "team", f"Holds {_amount(e.value, 'pct')} of {v.name}'s equity",
                        e.provenance, f"venture.yaml: team[{i}].equity_pct", sources=[e.source],
                        value=e.value, unit="pct", period=e.period, as_of=e.as_of)
            b.index[(f"equity_pct:{m.person_id or m.role}", e.period)] = eid

    # Each founder's own file
    for pid, person in loaded.founders.items():
        subject = Subject(kind="person", id=pid)
        for i, r in enumerate(person.roles):
            span = f" ({r.start or '?'}–{r.end or ('present' if r.current else '?')})" if (r.start or r.end) else \
                (" (current)" if r.current else "")
            text = f"{r.title} at {r.organisation}{span}" + (f": {r.description}" if r.description else "")
            b.add(P, subject, "team", text, r.provenance, f"people/{pid}.yaml: roles[{i}]",
                  sources=[r.source], as_of=r.as_of)
        for i, ed in enumerate(person.education):
            text = f"{ed.qualification or 'Studied'} at {ed.institution}" + (f" ({ed.year})" if ed.year else "")
            b.add(P, subject, "team", text, ed.provenance, f"people/{pid}.yaml: education[{i}]",
                  sources=[ed.source], as_of=ed.as_of)
        for i, c in enumerate(person.skills_claimed):
            b.add(C, subject, "team", c.statement, c.provenance, f"people/{pid}.yaml: skills_claimed[{i}]",
                  sources=[c.source], as_of=c.as_of)

    # Funding
    for i, fr in enumerate(v.funding_history):
        _add_round(b, v.id, v.name, fr, i)
    if v.current_raise is not None:
        _add_raise(b, v.id, v.current_raise)

    # What we know we don't know: the venture's own list…
    for i, text in enumerate(v.unknowns):
        b.add(U, venture, "other", text, Provenance.UNKNOWN, f"venture.yaml: unknowns[{i}]")

    # …and what M2 needed but didn't find, once per input (decision 7)
    blocked: dict[str, list[str]] = {}
    for r in metrics.results:
        if r.ok:
            eid = b.add(M, venture, "traction" if r.metric in TRACTION_METRICS else "financials",
                        f"{r.name}: {r.display_value()}" + (f" ({r.period})" if r.period else "") + f" = {r.formula}",
                        r.provenance, f"metrics: {r.metric}", value=r.value, unit=r.unit, period=r.period,
                        derived_from=[_resolve(b, r, inp.name, inp.period) for inp in r.inputs],
                        caveats=r.flags)
            b.index[(f"metric:{r.metric}", r.period)] = eid
        elif r.status == MetricStatus.MISSING_INPUTS:
            for name in r.missing:
                blocked.setdefault(name, []).append(r.metric)
    for name, metric_ids in blocked.items():
        b.add(U, venture, input_topic(name), f"{name} is unknown", Provenance.UNKNOWN,
              "metrics: missing inputs", blocks=metric_ids)

    # Consistency checks; disagreeing items point at each other
    checks, discrepancies = run_checks(Context(v), metrics, b.index)
    for dx in discrepancies:
        for eid in dx.evidence_ids:
            item = b.items[eid]
            item.contradicts = _merge(item.contradicts, [o for o in dx.evidence_ids if o != eid])

    sources, warnings = _sources(b, v.sources)
    ledger = Ledger(venture_id=v.id, items=list(b.items.values()), sources=sources,
                    checks=checks, discrepancies=discrepancies, warnings=warnings)
    ledger.validate_integrity()
    return ledger


def _resolve(b: _Builder, r: MetricResult, name: str, period: str | None) -> str:
    try:
        return b.index[(name, period)]
    except KeyError:
        raise LedgerIntegrityError(f"metric '{r.metric}' used {name} ({period}), which isn't in the ledger") from None


def _round_subject(venture_id: str, fr: FundingRound, i: int) -> Subject:
    return Subject(kind="funding_round", id=f"{venture_id}/{fr.stage.value}-{fr.announced or i}")


def _add_round(b: _Builder, venture_id: str, venture_name: str, fr: FundingRound, i: int) -> None:
    subject = _round_subject(venture_id, fr, i)
    period = f"{fr.announced:%Y-%m}" if fr.announced else None   # matches the period M2 gives the round
    parts = [f"{_stage(fr.stage.value).capitalize()} round"]
    if fr.amount:
        parts[0] += f" of {_amount(fr.amount.value, fr.amount.unit)}"
    if fr.announced:
        parts[0] += f", announced {fr.announced}"
    parts.append(f"instrument: {fr.instrument.value}")
    if fr.lead_investors:
        parts.append(f"led by {', '.join(fr.lead_investors)}")
    if fr.other_investors:
        parts.append(f"also: {', '.join(fr.other_investors)}")
    provenance = weakest(fr.provenance, fr.amount.provenance) if fr.amount else fr.provenance
    eid = b.add(EvidenceKind.FACT, subject, "financials", "; ".join(parts), provenance,
                f"venture.yaml: funding_history[{i}]",
                sources=[fr.source, fr.amount.source if fr.amount else None],
                value=fr.amount.value if fr.amount else None, unit=fr.amount.unit if fr.amount else None,
                period=period, as_of=fr.as_of)
    if fr.amount:
        b.index[("amount", period)] = eid
    if fr.pre_money:
        _add_pre_money(b, subject, fr.pre_money, period, f"venture.yaml: funding_history[{i}].pre_money")


def _add_raise(b: _Builder, venture_id: str, r: Raise) -> None:
    subject = Subject(kind="funding_round", id=f"{venture_id}/current-raise")
    if r.target_amount:
        t = r.target_amount
        eid = b.add(EvidenceKind.FACT, subject, "financials",
                    f"Raising {_amount(t.value, t.unit)} now; instrument: {r.instrument.value}",
                    t.provenance, "venture.yaml: current_raise.target_amount", sources=[t.source],
                    value=t.value, unit=t.unit, as_of=t.as_of)
        b.index[("amount", None)] = eid
    if r.pre_money:
        _add_pre_money(b, subject, r.pre_money, None, "venture.yaml: current_raise.pre_money")
    for i, c in enumerate(r.use_of_funds):
        b.add(EvidenceKind.CLAIM, subject, "financials", c.statement, c.provenance,
              f"venture.yaml: current_raise.use_of_funds[{i}]", sources=[c.source], as_of=c.as_of)


def _add_pre_money(b: _Builder, subject: Subject, f: Fact, period: str | None, origin: str) -> None:
    eid = b.add(EvidenceKind.FACT, subject, "financials", f"Pre-money valuation of {_amount(f.value, f.unit)}",
                f.provenance, origin, sources=[f.source], value=f.value, unit=f.unit, period=period, as_of=f.as_of)
    b.index[("pre_money", period)] = eid


def _sources(b: _Builder, listed: list[str]) -> tuple[list[Source], list[str]]:
    """A source is independent only if every item citing it is verified or external (decision 4)."""
    citing: dict[str, list[EvidenceItem]] = {}
    for item in b.items.values():
        for sid in item.source_ids:
            citing.setdefault(sid, []).append(item)

    sources, warnings = [], []
    for sid, items in citing.items():
        strong = [i for i in items if i.provenance in INDEPENDENT_PROVENANCE]
        if strong and len(strong) < len(items):
            warnings.append(f"{sid} ({b.references[sid]}) is cited as verified/external by {len(strong)} item(s) "
                            f"and as the company's own word by {len(items) - len(strong)}: check its labels")
        sources.append(Source(id=sid, reference=b.references[sid], independent=len(strong) == len(items),
                              cited_by=len(items)))

    for ref in listed:
        if source_id(ref) not in citing:
            warnings.append(f"listed in sources but not cited by any item: {ref}")
    return sources, warnings
