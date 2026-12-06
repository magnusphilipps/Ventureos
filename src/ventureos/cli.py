"""Command-line interface. Deliberately thin: parse arguments, call the library.

    ventureos validate data/ventures/akro
    ventureos run data/ventures/akro
"""

from __future__ import annotations

from pathlib import Path

import typer

from ventureos.intake import ValidationReport, load_venture
from ventureos.runs import create_run

app = typer.Typer(add_completion=False, no_args_is_help=True, help="VentureOS — evidence-based venture qualification.")

PeopleDir = typer.Option(None, "--people-dir", help="Folder of founder YAML files (default: data/people)")


def _print_report(report: ValidationReport) -> None:
    for e in report.errors:
        typer.secho(f"  ERROR    {e}", fg=typer.colors.RED)
    for w in report.warnings:
        typer.secho(f"  WARNING  {w}", fg=typer.colors.YELLOW)


@app.command()
def validate(venture_dir: Path, people_dir: Path | None = PeopleDir) -> None:
    """Check a venture folder and its founder files. Exit code 1 on errors."""
    loaded, report = load_venture(venture_dir, people_dir)
    _print_report(report)
    if not report.ok:
        typer.secho(f"✗ {venture_dir}: {len(report.errors)} error(s)", fg=typer.colors.RED, bold=True)
        raise typer.Exit(1)
    v = loaded.venture
    typer.secho(
        f"✓ {v.name} ({v.stage.value}) — {len(v.team)} team member(s), "
        f"{len(v.financials)} financial input(s), {len(v.founder_claims)} claim(s), "
        f"{len(v.unknowns)} unknown(s), {len(report.warnings)} warning(s)",
        fg=typer.colors.GREEN, bold=True,
    )


@app.command()
def run(venture_dir: Path, people_dir: Path | None = PeopleDir) -> None:
    """Validate, then create a new append-only run folder. (Later milestones add analysis stages.)"""
    loaded, report = load_venture(venture_dir, people_dir)
    _print_report(report)
    if not report.ok:
        typer.secho("✗ validation failed — no run created", fg=typer.colors.RED, bold=True)
        raise typer.Exit(1)
    run_dir = create_run(loaded, stages_completed=["intake"])
    typer.secho(f"✓ run created: {run_dir}", fg=typer.colors.GREEN, bold=True)


if __name__ == "__main__":
    app()
