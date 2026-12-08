"""Command-line interface. Deliberately thin: parse arguments, call the library.

    ventureos validate data/ventures/akro
    ventureos metrics  data/ventures/akro [--as-of 2026-09] [--json]
    ventureos evidence data/ventures/akro [--subject person:marcus-quek] [--kind unknown] [--json]
    ventureos run      data/ventures/akro
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from ventureos.evidence import EvidenceKind, Ledger, build_ledger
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


_PROVENANCE_COLOUR = {
    "verified": typer.colors.GREEN, "external": typer.colors.CYAN, "founder_claim": typer.colors.YELLOW,
    "inference": typer.colors.MAGENTA, "unknown": typer.colors.BRIGHT_BLACK,
}


def _short(text: str, width: int = 100) -> str:
    """Shorten long text on screen; when the output is saved to a file, keep it whole."""
    if not sys.stdout.isatty() or len(text) <= width:
        return text
    return text[: width - 1] + "…"


def _print_ledger(name: str, ledger: Ledger, subject: str | None, kind: str | None) -> None:
    items = [i for i in ledger.items
             if (subject is None or str(i.subject) == subject) and (kind is None or i.kind == kind)]
    independent = sum(s.independent for s in ledger.sources)
    typer.secho(f"{name} — {len(ledger.items)} evidence items · {len(ledger.sources)} source(s) "
                f"({independent} independent) · {len(ledger.discrepancies)} discrepanc"
                f"{'y' if len(ledger.discrepancies) == 1 else 'ies'}", bold=True)
    if subject or kind:
        typer.echo(f"showing {len(items)} matching item(s)")

    for subj in dict.fromkeys(str(i.subject) for i in items):
        typer.secho(f"\n{subj}", bold=True)
        for i in (x for x in items if str(x.subject) == subj):
            line = f"  {i.id:<18} {i.kind.value:<8} {i.topic:<12} {i.provenance.value:<14} {_short(i.statement)}"
            typer.secho(line, fg=_PROVENANCE_COLOUR[i.provenance.value])
            refs = [*i.source_ids, *(f"from {d}" for d in i.derived_from)]
            if i.blocks:
                refs.append("blocks: " + ", ".join(i.blocks))
            if i.contradicts:
                refs.append("contradicts: " + ", ".join(i.contradicts))
            if refs:
                typer.echo(f"  {'':<18} " + " · ".join(refs))
            for c in i.caveats:
                typer.echo(f"  {'':<18} caveat: {c}")

    if subject is None and kind is None:
        typer.secho("\nSources", bold=True)
        for s in ledger.sources:
            label = "independent" if s.independent else "not independent"
            typer.echo(f"  {s.id:<13} {label:<16} cited by {s.cited_by:<3} {_short(s.reference, 80)}")
        if ledger.checks:
            typer.secho("\nConsistency checks", bold=True)
            for c in ledger.checks:
                typer.secho(f"  {'✓' if c.passed else '✗'} {c.check:<23} {c.detail}",
                            fg=typer.colors.GREEN if c.passed else typer.colors.RED)
        if ledger.discrepancies:
            typer.secho("\nDiscrepancies", bold=True)
            for d in ledger.discrepancies:
                typer.secho(f"  {d.id:<12} {d.check:<23} {d.explanation}", fg=typer.colors.RED)
                typer.echo(f"  {'':<12} evidence: {', '.join(d.evidence_ids)}")
        for w in ledger.warnings:
            typer.secho(f"  WARNING  {w}", fg=typer.colors.YELLOW)


@app.command()
def evidence(venture_dir: Path, people_dir: Path | None = PeopleDir,
             subject: str | None = typer.Option(None, "--subject", help="Only this subject, e.g. person:marcus-quek"),
             kind: str | None = typer.Option(None, "--kind", help="Only this kind: claim, fact, metric, profile, unknown"),
             json: bool = typer.Option(False, "--json", help="Print the full ledger as JSON")) -> None:
    """Build and show the evidence ledger for a venture. Doesn't create a run folder."""
    if kind is not None and kind not in {k.value for k in EvidenceKind}:
        typer.secho(f"✗ --kind must be one of: {', '.join(k.value for k in EvidenceKind)}", fg=typer.colors.RED)
        raise typer.Exit(1)
    loaded, _ = _load_or_exit(venture_dir, people_dir, f"✗ {venture_dir}: validation failed — no ledger built")
    ledger = build_ledger(loaded, compute_all(loaded.venture))
    if json:
        typer.echo(ledger.model_dump_json(indent=2))
    else:
        _print_ledger(loaded.venture.name, ledger, subject, kind)


@app.command()
def run(venture_dir: Path, people_dir: Path | None = PeopleDir) -> None:
    """Validate, calculate metrics, build the evidence ledger, and save it all in a new run folder."""
    loaded, _ = _load_or_exit(venture_dir, people_dir, "✗ validation failed — no run created")
    report = compute_all(loaded.venture)
    ledger = build_ledger(loaded, report)
    run_dir = create_run(
        loaded,
        stages_completed=["intake", "metrics", "evidence"],
        outputs={
            "metrics.json": report.model_dump_json(indent=2) + "\n",
            "evidence.json": ledger.model_dump_json(indent=2) + "\n",
        },
    )
    typer.secho(f"✓ run created: {run_dir}", fg=typer.colors.GREEN, bold=True)


if __name__ == "__main__":
    app()
