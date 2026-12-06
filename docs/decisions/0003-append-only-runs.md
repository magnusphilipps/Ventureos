# 0003 — Analysis runs are append-only

**Date:** 2026-12-06 · **Status:** accepted

**Context.** The vision (Stage 11: outcome intelligence) depends on comparing past assessments with what actually happened. That only works if past assessments are never overwritten and we know exactly what produced each one.

**Decision.**
- Each run creates `data/ventures/<id>/runs/<UTC timestamp>_<input hash>/` containing:
  - `inputs/`: a byte-for-byte copy of every input file;
  - `run.json`: the `RunRecord` with code version, input hash, and later the model and prompt hashes.
- The folder is created with `exist_ok=False`, so overwriting an existing run raises an error.

**Consequences.** Disk usage grows with each run, which is negligible for YAML and JSON. Git history plus run folders gives a complete audit trail without a database.
