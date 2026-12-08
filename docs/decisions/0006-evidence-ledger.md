# 0006 — The evidence ledger

**Date:** 2026-12-08 · **Status:** accepted (M3 briefing, decisions 1–12, all accepted by the owner)

**Context.** The architecture's central rule is "the memo can only say what the ledger supports". From M4, an LLM will write judgements, and a deterministic check must be able to reject any statement that doesn't rest on recorded evidence. That needs one list of everything VentureOS knows, where every entry has an ID that can be cited and checked.

**Decision.** (code: `src/ventureos/evidence/`)

| Topic | Decision | Why |
|---|---|---|
| Scope (1) | Built deterministically from intake (M1) and metrics (M2). No LLM, no research | The rules should be solid before anything automated writes to the ledger |
| Lifetime (2) | Rebuilt from scratch for every run; saved as `evidence.json` in the run folder | Inherits append-only runs (ADR 0003); no second record of truth |
| Subjects (3) | `venture`, `person`, `funding_round`. `topic` (product, market, competition, traction, team, financials, other) says which aspect | Only what intake can fill; market and competitor subjects arrive with research (M5/M6) |
| Independence (4) | A source is independent only if **every** item citing it directly is `verified` or `external`. A source cited both ways triggers a warning | Reuses the provenance labels; follows ADR 0002 (a press release is the company speaking) |
| IDs (5) | Content hash with a readable prefix: `ev-claim-`, `ev-fact-`, `ev-metr-`, `ev-prof-`, `ev-unkn-`, `src-`, `dx-`. Hash of kind, subject, statement, value, unit, period and provenance. Identical items merge, keeping every origin and source. Collisions fail the build | Same item, same ID in every run, so citations never move and runs can be compared |
| Checks (6) | Reported vs calculated gross margin (1 point); MRR bridge (1% of expected; needs the new `new_mrr` input); customer roll-forward (more than 1 customer apart). Skipped, not failed, when inputs are missing. A failure becomes a `Discrepancy`, and the items involved point at each other through `contradicts` | Arithmetic contradictions are facts worth citing; small rounding differences are normal |
| Unknowns (7) | The venture's `unknowns` and M2's missing inputs both become `unknown` items. Missing inputs appear once each, listing the metrics they block. The two kinds are not merged | Matching free text to input names needs language understanding, which is for M9 |
| Corroboration (8) | `supports` / `contradicts` fields exist; in M3 only the checks fill `contradicts` | Matching claims by meaning waits for M4+ |
| Confidence (9) | Not on evidence | Confidence belongs to a judgement (a Finding, M4), not to a source |
| Finding / Gap (10) | Not defined yet: Finding in M4, Gap in M9 | Don't guess the shape of schemas nobody fills yet |
| Benchmarks (11) | `stage_profiles.yaml` moves to M7 | Benchmarks are judgement tools, not evidence about the company |
| Quality warnings (12) | M1's `validate` warnings stay out of the ledger | They describe the data file, not the company |

**Also settled during the build:**
- A metric item cites sources only **through its inputs** (`derived_from`). Its `source_ids` stay empty, so a founder-claimed metric can't make a bank statement look non-independent.
- Sources listed in `venture.yaml` but cited by no item are left out of the source list and reported as warnings. A source nobody cites can't be judged independent or not.
- An item's `caveats` carry its metric's flags, e.g. the small-sample warning.

**Consequences.**
- From M4, every judgement can be checked with `Ledger.check_citations()` and `Ledger.validate_integrity()`.
- Editing a claim's wording gives it a new ID. That's intended: it's a different statement.
- Some unknowns appear twice in different words ("Monthly burn and runway" and `monthly_net_burn is unknown`) until M9 consolidates them.
