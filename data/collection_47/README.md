# CP47 — Event-claim overlay and fixed primary-source audit queue

## Scope and result

This checkpoint completes a **migration and audit-preparation step**. It does not
complete a new primary-source audit. All 292 CP33 event rows, including their 13
original fields and classification notes, survive unchanged. The same IDs and
shared fields are checked against CP39. All 890 original candidate rows survive
in a separate queue; candidates and registered events are different populations.

The 36 inherited stage labels now have an explicit channel, access-stage claim,
timing interpretation and access-population qualifier. The resulting channels are
56 announcements, 148 API claims, 19 hosted-service claims, 50 weight-download
claims, 3 mixed/uncertain and 16 unspecified-channel claims. These counts describe
the existing labels; they are not 292 newly verified releases.

Timing interpretation separates 213 claimed event days, 56 announcement dates
that do not imply an access start, 5 available-by upper bounds, 16 cases without an
established channel, 1 rollout without a certified start and 1 ambiguous
announcement/rollout. The source-date basis also flags 110 publication/page-label
dates and preserves the existing date/metadata conflict. A dated blog or model
card cannot by itself certify when every customer could use a specific revision.

The optional exact-revision and clock fields are intentionally unmapped here.
Blank means **not mapped by this checkpoint**, not that earlier evidence is absent
or false. Existing classification notes and descriptive attribution gates remain
available alongside the normalized fields.

## Files and units

| File or field | Definition | Unit / type | Preconditions and limits |
|---|---|---|---|
| `event_claim_overlay.csv.gz` | All 292 original events plus taxonomy and evidence gates | Event rows; categorical/text scalars | Source claims retained verbatim; no primary-source refresh |
| `candidate_priority.csv.gz` | All 890 candidates, eligibility, rank and selection reason | Candidate rows; integer rank or blank | Ranking applies to 805 unresolved candidates only |
| `priority_sample.csv` | Fixed 12-candidate review set, prior conflicting dates/stages and source context | Candidate rows; text scalars | Purposeful evidence audit, not a random or complete market sample |
| `cp48_targets.json` | Exact prelisted source candidates for CP48 | 21 candidate–URL assignments, 18 distinct URLs | At most 2 URLs per candidate; ownership/content still require review |
| `normalized_channel` | Announcement, API, hosted service, weights, mixed or unspecified | No SI unit; categorical scalar | Derived solely from the explicit inherited stage rule |
| `normalized_access_stage` | Claimed release, preview, limited access, expansion, snapshot or other stage | No SI unit; categorical scalar | A release claim does not imply unrestricted access |
| `timing_semantics` | Claimed event day, upper bound, no access inference or explicit ambiguity | No SI unit; categorical scalar | Date-only legacy values have unmapped time and time zone |
| `access_population_claim` | Preview/restricted/subscriber/rollout qualifier where present in the label | No SI unit; categorical scalar | Actual eligibility is not reverified |
| `exact_revision_id` | Immutable revision/model artifact identity | Identifier string, blank here | Marketing model family and a shared URL do not establish identity |
| `source_actual_capture_utc`, `source_publication_utc` | Actual source acquisition and source publication clocks | UTC ISO timestamp, blank here | These clocks must be recorded separately in later evidence |
| `verified_access_start_utc`, `tariff_effective_utc` | Verified access and tariff-effective timestamps | UTC ISO timestamp, blank here | Neither is inferred from an announcement date |
| `source_raw_body_sha256` | Exact captured original-body digest | Hex string, blank here | A future source hash cannot prove historical availability |
| `service_region`, `service_tier` | Market/service eligibility boundaries | Categorical strings, blank here | An event is not automatically an exposure for every market |
| `exact_revision_gate`, `source_clock_gate`, `price_effective_gate` | Evidence mapped by CP47 | Categorical scalar | All `UNASSESSED_BY_CP47`; no automatic upgrade |
| `causal_readiness_gate` | Whether this overlay supplies a causal design | Categorical scalar | All `NOT_ESTABLISHED`; the overlay adds no counterfactual |

`design.json` and `stage_taxonomy.json` are fixed inputs. `manifest.json` records
the five input hashes and five derived outputs; the enclosing research inventory
also freezes code and documentation. No original provider-page text is newly
redistributed.

## CP48 selection fixed before retrieval

Priority strata are date mismatches, no tracked context, context-only holds and
duplicate-key review, in that order. Within a stratum, sort by candidate date
descending, then original integer source-row ID ascending. The first 12 are
selected. No price reaction, effect size or significance enters this ordering.
The 84 context-linked rows are excluded from this particular audit queue without
being certified as exact-access observations; the one outside-period candidate
is also retained but excluded. A missing original source URL does not lower rank.

| Rank | Candidate source row | Model | Existing discrepancy to investigate |
|---|---:|---|---|
| 1 | 13 | Inkling 2 Small | Candidate 2026-11-05 vs registered weights 2026-11-12 |
| 2 | 125 | Grok Build 0.1 | Candidate 2026-05-29 vs limited API preview 2026-05-19 |
| 3 | 244 | GPT-5.1-Codex-Max | Candidate 2025-11-19 vs API release 2025-12-04 |
| 4 | 301 | Magistral Medium 1.2 | Candidate 2025-09-18 vs developer release 2025-09-17 |
| 5 | 308 | GPT-5-Codex | Candidate 2025-09-15 vs API release 2025-09-23 |
| 6 | 392 | Seed 1.6 | Candidate 2025-06-11 vs API available-by 2025-06-25 |
| 7 | 394 | Magistral Medium 1.1 | Candidate 2025-06-10 vs developer release 2025-07-24 |
| 8 | 423 | Gemma 3n | Candidate 2025-05-20 vs legacy open announcement 2025-06-26 |
| 9 | 626 | DeepSeek-V3 | Candidate 2024-12-24 vs registered announcement/API 2024-12-26 |
| 10 | 662 | o1 | Candidate 2024-12-05 vs API release 2024-12-17 and expansion 2025-01-21 |
| 11 | 721 | Claude 3.5 Haiku | Candidate 2024-10-22 vs API release 2024-11-04 |
| 12 | 778 | DeepSeek-V2.5 | Candidate 2024-09-06 vs API snapshot 2024-09-05 |

Dates in this table are **inherited conflicting claims**, not new resolutions.
The remaining mismatch, source row 801 (Hermes 3 405B), stays at rank 13 because
the fixed budget is 12, not because its evidence is less valid.

Source selection takes eligible original candidate URLs followed by already
recorded CP33 URLs, removes exact duplicates and keeps at most two. The explicit
organization-specific prefix list is in the design. Third-party news is excluded.
The author-paper arXiv page and publisher model-card page remain source candidates
whose authorship/ownership must be checked, not automatic proofs of access.

CP48 must retain this fixed list after the design commit: at most two retrieval
attempts per candidate, 24 total, with identical URLs reused across candidates.
No authentication, paid access, discovery search, replacement sources or repeated
denied access. Record inaccessible or insufficient sources and stop. New source
lists require a separately committed amendment before retrieval. CP47 itself
performs no network retrieval, and its `NOT_STARTED_BY_CP47` statuses are a frozen
historical statement even when a later CP48 subsequently runs.

## Verification and acceptance

```sh
python data/collection_47/build_overlay.py --check
python data/collection_47/verify_overlay.py
```

CPython 3.12.16, standard library, CPU only; no external dependency, GPU, network
or credentials. The deterministic builder preserves the predeclared target file
and refuses a byte mismatch. Gzip headers use an empty filename and fixed mtime.
The independent verifier does not import the builder: it checks all 3,796 original
event fields, the 890 candidate records, 36 stage rules, available-by/announcement
interpretations, unmapped clock/identity fields, conservative gates, queue order,
12 selected IDs and all 18 target URLs. Hash verification establishes exact
record preservation; it does not establish the truth of the original sources.

- **H:** Some candidate/registry date disagreements may represent different
  access stages. This is a hypothesis to examine in CP48, not a resolved finding.
- **T:** Exactly the predeclared 12 candidates and at most 24 source retrieval
  attempts; preserve negative and insufficient evidence without replacement.
- **D:** Migration PASS requires full preservation, explicit taxonomy and exact
  reproducibility. CP48 separately reports confirmed, differently resolved,
  partially resolved or insufficient evidence. CP47 adds zero verified access
  dates, exact revisions or causal-ready events.
- **C:** A disagreement may instead come from an incorrect date, updated page,
  source-table error, different revision, region or private-access population.
- **U:** Inherited measurement, timing, selection and identity uncertainties
  remain separate. No estimated combined numerical uncertainty is claimed.

This design connects **measurement/provenance engineering** (separate clocks and
identities), **econometrics** (treatment timing and exposure) and **software
release engineering** (announcement, preview, API, weights and revision stages).
It prepares defensible later comparisons without converting current context into
a certified historical market event.
