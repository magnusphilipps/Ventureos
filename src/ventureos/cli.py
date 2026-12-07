"""Command-line interface. Deliberately thin: parse arguments, call the library.

    ventureos validate data/ventures/akro
    ventureos metrics  data/ventures/akro [--as-of 2026-09] [--json]
    ventureos run      data/ventures/akro
"""

from __future__ import annotations

from pathlib import Path

import typer

from ventureos.intake import LoadedVenture, ValidationReport, load_venture
from ventureos.metrics import MetricsReport, MetricStatus, Period, compute_all
from ventureos.metrics.result import format_extra
from ventureos.runs import create_run

app = typer.Typer(add_completion=False, no_args_is_help=True, help="VentureOS — evidence-based venture qualification.")

PeopleDir = typer.Option(None, "--people-dir", help="Folder of founder YAML files (default: data/people)")
AsOf = typer.Option(None, "--as-of", help="Ignore data after this period, e.g. 2026-09 (default: latest)")


def _print_report(report: ValidationReport) -> None:
    for e in report.errors:
        typer.secho(f"  ERROR    {e}", fg=typer.colors.RED)
    for w in report.warnings:
        typer.secho(f"  WARNING  {w}", fg=typer.colors.YELLOW)


def _load_or_exit(venture_dir: Path, people_dir: Path | None, failure: str) -> tuple[LoadedVenture, ValidationReport]:
    loaded, report = load_venture(venture_dir, people_dir)
    _print_report(report)
    if not report.ok:
        typer.secho(failure, fg=typer.colors.RED, bold=True)
        raise typer.Exit(1)
    return loaded, report


@app.command()
def validate(venture_dir: Path, people_dir: Path | None = PeopleDir) -> None:
    """Check a venture folder and its founder files. Exit code 1 on errors."""
    loaded, report = _load_or_exit(venture_dir, people_dir, f"✗ {venture_dir}: validation failed")
    v = loaded.venture
    typer.secho(
        f"✓ {v.name} ({v.stage.value}) — {len(v.team)} team member(s), "
        f"{len(v.financials)} financial input(s), {len(v.founder_claims)} claim(s), "
        f"{len(v.unknowns)} unknown(s), {len(report.warnings)} warning(s)",
        fg=typer.colors.GREEN, bold=True,
    )


_STATUS_COLOUR = {
    MetricStatus.OK: typer.colors.GREEN,
    MetricStatus.MISSING_INPUTS: typer.colors.YELLOW,
    MetricStatus.NOT_APPLICABLE: typer.colors.BRIGHT_BLACK,
    MetricStatus.INVALID_INPUTS: typer.colors.RED,
    MetricStatus.NOT_MEANINGFUL: typer.colors.MAGENTA,
}


def _print_metrics(name: str, report: MetricsReport) -> None:
    for r in report.results:
        if r.ok:
            head = f"  {r.name:<20} {r.display_value():<18} {r.period or '':<8} {r.provenance.value:<14} {r.formula}"
        else:
            head = f"  {r.name:<20} {r.status.value:<18} {r.reason}"
        typer.secho(head, fg=_STATUS_COLOUR[r.status])
        for k, v in r.extra_values.items():
            typer.echo(f"  {'':<20} {format_extra(k, v)}")
        for f in r.flags:
            typer.echo(f"  {'':<20} flag: {f}")
        if r.stage_note:
            typer.echo(f"  {'':<20} note: {r.stage_note}")
    counts = ", ".join(f"{report.count(s)} {s.value.replace('_', ' ')}" for s in MetricStatus if report.count(s))
    typer.secho(f"✓ {name}: {counts}", bold=True)


@app.command()
def metrics(venture_dir: Path, people_dir: Path | None = PeopleDir, as_of: str | None = AsOf,
            json: bool = typer.Option(False, "--json", help="Print the full MetricsReport as JSON")) -> None:
    """Calculate every metric for a venture. Doesn't create a run folder."""
    if as_of is not None:
        try:
            Period.parse(as_of)
        except ValueError as exc:
            typer.secho(f"✗ --as-of: {exc}", fg=typer.colors.RED)
            raise typer.Exit(1)
    loaded, _ = _load_or_exit(venture_dir, people_dir, f"✗ {venture_dir}: validation failed — no metrics calculated")
    report = compute_all(loaded.venture, as_of)
    if json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        _print_metrics(loaded.venture.name, report)


@app.command()
def run(venture_dir: Path, people_dir: Path | None = PeopleDir) -> None:
    """Validate, calculate metrics, and save everything in a new append-only run folder."""
    loaded, _ = _load_or_exit(venture_dir, people_dir, "✗ validation failed — no run created")
    report = compute_all(loaded.venture)
    run_dir = create_run(
        loaded,
        stages_completed=["intake", "metrics"],
        outputs={"metrics.json": report.model_dump_json(indent=2) + "\n"},
    )
    typer.secho(f"✓ run created: {run_dir}", fg=typer.colors.GREEN, bold=True)


if __name__ == "__main__":
    app()
