"""Load a venture folder and its founders from YAML, and validate them.

Two levels of problem:
- errors:   the data is malformed or inconsistent; nothing downstream can run.
- warnings: the data is valid but weak (missing sources, unidentified
            founders, no unknowns recorded). These are prompts for better
            evidence, and later feed the Due Diligence engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import ValidationError

from ventureos.models import FounderProfile, Provenance, Stage, VentureProfile

VENTURE_FILE = "venture.yaml"


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class LoadedVenture:
    venture: VentureProfile
    founders: dict[str, FounderProfile]
    venture_dir: Path
    venture_file: Path
    person_files: dict[str, Path]


def default_people_dir(venture_dir: Path) -> Path:
    """data/ventures/<id>/ -> data/people/"""
    return venture_dir.resolve().parent.parent / "people"


def _read_yaml(path: Path, report: ValidationReport) -> dict | None:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        report.errors.append(f"{path}: file not found")
        return None
    except yaml.YAMLError as exc:
        report.errors.append(f"{path}: invalid YAML: {exc}")
        return None
    if not isinstance(data, dict):
        report.errors.append(f"{path}: expected a mapping of fields at the top level")
        return None
    return data


def _format_validation_error(path: Path, exc: ValidationError) -> list[str]:
    out = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "(top level)"
        msg = err["msg"].removeprefix("Value error, ")
        out.append(f"{path.name}: {loc}: {msg}")
    return out


def load_venture(venture_dir: Path, people_dir: Path | None = None) -> tuple[LoadedVenture | None, ValidationReport]:
    """Load and validate a venture and every founder it references."""
    report = ValidationReport()
    venture_dir = Path(venture_dir)
    people_dir = Path(people_dir) if people_dir else default_people_dir(venture_dir)
    venture_file = venture_dir / VENTURE_FILE

    raw = _read_yaml(venture_file, report)
    if raw is None:
        return None, report
    try:
        venture = VentureProfile.model_validate(raw)
    except ValidationError as exc:
        report.errors.extend(_format_validation_error(venture_file, exc))
        return None, report

    if venture.id != venture_dir.name:
        report.errors.append(f"{VENTURE_FILE}: id '{venture.id}' must match folder name '{venture_dir.name}'")

    founders: dict[str, FounderProfile] = {}
    person_files: dict[str, Path] = {}
    for member in venture.team:
        if member.person_id is None or member.person_id in founders:
            continue
        pfile = people_dir / f"{member.person_id}.yaml"
        praw = _read_yaml(pfile, report)
        if praw is None:
            continue
        try:
            person = FounderProfile.model_validate(praw)
        except ValidationError as exc:
            report.errors.extend(_format_validation_error(pfile, exc))
            continue
        if person.id != member.person_id:
            report.errors.append(f"{pfile.name}: id '{person.id}' must match file name '{member.person_id}'")
            continue
        founders[person.id] = person
        person_files[person.id] = pfile

    if not report.ok:
        return None, report

    loaded = LoadedVenture(venture, founders, venture_dir, venture_file, person_files)
    report.warnings.extend(quality_warnings(loaded))
    return loaded, report


def quality_warnings(loaded: LoadedVenture) -> list[str]:
    """Valid-but-weak evidence. Each warning is a candidate diligence question."""
    v = loaded.venture
    w: list[str] = []

    for i, m in enumerate(v.team):
        if m.person_id is None:
            w.append(f"team[{i}] ({m.role}) is unidentified: {m.description}")

    unsourced = [c.statement for c in v.founder_claims if c.provenance == Provenance.FOUNDER_CLAIM and not c.source]
    unsourced += [f"{f.name} {f.period}" for f in v.financials if f.provenance == Provenance.FOUNDER_CLAIM and not f.source]
    for s in unsourced:
        w.append(f"founder claim has no source: '{s}'")

    if not v.financials:
        if v.stage == Stage.PRE_SEED:
            w.append("no financial inputs — common at pre-seed, but metrics will be limited")
        else:
            w.append(f"no financial inputs — material gap for a {v.stage.value} company")

    if v.financials and all(f.provenance == Provenance.FOUNDER_CLAIM for f in v.financials):
        w.append("every financial input is a founder claim — none verified or externally corroborated")

    if not v.unknowns:
        w.append("no unknowns recorded — every early-stage venture has some; list them explicitly")

    if v.business_model.value == "unknown":
        w.append("business model is unknown — several metrics cannot be selected")

    for pid, p in loaded.founders.items():
        if not p.roles and not p.education:
            w.append(f"founder '{pid}' has no recorded roles or education — background unknown")

    return w
