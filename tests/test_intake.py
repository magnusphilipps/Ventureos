"""Tests for loading and validating venture folders."""

import json

from typer.testing import CliRunner

from conftest import REPO, minimal_person, minimal_venture
from ventureos.cli import app
from ventureos.intake import load_venture
from ventureos.runs import create_run


def test_valid_venture_loads(data_dir):
    loaded, report = load_venture(data_dir())
    assert report.ok, report.errors
    assert loaded.venture.name == "TestCo"
    assert set(loaded.founders) == {"jane-tan"}


def test_missing_person_file_is_an_error(data_dir):
    v = minimal_venture()
    v["team"][0]["person_id"] = "nobody"
    loaded, report = load_venture(data_dir(venture=v))
    assert loaded is None
    assert any("nobody.yaml" in e and "not found" in e for e in report.errors)


def test_person_id_must_match_file_name(data_dir):
    p = minimal_person()
    p["id"] = "someone-else"
    _, report = load_venture(data_dir(person=p))
    assert any("must match file name" in e for e in report.errors)


def test_venture_id_must_match_folder(data_dir):
    v = minimal_venture()
    v["id"] = "other"
    _, report = load_venture(data_dir(venture=v))
    assert any("must match folder name" in e for e in report.errors)


def test_invalid_yaml_reported_not_crashing(data_dir):
    vdir = data_dir()
    (vdir / "venture.yaml").write_text("name: [unclosed")
    loaded, report = load_venture(vdir)
    assert loaded is None and "invalid YAML" in report.errors[0]


def test_empty_file_reported(data_dir):
    vdir = data_dir()
    (vdir / "venture.yaml").write_text("")
    _, report = load_venture(vdir)
    assert "mapping" in report.errors[0]


def test_errors_name_the_field(data_dir):
    v = minimal_venture()
    v["financials"][0]["name"] = "mmr"
    _, report = load_venture(data_dir(venture=v))
    assert any("financials.0" in e and "mmr" in e for e in report.errors)


def test_duplicate_financial_period_rejected(data_dir):
    v = minimal_venture()
    v["financials"].append(dict(v["financials"][0]))
    _, report = load_venture(data_dir(venture=v))
    assert any("appears twice" in e for e in report.errors)


def test_empty_team_rejected(data_dir):
    v = minimal_venture()
    v["team"] = []
    _, report = load_venture(data_dir(venture=v))
    assert any("at least one team member" in e for e in report.errors)


# --- Quality warnings (stage-aware) --------------------------------------------

def test_missing_financials_warning_is_stage_aware(data_dir):
    v = minimal_venture()
    v["financials"] = []
    _, report = load_venture(data_dir(venture=v))
    assert any("material gap for a seed company" in w for w in report.warnings)

    v["stage"] = "pre_seed"
    _, report = load_venture(data_dir(venture=v))
    assert any("common at pre-seed" in w for w in report.warnings)


def test_unsourced_claim_warns(data_dir):
    v = minimal_venture()
    v["founder_claims"] = [{"statement": "We have no competitors", "provenance": "founder_claim"}]
    _, report = load_venture(data_dir(venture=v))
    assert any("no source" in w and "no competitors" in w for w in report.warnings)


def test_no_unknowns_warns(data_dir):
    v = minimal_venture()
    v["unknowns"] = []
    _, report = load_venture(data_dir(venture=v))
    assert any("no unknowns recorded" in w for w in report.warnings)


# --- Golden case ---------------------------------------------------------------

def test_akro_case_is_valid():
    loaded, report = load_venture(REPO / "data" / "ventures" / "akro")
    assert report.ok, report.errors
    assert loaded.venture.stage.value == "pre_seed"
    assert any(m.person_id is None for m in loaded.venture.team)  # unnamed co-founder recorded
    assert len(loaded.venture.unknowns) >= 5


# --- Runs ------------------------------------------------------------------------

def test_run_folder_is_created_with_frozen_inputs(data_dir):
    loaded, _ = load_venture(data_dir())
    run_dir = create_run(loaded, stages_completed=["intake"])
    record = json.loads((run_dir / "run.json").read_text())
    assert record["venture_id"] == "testco"
    assert record["stages_completed"] == ["intake"]
    assert (run_dir / "inputs" / "venture.yaml").read_text() == (loaded.venture_file).read_text()
    assert (run_dir / "inputs" / "people" / "jane-tan.yaml").exists()


def test_runs_never_overwrite(data_dir):
    from datetime import UTC, datetime
    import pytest

    loaded, _ = load_venture(data_dir())
    t = datetime(2026, 12, 6, 5, 0, tzinfo=UTC)
    create_run(loaded, ["intake"], now=t)
    with pytest.raises(FileExistsError):
        create_run(loaded, ["intake"], now=t)


def test_input_hash_changes_when_inputs_change(data_dir):
    from ventureos.runs import input_hash

    loaded, _ = load_venture(data_dir())
    h1 = input_hash(loaded)
    v = minimal_venture()
    v["name"] = "TestCo Renamed"
    loaded2, _ = load_venture(data_dir(venture=v))
    assert input_hash(loaded2) != h1


# --- CLI -------------------------------------------------------------------------

runner = CliRunner()


def test_cli_validate_ok(data_dir):
    result = runner.invoke(app, ["validate", str(data_dir())])
    assert result.exit_code == 0 and "✓ TestCo" in result.output


def test_cli_validate_fails_with_exit_1(data_dir):
    v = minimal_venture()
    v["stage"] = "series_z"
    result = runner.invoke(app, ["validate", str(data_dir(venture=v))])
    assert result.exit_code == 1 and "stage" in result.output


def test_cli_run_creates_folder(data_dir):
    vdir = data_dir()
    result = runner.invoke(app, ["run", str(vdir)])
    assert result.exit_code == 0
    assert len(list((vdir / "runs").iterdir())) == 1
