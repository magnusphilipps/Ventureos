"""The evidence ledger's data model.

Every piece of information VentureOS holds about a venture becomes one
EvidenceItem with a stable ID, a subject, a provenance and its sources.
Later stages judge only from the ledger and must cite its IDs.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from ventureos.models import Provenance
from ventureos.models.common import ClaimTopic, StrictModel

SubjectKind = Literal["venture", "person", "funding_round"]


class Subject(StrictModel):
    """What an evidence item is about. `topic` on the item says which aspect."""

    kind: SubjectKind
    id: str

    def __str__(self) -> str:
        return f"{self.kind}:{self.id}"


class EvidenceKind(StrEnum):
    CLAIM = "claim"        # text someone said
    FACT = "fact"          # a number with a unit (financial input, round amount, equity…)
    METRIC = "metric"      # an ok MetricResult from M2, linked to its inputs
    PROFILE = "profile"    # a founder's role, education or team membership
    UNKNOWN = "unknown"    # something we know we don't know


class Source(StrictModel):
    id: str                 # "src-5e1c09ab"
    reference: str          # URL or text, as first written at intake
    independent: bool       # False if any item citing it is not verified/external (decision 4)
    cited_by: int = 0       # number of items citing it directly


class EvidenceItem(StrictModel):
    id: str                                  # "ev-claim-3f2a91c0"
    kind: EvidenceKind
    subject: Subject
    topic: ClaimTopic
    statement: str                           # readable on its own
    value: Decimal | None = None
    unit: str | None = None
    period: str | None = None
    provenance: Provenance
    source_ids: list[str] = []
    derived_from: list[str] = []             # evidence IDs a metric was calculated from
    blocks: list[str] = []                   # unknowns from M2: the metrics they block
    caveats: list[str] = []                  # e.g. a metric's small-sample flag
    supports: list[str] = []                 # filled by later stages
    contradicts: list[str] = []              # filled by consistency checks
    origins: list[str]                       # where it came from: "venture.yaml: founder_claims[3]"
    as_of: date | None = None


class CheckResult(StrictModel):
    """One consistency check that ran. A failed check also produces a Discrepancy."""

    check: Literal["reported_vs_calculated", "mrr_bridge", "customer_roll_forward"]
    period: str | None
    passed: bool
    detail: str


class Discrepancy(StrictModel):
    id: str                                  # "dx-…"
    check: str
    period: str | None
    evidence_ids: list[str]                  # the items that disagree
    expected: Decimal
    actual: Decimal
    unit: str
    explanation: str


class LedgerIntegrityError(ValueError):
    """The ledger references something that doesn't exist. The stage must stop."""


class Ledger(StrictModel):
    venture_id: str
    items: list[EvidenceItem]
    sources: list[Source]
    checks: list[CheckResult] = []
    discrepancies: list[Discrepancy] = []
    warnings: list[str] = []

    def get(self, evidence_id: str) -> EvidenceItem:
        for item in self.items:
            if item.id == evidence_id:
                return item
        raise KeyError(evidence_id)

    def by_subject(self, subject: str) -> list[EvidenceItem]:
        """subject as written in the CLI: 'person:marcus-quek'."""
        return [i for i in self.items if str(i.subject) == subject]

    def by_kind(self, kind: EvidenceKind | str) -> list[EvidenceItem]:
        return [i for i in self.items if i.kind == kind]

    def check_citations(self, ids: list[str]) -> list[str]:
        """The IDs that don't exist in this ledger. From M4, an LLM answer citing
        any of these is rejected."""
        known = {i.id for i in self.items} | {d.id for d in self.discrepancies}
        return [i for i in ids if i not in known]

    def validate_integrity(self) -> None:
        """Every reference must point at something that exists. Raises on the first problem."""
        ids = [i.id for i in self.items]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise LedgerIntegrityError(f"duplicate evidence IDs: {sorted(dupes)}")
        known, sources = set(ids), {s.id for s in self.sources}
        for item in self.items:
            for ref, pool, what in ((item.source_ids, sources, "source"),
                                    (item.derived_from, known, "derived_from"),
                                    (item.supports, known, "supports"),
                                    (item.contradicts, known, "contradicts")):
                missing = [r for r in ref if r not in pool]
                if missing:
                    raise LedgerIntegrityError(f"{item.id}: {what} points at unknown IDs {missing}")
        for d in self.discrepancies:
            missing = [r for r in d.evidence_ids if r not in known]
            if missing:
                raise LedgerIntegrityError(f"{d.id}: points at unknown evidence {missing}")
