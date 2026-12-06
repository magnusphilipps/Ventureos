"""Shared test fixtures: a tiny valid venture written to a temp folder."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent


def minimal_venture() -> dict:
    return {
        "id": "testco",
        "name": "TestCo",
        "stage": "seed",
        "sector": "B2B software",
        "business_model": "b2b_saas",
        "description": {"statement": "Does a thing.", "provenance": "founder_claim", "source": "deck p.1"},
        "team": [{"person_id": "jane-tan", "role": "CEO", "provenance": "founder_claim", "source": "deck p.2"}],
        "financials": [
            {"name": "mrr", "value": 42000, "unit": "USD", "period": "2026-10",
             "provenance": "founder_claim", "source": "deck p.5"},
        ],
        "unknowns": ["churn"],
    }


def minimal_person() -> dict:
    return {
        "id": "jane-tan",
        "name": "Jane Tan",
        "roles": [{"organisation": "TestCo", "title": "CEO", "current": True,
                   "provenance": "founder_claim", "source": "deck p.2"}],
    }


@pytest.fixture
def data_dir(tmp_path: Path):
    """Build data/ventures/testco + data/people/jane-tan in a temp dir.

    Returns a helper `write(venture=None, person=None)` that (re)writes the
    files and returns the venture folder.
    """

    def write(venture: dict | None = None, person: dict | None = None) -> Path:
        vdir = tmp_path / "ventures" / "testco"
        pdir = tmp_path / "people"
        vdir.mkdir(parents=True, exist_ok=True)
        pdir.mkdir(parents=True, exist_ok=True)
        (vdir / "venture.yaml").write_text(yaml.safe_dump(venture or minimal_venture()))
        (pdir / "jane-tan.yaml").write_text(yaml.safe_dump(person or minimal_person()))
        return vdir

    return write
