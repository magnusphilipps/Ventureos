"""Append-only run folders.

Every analysis run gets its own folder under data/ventures/<id>/runs/<run_id>/:

    run.json      RunRecord: what produced this run
    inputs/       frozen copy of venture.yaml and every founder file used
    metrics.json  MetricsReport from the metrics stage (M2)
    evidence.json Ledger from the evidence stage (M3)

Each later milestone adds one JSON file per pipeline stage to the same folder.
An existing run folder is never written to again.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from ventureos import __version__
from ventureos.intake import LoadedVenture
from ventureos.models import RunRecord


def input_hash(loaded: LoadedVenture) -> str:
    """sha256 over the exact bytes of every input file, in a stable order."""
    h = hashlib.sha256()
    files = [("venture.yaml", loaded.venture_file)] + sorted(
        (f"people/{pid}.yaml", p) for pid, p in loaded.person_files.items()
    )
    for label, path in files:
        h.update(label.encode())
        h.update(b"\0")
        h.update(path.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def code_version() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).parent, capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def create_run(
    loaded: LoadedVenture,
    stages_completed: list[str],
    now: datetime | None = None,
    outputs: dict[str, str] | None = None,
) -> Path:
    """Create a new run folder with run.json, a frozen copy of the inputs, and stage outputs.

    `outputs` maps a file name to its contents, e.g. {"metrics.json": "..."}.
    Everything is written while the folder is being created; it is never
    written to again afterwards.
    """
    outputs = outputs or {}
    for name in outputs:
        if "/" in name or name in ("run.json", "inputs"):
            raise ValueError(f"invalid stage output name '{name}'")
    now = now or datetime.now(UTC)
    ihash = input_hash(loaded)
    run_id = f"{now:%Y-%m-%dT%H%M%SZ}_{ihash[:6]}"
    run_dir = loaded.venture_dir / "runs" / run_id

    run_dir.mkdir(parents=True, exist_ok=False)  # exist_ok=False: never overwrite a run
    inputs = run_dir / "inputs"
    (inputs / "people").mkdir(parents=True)
    shutil.copy2(loaded.venture_file, inputs / "venture.yaml")
    for pid, path in loaded.person_files.items():
        shutil.copy2(path, inputs / "people" / f"{pid}.yaml")
    for name, content in outputs.items():
        (run_dir / name).write_text(content, encoding="utf-8")

    record = RunRecord(
        run_id=run_id,
        venture_id=loaded.venture.id,
        created_at=now,
        ventureos_version=__version__,
        code_version=code_version(),
        input_hash=ihash,
        stages_completed=stages_completed,
    )
    (run_dir / "run.json").write_text(record.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return run_dir
