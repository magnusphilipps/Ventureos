# M3 — Evidence Framework: Summary

**Status:** complete · **Date:** 2026-12-08 · **Commit:** 0cd3e2e (build), bf4d4ff (Akro run), d674fba (CLI fix)
*Briefing: [briefing.md](briefing.md), approved with all 12 recommendations. Design record: [ADR 0006](../../decisions/0006-evidence-ledger.md).*

## 1. What was built
- **An evidence ledger.** One list of everything VentureOS knows about a venture, rebuilt for every run:
  - claims (what the company says);
  - facts (numbers with a unit, such as headcount or a round's size);
  - profiles (a founder's role, education or team membership);
  - metrics (every `ok` result from M2);
  - unknowns (what we know we don't know).
- **Every item can be cited.** Each item has:
  - a stable ID such as `ev-claim-3f2a91c0`;
  - a subject (Akro, Marcus Quek, the pre-seed round);
  - a topic (product, market, traction…);
  - a provenance label;
  - links to its sources.
- **Sources are counted and judged.** The ledger says how many sources there are and how many of them are *independent*, meaning not the company talking.
- **Lineage.** Each metric links to the evidence it was calculated from (`derived_from`). LTV → churn, gross margin, MRR, customers → the deck and the accounts.
- **Three consistency checks** run on the numbers:
  - reported vs calculated gross margin;
  - the MRR bridge;
  - the customer roll-forward.
  
  When one fails, it becomes a recorded **discrepancy** that later stages can cite.
- **Integrity checks.** A reference to a source or item that doesn't exist stops the stage with an error. `check_citations()` is ready for M4, where it will reject LLM answers that cite non-existent IDs.
- **A new command:** `ventureos evidence <dir>`, with these options:
  - `--subject person:marcus-quek`;
  - `--kind unknown`;
  - `--json`.
- **Changes to existing pieces:**
  - `ventureos run` now also saves `evidence.json`;
  - there's one new input, `new_mrr`, needed for the MRR bridge;
  - when output is saved to a file, long text is no longer cut short.

## 2. Try it
```bash
uv run pytest                                              # 222 passed in ~0.7s
uv run ventureos evidence data/ventures/akro
#   Akro — 38 evidence items · 1 source(s) (0 independent) · 0 discrepancies
#   Sources
#     src-bec7f413  not independent  cited by 13  https://technode.global/2026/06/30/…
#     WARNING  listed in sources but not cited by any item: https://akro.ai
uv run ventureos evidence tests/fixtures/ventures/demo-saas
#   Demo SaaS (synthetic) — 47 evidence items · 6 source(s) (2 independent) · 1 discrepancy
#   ✗ reported_vs_calculated  gross margin: reported 82.0% vs 80.0% calculated from revenue and COGS (2026-Q3)
#   ✓ mrr_bridge              40,000 + 1,000 new + 3,000 expansion − 500 contraction − 1,500 churned = 42,000
#   ✓ customer_roll_forward   13 + 2 new − 1 churned = 14; reported 14
uv run ventureos evidence data/ventures/akro --subject person:marcus-quek   # 2 profile items
uv run ventureos evidence data/ventures/akro --kind unknown                 # 24 unknowns
uv run ventureos evidence data/ventures/akro > reports/akro-evidence.txt    # full, uncut text in a file
uv run ventureos run data/ventures/akro                    # new run folder now includes evidence.json
```
**The headline is the point.** Everything VentureOS knows about Akro rests on **one source, and it isn't independent**: a TechNode article relaying the company's own announcement.

**To watch a check fail:** in `tests/fixtures/ventures/demo-saas/venture.yaml`, change the 2026-10 `customers` from `14` to `17` and run `evidence` again. The roll-forward turns ✗ and a second discrepancy appears. Then change it back.

## 3. How it works (read in this order)

**`src/ventureos/evidence/ids.py`: the footnote numbers.**
- An ID is a fingerprint of *what an item says*, not of where it sits in a file:
  ```python
  def evidence_id(kind: str, *content: object) -> str:
      return f"ev-{KIND_PREFIX[kind]}-{short_hash(kind, *content)}"
  ```
- The same claim gets the same ID in every run. Reordering the YAML changes nothing; rewording the claim gives it a new ID.
- Source IDs are hashed after light clean-up (`normalise_reference`), so `https://Technode.global/x/` and `https://technode.global/x` count as one source.

**`src/ventureos/evidence/models.py`: the shapes.**
- These are the models:
  - `Subject`, written as `person:marcus-quek`;
  - `EvidenceKind`;
  - `Source`;
  - `EvidenceItem`;
  - `CheckResult`;
  - `Discrepancy`;
  - `Ledger`.
- `Ledger.check_citations(ids)` returns the IDs that don't exist. This is the gate M4's LLM output must pass.
- `Ledger.validate_integrity()` checks every reference on every item: sources, `derived_from`, `supports`, `contradicts`, and each discrepancy's evidence IDs.

**`src/ventureos/evidence/build.py`: the stage.**
- `build_ledger(loaded, metrics)` walks through intake in a fixed order: description, claims, financials, team, founders, rounds, unknowns, then M2's metrics and missing inputs.
- Everything goes through one door, `_Builder.add()`, which computes the ID and handles duplicates:
  ```python
  # Identical item recorded twice: one item, every origin and source kept (decision 5).
  existing.origins = _merge(existing.origins, [origin])
  ```
  If two *different* items ever produce the same ID, it raises an error rather than silently overwriting.
- `_sources()` decides independence:
  ```python
  strong = [i for i in items if i.provenance in INDEPENDENT_PROVENANCE]   # verified or external
  ... independent=len(strong) == len(items)
  ```
  One founder-claimed item citing a source is enough to mark it as the company's voice.

**`src/ventureos/evidence/checks.py`: tying out the numbers.**
- Each check runs only when all its inputs exist. A check that can't run is *skipped*, not failed.
- The MRR bridge is the clearest example:
  ```python
  expected = start.value + new.value + expansion.value - contraction.value - churned.value
  passed = abs(end.value - expected) <= abs(expected) * REVENUE_TOLERANCE   # 1%
  ```
- A failed check becomes a `Discrepancy`, and the items involved point at each other through `contradicts`.

**`cli.py` and `runs.py`.**
- `evidence` prints the ledger grouped by subject, followed by the checks, discrepancies and sources.
- `run` adds `evidence.json` to the new run folder; `stages_completed` is now `["intake", "metrics", "evidence"]`.
- The CLI still only formats. All the logic lives in the library.

## 4. Design decisions made
All 12 decisions in the briefing were accepted as recommended and are recorded in [ADR 0006](../../decisions/0006-evidence-ledger.md).

**Settled during the build** (not spelled out in the briefing):

| Decision | Why |
|---|---|
| **Metrics cite sources only through `derived_from`**; their own `source_ids` stay empty | Otherwise a founder-claimed metric built partly from bank statements would mark the bank statements "not independent" |
| **Sources listed but never cited are left out** of the source list and reported as warnings (Akro: `akro.ai`) | Independence is decided by who cites a source. A source nobody cites can't be judged either way |
| Added a **`caveats`** field (a metric's flags, e.g. small sample) | The warning should travel with the number into later stages |
| Added a **`CheckResult`** model, so passing checks are recorded too, not only failures | "The MRR bridge ties out" is itself useful evidence; silence would be ambiguous |
| `origin` became **`origins` (a list)** | Merged duplicates keep every place they came from (decision 5) |
| **Full text when output goes to a file** (`d674fba`), and `reports/` is git-ignored | The table cut long statements short, which made saved copies useless |

**Small differences from the briefing:**
- Akro has **38 items, not "about 39"**: claim 9, fact 2, profile 3, unknown 24, metric 0.
- Akro's committed M3 run is `runs/akro/2026-12-08T132848Z_99326f`. Its input hash matches the M1 and M2 runs, because Akro's data wasn't changed.

## 5. Tests
**222 tests in about 0.7 s** (174 before M3):

| File | Tests |
|---|---|
| `test_evidence.py` | 48 (new) |
| `test_metrics.py` | 105 |
| `test_models.py` | 26 |
| `test_periods.py` | 24 |
| `test_intake.py` | 19 |

**Normal inputs:**
- every intake field maps to the right kind, subject and topic;
- metric lineage resolves to the right input items;
- source independence;
- filtering by subject and kind.

**ID stability:**
- the same input gives the same IDs twice;
- reordering YAML entries doesn't change IDs;
- changing a claim's text does;
- URL spelling variants give one source.

**Edge cases:**
- an unidentified founder;
- a founder with no roles;
- a venture with no sources;
- identical claims merged;
- a source cited both as founder_claim and external (warning);
- a listed but uncited source.

**Checks:** the MRR bridge and the customer roll-forward each:
- pass;
- fail beyond tolerance;
- pass within tolerance;
- are skipped (not failed) when inputs are missing.

The gross-margin discrepancy is mutually linked through `contradicts`.

**Integrity:**
- a dangling `derived_from`, `source_id` or discrepancy reference raises `LedgerIntegrityError`;
- duplicate IDs in a ledger raise;
- `check_citations()` returns exactly the unknown IDs.

**Golden cases:**
- Akro: 38 items, 1 source, 0 independent.
- Demo SaaS: 20 metric items with lineage and exactly one discrepancy.

## 6. What you should now understand
1. **Volume isn't corroboration.** Akro has 38 pieces of information, and all of them trace back to one article that relays the company's own announcement. Counting *independent sources*, not facts, is how an analyst avoids being impressed by repetition.
2. **Evidence, claim and finding are different things.**
   - A claim is what someone says.
   - An evidence item is our record of it: who said it, about what, how far to trust it, and where it came from.
   - A finding is a judgement, which arrives in M4.

   Keeping them apart is what lets a judgement be checked against its evidence.
3. **Reconciliation is cheap, powerful due diligence.** "Do the numbers add up?" needs no opinion. A broken MRR bridge or customer roll-forward is a precise question to put to a founder.
4. **Content-hash IDs make citations permanent.** Because an ID is a fingerprint of the content, a citation written today still points at the same thing next year, and two runs can be compared item by item.
5. **Referential integrity turns "trust me" into a check.** From M4, an LLM's answer is only accepted if every ID it cites exists in the ledger. That's how "the memo can only say what the ledger supports" becomes code rather than a hope.

## 7. Known limitations
- **The output is hard to read.**
  - The owner's feedback: the terminal tables, and even the full-text copies in `reports/`, are dense and hard to take in.
  - The CLI is a developer tool. A more readable presentation of the ledger and metrics (grouped, in plain language, without hash IDs up front) is needed before the outputs are useful to a human reader.
  - It's noted for the memo (M10), and for any interface the owner asks for.
- **No matching by meaning.** Claims aren't compared with each other, so corroboration (`supports`) is always empty, and only arithmetic contradictions are found.
- **Duplicate-looking items:**
  - Marcus Quek has two near-identical profile items ("Co-Founder & CEO of Akro" from the team list, and "…at Akro (current)" from his founder file). They're worded differently, so they get different IDs.
  - Venture unknowns and M2's missing inputs overlap ("Monthly burn and runway" vs `monthly_net_burn`). This is deliberate until M9.
- **A pseudo-input in Akro's unknowns:** "mrr or revenue is unknown". It comes from M2's growth metrics accepting either input.
- **No cash reconciliation** (cash at start − burn + funding = cash at end). It needs funding matched to months; it's a candidate for M7.
- **Light URL normalisation only.** Tracking parameters and `www.` variants still count as separate sources.

## 8. What's next
**M4: Founder Signal Engine.** Run `/brief M4`.

What M3 revealed for M4:
- M4 is the **first LLM stage**. It will need:
  - an `llm/` interface;
  - prompts as files;
  - Pydantic output models;
  - the extract-then-judge pattern (CLAUDE.md).
- The **`Finding` model** arrives here. Every finding cites ledger IDs, and `Ledger.check_citations()` rejects any it can't resolve.
- **Akro's founder evidence is thin:**
  - one named co-founder with a single source;
  - an unidentified second co-founder.

  The founder signal for Akro should mostly come out as *unknowns and questions*, not scores. That's a good test that the engine doesn't invent confidence.
- The two near-duplicate Marcus Quek profiles are a natural first case for M4's extraction step to consolidate.
