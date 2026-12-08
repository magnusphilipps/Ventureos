# M3 — Evidence Framework: Briefing

**Status:** approved · **Date:** 2026-12-08

> **Owner's answers (2026-12-08):** "Accept all". Every recommendation in §6 (decisions 1–12) is accepted as written.

## 1. In one paragraph
M3 builds the **evidence ledger**: one list, per venture and per run, of every piece of information VentureOS holds.

**What goes in.** The ledger includes:
- each founder claim and fact from intake;
- each founder's roles and education;
- each funding round;
- each metric M2 calculated;
- each known unknown, from both the venture's `unknowns` list and the inputs M2 found missing.

**What each item gets:**
- a **stable ID**, like a footnote number, that later stages can cite;
- a **subject**: what it is about, such as Akro, Marcus Quek or the pre-seed round;
- a **provenance**: how far it can be trusted;
- links to the **sources** it came from.

M3 also runs simple **consistency checks**, such as "does the MRR bridge add up?". It records any contradictions it finds as *discrepancies*, not opinions.

It is the third box in the pipeline, after Metrics (M2) and before the Founder Signal Engine (M4), and like M2 it uses no LLM.

## 2. Why it matters
- **The architecture's central rule:** "the memo can only say what the ledger supports" (§1). From M4 onwards:
  - the LLM must cite ledger IDs for every statement it makes;
  - a deterministic post-check rejects any citation that doesn't exist (§5).
  - Without the ledger there's nothing to cite and nothing to check.
- **Brief, principle 1 (evidence before opinion).** The ledger is where "verified fact / founder claim / external evidence / inference / unknown" stops being a label on scattered YAML fields and becomes one list you can query. Example query: "show me everything about Akro's product, and how much of it is independent."
- **Brief, principle 4 (research critically).** Counting *independent sources* makes over-reliance on the founder's own voice visible. Akro's ledger will show **one source in total, and zero independent ones**.
- **Later milestones depend on it:**
  - **M4 (Founder) and M5–M7 (Market, Company, Traction):** they extract new evidence into the ledger and judge only from it.
  - **M9 (Due diligence):** it starts from the ledger's *unknown* items.
  - **M10 (Memo):** it cites ledger IDs.

## 3. Concepts you'll meet

### Venture / VC side

**Evidence vs claim vs finding.** Three words that sound alike but mean different things in VentureOS:

| Term | Meaning | Akro example |
|---|---|---|
| *Claim* | Something someone *says* | "Higher extraction accuracy than frontier AI models" |
| *Evidence item* | A ledger entry *recording* a claim, fact, metric or unknown, with its subject, provenance and source | `ev-…`: the claim above; subject Akro; founder_claim; source TechNode, 2026-06-30 |
| *Finding* | A *judgement* VentureOS makes from evidence (from M4 on) | "The accuracy claim is unsupported: no benchmark, datasets or methodology are disclosed" (citing the claim and the unknown) |

M3 builds only the middle row. Findings come later and must cite evidence.

**Independent vs non-independent sources.**
- A source is *independent* if it isn't the company talking.
- ADR 0002 already says a press release republished by a news site is still the founder speaking.
- Akro example: all eight claims, the round and the CEO's role come from **one** TechNode article, which relays the company's announcement. That's one source and zero independent ones, however many facts it contains. An investor reading "lots of information" would otherwise over-trust it.

**Corroboration and contradiction.**
- *Corroboration:* two independent sources say the same thing.
- *Contradiction:* two pieces of evidence can't both be true.
- Example: a deck says 14 customers, a reference call says 9.
- M3 can't yet *find* these between free-text claims, because matching "same meaning" needs language understanding, which is M4+. But it gives every item `supports` and `contradicts` links, so later stages can fill them in.

**Reconciliation.** Checking that numbers which should add up do add up. Accountants call this "tying out".
- **MRR bridge:** start MRR + new + expansion − contraction − churned should equal end MRR.
  - Demo SaaS: 40,000 + 1,000 + 3,000 − 500 − 1,500 = 42,000 ✓.
- **Customer roll-forward:** customers last month + new − churned should equal customers this month.
  - Demo SaaS: 13 + 2 − 1 = 14 ✓.
- **Reported vs calculated:** Demo SaaS's deck says an 82% gross margin, but its own revenue and COGS give 80%. M2 flags this on the metric. M3 records it as a **discrepancy** between two evidence items, which later stages can cite and ask about.

**Known unknowns as evidence.**
- "We don't know Akro's burn" is information. It's the first thing an investor would ask.
- M3 records each one as an evidence item of kind `unknown`, so M9 can turn it into a diligence question.
- Unknowns come from two places:
  - the venture's own `unknowns` list, e.g. "Accuracy benchmark — datasets, methodology…";
  - M2's missing inputs, e.g. "`cash_balance` is unknown; it blocks Runway".

### Software / AI side

**A ledger.**
- An accounting term: an ordered, append-only record where every entry has an ID and nothing is edited in place.
- Ours is rebuilt fresh for each run from that run's inputs, and saved as `evidence.json` in the run folder, so it inherits the append-only rule from ADR 0003.

**Stable, content-derived IDs.**
- An evidence ID is a short fingerprint (a hash) of *what the item says*: its kind, subject, content and provenance. Example: `ev-claim-3f2a91c0`.
- **Same content, same ID, in every run.** That means the Akro accuracy claim keeps its ID in next year's run, and "what changed since last time" becomes a simple comparison.
- A sequential ID (`ev-017`) would change whenever an item was added above it, silently breaking every old citation.

**Referential integrity.**
- Every reference must point at something that exists:
  - every `source_id` on an item must be in the source list;
  - every `derived_from` link (e.g. LTV → its inputs) must point at an item in the ledger.
- M3 checks this when it builds the ledger.
- The same check, `ledger.check_citations(ids)`, is what M4 will use to reject an LLM answer that cites an ID which doesn't exist.

**Lineage (`derived_from`).**
- A metric's evidence item links to the items it was calculated from. You can then trace any number back to its sources:
  - LTV → logo churn, gross margin, MRR, customers → the founder deck and the accounts.
- This is how "every claim in the memo traces back to evidence" becomes a mechanical check rather than a hope.

## 4. Proposed design

### New files
```
src/ventureos/evidence/
  __init__.py
  models.py    Source, Subject, EvidenceKind, EvidenceItem, Discrepancy, Ledger
  ids.py       evidence_id(...): the stable content hash
  build.py     build_ledger(loaded, metrics) -> Ledger   (the stage function; ADR 0004 shape)
  checks.py    reconciliation checks -> list[Discrepancy]
tests/test_evidence.py
docs/decisions/0006-evidence-ledger.md
```

### Changes to existing files
- **`cli.py`:**
  - new `ventureos evidence <venture_dir>`, with `--subject person:marcus-quek`, `--kind unknown` and `--json`;
  - `run` now writes `evidence.json`; `stages_completed` becomes `["intake", "metrics", "evidence"]`.
- **`models/venture.py`:** add the `new_mrr` input, needed to check the MRR bridge (decision 6).
- **`tests/fixtures/ventures/demo-saas`:**
  - add `new_mrr` 1,000 and customers for 2026-09 (13), so both reconciliations can be tested passing;
  - test cases that break them are built inside the tests.

### Data model
```python
class Source(StrictModel):
    id: str                      # "src-5e1c…", derived from the reference text
    reference: str               # the URL or text exactly as written at intake
    independent: bool            # False if any item cites it as a founder_claim (decision 4)

class Subject(StrictModel):      # what the evidence is about (decision 3)
    kind: Literal["venture", "person", "funding_round"]
    id: str                      # "akro", "marcus-quek", "akro/pre_seed-2026-06-30"

class EvidenceKind(StrEnum):
    CLAIM = "claim"              # text someone said
    FACT = "fact"                # a number with a unit (financial input, round amount, equity…)
    METRIC = "metric"            # an ok MetricResult from M2
    PROFILE = "profile"          # a founder's role, education or team membership
    UNKNOWN = "unknown"          # something we know we don't know

class EvidenceItem(StrictModel):
    id: str                      # "ev-claim-3f2a91c0"
    kind: EvidenceKind
    subject: Subject
    topic: ClaimTopic            # product, market, competition, traction, team, financials, other
    statement: str               # always readable on its own: "MRR was USD 42,000 at end of 2026-10"
    value: Decimal | None = None; unit: str | None = None; period: str | None = None
    provenance: Provenance
    source_ids: list[str] = []
    derived_from: list[str] = []  # evidence IDs this item was calculated from (metrics)
    blocks: list[str] = []        # for unknowns from M2: the metrics they block, e.g. ["runway"]
    supports: list[str] = []      # filled by later stages
    contradicts: list[str] = []   # filled by checks (M3) and later stages
    origin: str                   # where it came from: "venture.yaml: founder_claims[3]", "metrics: ltv"
    as_of: date | None = None

class Discrepancy(StrictModel):
    id: str                      # "dx-…"
    check: str                   # "mrr_bridge", "customer_roll_forward", "reported_vs_calculated"
    evidence_ids: list[str]      # the items that disagree
    expected: Decimal; actual: Decimal; unit: str
    explanation: str             # "reported gross margin 82% vs 80% calculated from revenue and COGS (2026-Q3)"

class Ledger(StrictModel):
    venture_id: str
    items: list[EvidenceItem]; sources: list[Source]; discrepancies: list[Discrepancy]
    # helpers: get(id), by_subject(...), by_kind(...), check_citations(ids) -> list of IDs that don't exist
```

### How data flows
`LoadedVenture` (M1) + `MetricsReport` (M2) → `build_ledger()` → `Ledger`. Then:
- the integrity check runs: every source and `derived_from` reference must exist, or the stage fails loudly;
- the reconciliation checks run and add discrepancies;
- the result is saved as `runs/<id>/evidence.json` and printed by the CLI.

### What goes in (and what doesn't)
| From | Becomes | Akro count |
|---|---|---|
| `description` | 1 claim | 1 |
| `founder_claims` | 1 claim each | 8 |
| `financials` | 1 fact each | 1 (headcount) |
| `team` members | 1 profile each (subject: the person, or the venture if unidentified) | 2 |
| founder roles / education / claimed skills | 1 profile or claim each (subject: the person) | 1 |
| `funding_history` / `current_raise` | 1 fact for the round (subject: the round) | 1 |
| `unknowns` | 1 unknown each | 10 |
| M2 `ok` metrics | 1 metric each, linked to its inputs | 0 |
| M2 missing inputs | 1 unknown per distinct input, listing the metrics it blocks | ~14 |
| **Total** | | **~39 items, 1 source, 0 independent** |

**Not included:** M1's quality *warnings*. They're opinions about data quality, not evidence. They stay in `validate` output, and M9 can read them directly.

### Example output: Akro
```
$ uv run ventureos evidence data/ventures/akro
Akro — 39 evidence items · 1 source (0 independent) · 0 discrepancies

venture:akro
  ev-claim-3f2a91c0  claim    competition  founder_claim  Higher extraction accuracy than frontier AI models and existing tools.   [src-5e1c]
  ev-unkn-90b1d2aa   unknown  financials   unknown        cash_balance — blocks: Runway
  ...
person:marcus-quek
  ev-prof-0c77e412   profile  team         founder_claim  Co-Founder & CEO at Akro (current)                                     [src-5e1c]
funding_round:akro/pre_seed-2026-06-30
  ev-fact-a4d9e301   fact     financials   founder_claim  Pre-seed round of USD 700,000, announced 2026-06-30; led by Amigos VC  [src-5e1c]

Sources
  src-5e1c  not independent  https://technode.global/2026/06/30/singapore-based-ai-startup-akro-raises-…   (cited by 13 items)
```
The headline line is the point: **everything VentureOS knows about Akro rests on a single, non-independent source.**

### Example: Demo SaaS discrepancy
```
Discrepancies
  dx-7a10…  reported_vs_calculated  gross margin: reported 82.0% vs calculated 80.0% (2026-Q3)   [ev-fact-…, ev-metr-…]
```

## 5. Options considered

**A. When to build the ledger**

| Option | Pros | Cons |
|---|---|---|
| **A1. Rebuild it for each run from that run's inputs (recommended)** | Matches append-only runs (ADR 0003); no state to keep in sync; stable IDs still allow comparing runs | Rebuilds about 40 items each time, which takes microseconds |
| A2. One long-lived ledger file per venture, appended to over time | Looks like a "real" ledger | A second record of truth alongside the run folders; edits to `venture.yaml` would need syncing logic |

**B. Evidence IDs**

| Option | Pros | Cons |
|---|---|---|
| **B1. Content hash with a readable prefix, `ev-claim-3f2a91c0` (recommended)** | Same item, same ID across runs; citations never silently move | Editing a claim's wording gives it a new ID (arguably correct: it's a different statement) |
| B2. Sequential, `ev-001` | Short and readable | IDs shift whenever items are added; breaks citations and comparisons between runs |
| B3. Random UUIDs | Never collide | Different in every run; can't compare runs |

**C. How rich subjects are**

| Option | Pros | Cons |
|---|---|---|
| **C1. Three kinds now (venture, person, funding round); add market, competitor and product when research creates them in M5/M6 (recommended)** | Only what intake can actually fill; nothing speculative | The subject list grows later |
| C2. Full list now (adds market, competitor, product, customer) | Final shape from day one | Empty categories; we'd guess their IDs before research exists |

## 6. Decisions for you
Reply with the numbers you disagree with, or **"accept all recommendations"**.

1. **Scope: deterministic only.** M3 builds the ledger from intake and M2 results, with no LLM and no web research. Research and LLM extraction add evidence from M4/M5.
   *Recommendation: yes.* The ledger's rules (IDs, integrity, provenance) should be solid before anything automated writes to it.

2. **Rebuild per run** (option A1), saved as `evidence.json` in the run folder.
   *Recommendation: yes.*

3. **Subjects: venture, person and funding round only** (option C1). `topic` (product, market, competition, traction, team, financials, other) says *which aspect* of the subject an item is about.
   *Recommendation: yes.* Akro's accuracy claim is about *Akro* (subject), concerning *competition* (topic). A separate "competitor" subject waits until research finds real competitors.

4. **How independence is decided.** A source counts as **independent only if every item citing it is `verified` or `external`**. Any `founder_claim` citing it marks it as the company's voice. There is no manual "independent" switch in YAML for now.
   *Recommendation: yes.* It reuses the provenance labels you already assign, and it can't drift out of step with them. It follows ADR 0002's rule that a news article relaying a press release isn't independent. A source that is sometimes cited as external and sometimes as a founder claim is flagged as a warning to look at.

5. **Stable content-hash IDs** (option B1), with readable prefixes: `ev-claim-`, `ev-fact-`, `ev-metr-`, `ev-prof-`, `ev-unkn-`, plus `src-` and `dx-`. Identical items are merged into one, keeping all their origins.
   *Recommendation: yes.*

6. **Consistency checks in M3:**
   - (a) **reported vs calculated** gross margin;
   - (b) **MRR bridge**, which needs one new input, `new_mrr`, and runs only when all of start MRR, end MRR, new, expansion, contraction and churned MRR are present;
   - (c) **customer roll-forward**, which runs when customer counts exist for consecutive periods.
   - **Tolerance:** a gap above 1% of the expected value, or above 1 for customer counts, becomes a discrepancy.
   *Recommendation: yes, with the 1% tolerance.* Rounding in founders' spreadsheets makes small differences normal. Larger ones are exactly what an analyst asks about.

7. **Known unknowns.**
   - Both the venture's `unknowns` and M2's missing inputs become `unknown` items.
   - M2 missing inputs are **deduplicated per input**: `cash_balance` appears once, with `blocks: [runway]`, not once per metric.
   - The two kinds are **not** merged with each other, because "Monthly burn and runway" (free text) and `monthly_net_burn` (an input name) can't be matched reliably without language understanding. That consolidation is for M9.
   *Recommendation: yes.*

8. **Corroboration links.** M3 adds the `supports` / `contradicts` fields, and only the reconciliation checks fill `contradicts` in M3. Matching free-text claims against each other waits for M4+.
   *Recommendation: yes.*

9. **No `confidence` on evidence.** Provenance describes the *source*. Confidence is a property of a *judgement* (a Finding), so it arrives with Findings in M4.
   *Recommendation: yes.* Putting confidence on raw evidence invites the system to make up opinions about facts.

10. **Finding and Gap models wait** until the milestones that first produce them: Finding in M4, Gap in M9.
    *Recommendation: yes.* Defining schemas nobody fills yet risks guessing their shape wrong. The ledger's `check_citations()` is ready for them.

11. **Stage benchmarks** (`config/stage_profiles.yaml`, e.g. "good seed NRR is above X%") **move to M7 (Traction)**, where metrics are first *judged*.
    *Recommendation: yes.* Benchmarks are judgement tools, not evidence about this company. When they arrive, each benchmark will itself carry a source and provenance.

12. **What `validate` warnings become.** M1's quality warnings stay out of the ledger (see §4).
    *Recommendation: yes.* They describe the *data file*, not the company.

## 7. Out of scope
- Any LLM use, web research, fetching or archiving sources.
- Findings, Gaps, confidence levels, scores and judgements.
- Matching or deduplicating free-text claims by meaning; automatic corroboration.
- Market, competitor, product or customer subjects.
- Stage benchmarks (`stage_profiles.yaml`): moved to M7.
- A persistent cross-run ledger or database.
- Reconciling cash (cash at start − burn + funding = cash at end): that needs funding dates matched to months, and is a candidate for M7.
- Changing Akro's data. The only data-file change in M3 is to the synthetic Demo SaaS fixture.

## 8. Definition of done
- [ ] `uv run pytest`: all tests pass, the 174 existing plus the new ones.
- [ ] `uv run ventureos validate data/ventures/akro` still passes, with the same two warnings.
- [ ] `uv run ventureos evidence data/ventures/akro` shows about 39 items grouped by subject, with 1 source and 0 independent.
- [ ] `uv run ventureos evidence tests/fixtures/ventures/demo-saas` shows 20 metric items with lineage, and exactly one discrepancy: the gross margin. The MRR bridge and the customer roll-forward both reconcile.
- [ ] `uv run ventureos evidence <dir> --subject person:marcus-quek` and `--kind unknown` filter correctly.
- [ ] `uv run ventureos run data/ventures/akro` writes `evidence.json`; `stages_completed` is `["intake", "metrics", "evidence"]`.
- [ ] Tests:
  - **normal inputs:** every intake field maps to the right kind, subject and topic; metric lineage; source independence;
  - **ID stability:** the same input gives the same IDs twice; reordering YAML entries doesn't change IDs; changing a claim's text does;
  - **edge cases:** an unidentified founder; a founder with no roles; a venture with no sources; identical claims merged; a source cited both as founder_claim and external;
  - **checks:** the MRR bridge and customer roll-forward each pass, fail beyond tolerance, pass within tolerance, and are skipped (not failed) when inputs are missing;
  - **integrity:** a dangling `derived_from` or `source_id` fails the stage loudly; `check_citations()` returns exactly the IDs that don't exist.
- [ ] Docs:
  - ADR `0006-evidence-ledger.md`;
  - `stack-and-architecture.md` §4 and §8;
  - the README: command, layout and milestone entry;
  - this milestone's `summary.md`.

## 9. Risks / open questions
- **Hash IDs are long and not memorable.** Prefixes and 8 hex characters keep them short. The odds of two items colliding at 8 characters are negligible at our scale (thousands of items). The build checks for collisions and fails loudly if one ever happens.
- **The same source, written two ways** (with and without `https://`, a trailing slash, tracking parameters) would count as two sources. M3 will apply light normalisation: trimming whitespace and a trailing slash, and lowercasing the domain. Anything more waits until research produces URLs in M5.
- **Overlapping unknowns** ("Monthly burn and runway" and `monthly_net_burn`) will appear twice, deliberately (decision 7). The output will look slightly repetitive for Akro until M9 consolidates them.
- **Founder-entered provenance drives independence.** If someone labels a press article `external` by mistake, it counts as independent. The mixed-citation warning (decision 4) catches the most common form of this mistake, but not every one.
- **Ledger size later.** With research from M5, a venture may have hundreds of items. JSON and in-memory lists are fine at that scale. A database stays out of scope until it's genuinely needed.
