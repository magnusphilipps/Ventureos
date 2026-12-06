# 0002 — Provenance is required from intake onwards

**Date:** 2026-12-06 · **Status:** accepted

**Context.** The brief orders the work as Metrics (M2), then Evidence Framework (M3). If intake values had no provenance, metrics computed in M2 couldn't say how trustworthy they are, and provenance would have to be retrofitted.

**Decision.**
- Every Claim, Fact, Role, team member and funding round has a required `provenance` field.
- `verified` and `external` must name a `source`. This is a validation error, not a warning.
- A Fact can't be `unknown`. Unknowns go in the venture's `unknowns` list.
- **A press release or news article repeating company statements is a `founder_claim`**, not `external`. `external` means an *independent* source.
- Calculated values take the *weakest* provenance of their inputs (`weakest()` in `models/common.py`).

**Consequences.** YAML files are more verbose. Any founder-provided number stays labelled as such all the way into the memo.
