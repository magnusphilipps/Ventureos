"""Stable, content-derived IDs for evidence, sources and discrepancies.

An ID is a short fingerprint of *what an item says*, not of where it sits in
a file. So the same claim gets the same ID in every run, and a citation made
today still points at the same thing next year. See ADR 0006.
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlsplit, urlunsplit

HASH_LENGTH = 8   # 8 hex characters = 4 billion values; collisions are checked for anyway

KIND_PREFIX = {"claim": "claim", "fact": "fact", "metric": "metr", "profile": "prof", "unknown": "unkn"}


def short_hash(*parts: object) -> str:
    """sha256 over the parts, separated so ("ab", "c") and ("a", "bc") differ."""
    h = hashlib.sha256()
    for p in parts:
        h.update(("" if p is None else str(p)).encode())
        h.update(b"\x1f")
    return h.hexdigest()[:HASH_LENGTH]


def evidence_id(kind: str, *content: object) -> str:
    """e.g. evidence_id("claim", "venture:akro", "Higher accuracy…", ...) -> 'ev-claim-3f2a91c0'"""
    return f"ev-{KIND_PREFIX[kind]}-{short_hash(kind, *content)}"


def normalise_reference(reference: str) -> str:
    """Light clean-up so the same source isn't counted twice.

    Trims whitespace and a trailing slash; lowercases the scheme and domain of
    a URL (paths can be case-sensitive, so they're left alone).
    """
    ref = reference.strip()
    parts = urlsplit(ref)
    if parts.scheme.lower() in ("http", "https") and parts.netloc:
        ref = urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, parts.fragment))
    return ref.rstrip("/") if len(ref) > 1 else ref


def source_id(reference: str) -> str:
    return f"src-{short_hash(normalise_reference(reference))}"


def discrepancy_id(check: str, evidence_ids: list[str], period: str | None) -> str:
    return f"dx-{short_hash(check, period, *sorted(evidence_ids))}"
