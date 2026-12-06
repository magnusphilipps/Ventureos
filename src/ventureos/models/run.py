"""RunRecord — what produced a given analysis run.

Runs are append-only: a re-run creates a new folder, old runs are never
edited. This record makes it possible, years later, to say exactly what
VentureOS concluded about a company and with which code, model and prompts.
See docs/decisions/0003-append-only-runs.md.
"""

from __future__ import annotations

from datetime import datetime

from .common import StrictModel


class RunRecord(StrictModel):
    run_id: str                         # e.g. 2026-12-06T051700Z_a1b2c3
    venture_id: str
    created_at: datetime
    ventureos_version: str
    code_version: str                   # git commit, or "unknown"
    input_hash: str                     # sha256 of the frozen input files
    model: str | None = None            # LLM used (None until M4)
    prompt_hashes: dict[str, str] = {}  # engine -> hash of the prompt file used
    stages_completed: list[str] = []
