# CP48 — bounded primary-source stage and date audit

The CP47 design and fixed target queue were committed at `bf0f1b2bd5338746b958a1250e61bab787ddcb20` before this audit. On **2026-12-08 JST**, all 12 selected candidates were reviewed using only their 18 prelisted URLs: 20 page-view attempts, below the 24-attempt limit. No discovery search, replacement URL, login, inference call or paid service was used. Original CP33/CP39 event records were not overwritten.

## Findings and limits

**8 cases resolve a distinction of reported stage/day, 3 are partially resolved, and 1 remains uncertain.** There are 19 source-reported stage/date assertions. These are manual primary-source interpretations, not 19 independent shocks or verified first universal-access events. No immutable model revision, historical live website vintage, certified tariff-effective day or new causal effect is established.

|Candidate|Source-supported distinction|Decision|
|---|---|---|
|Inkling 2 Small|2026-11-05 hosted Tinker access; 11-12 dated weight-download update|Resolved stage/day distinction|
|Grok Build 0.1|2026-05-19 early access; 05-29 public-beta API|Resolved stage/day distinction|
|GPT-5.1-Codex-Max|2025-11-19 Codex subscription access; 12-04 Responses API|Resolved stage/day distinction|
|Magistral Medium 1.2|Release-note day 2025-09-17, candidate day 09-18; channel not specified|Partial|
|GPT-5-Codex|2025-09-15 subscriber launch; 09-23 API update; snapshots described as periodically updated|Resolved stage/day distinction|
|Seed 1.6|Selected URL returned a current navigation shell without a relevant historical statement|Uncertain|
|Magistral Medium 1.1|2025-06-10 initial Medium preview; 07-24 entry explicitly names 1.1, with channel unspecified|Partial|
|Gemma 3n|2025-05-20 preview; 06-26 full release and weights|Resolved stage/day distinction|
|DeepSeek-V3|Official news-index day 2024-12-26; paper v1 submission 12-27 04:03:16 UTC; candidate 12-24 unsupported by selected views|Resolved stage/day distinction|
|o1|2024-12-05 ChatGPT Pro access; 12-17 API changelog entry|Resolved stage/day distinction|
|Claude 3.5 Haiku|2024-10-22 announcement with future-access language; actual API day not recovered from bounded views|Partial|
|DeepSeek-V2.5|2024-09-05 API-alias upgrade, candidate day 09-06; current model card does not date the original weights|Resolved stage/day distinction|

An announcement label does not automatically date API access, downloadable weights or a price change. A release-note day can remain useful while channel, population, timezone and original publication clock remain unknown. A current model card is not an original download receipt. The Grok early-access population is unspecified; o1 is not equated with o1 pro mode; initial Magistral Medium is not silently relabeled 1.1; Medium is not assigned Small's weight availability.

The Claude release-notes view supplied only recent entries. The candidate had used its two owned page-view attempts, so the old entry was not pursued with a third request. Seed's one selected URL lacks a relevant returned statement; no new source was substituted. These limitations remain explicit rather than being repaired from memory.

## Evidence representation and request accounting

`source_receipts.json` records the 20 page views, their UTC acquisition intervals, requested URLs, automatic redirects, view offsets, returned line coverage and SHA-256 hashes of locally retained **web-tool response JSON**. The original HTTP bodies and HTTP status codes were not provided by that retrieval service. `source_body_sha256` is therefore null with a reason. A tool-response hash is never called an original HTML hash. Some service outputs identify themselves as rewritten; these are an extraction limitation, not a frozen historical original.

Whole web-tool text captures are kept in a local acquisition cache and are not redistributed. Public evidence consists of short original paraphrases, date labels, source URLs, locators and hashes. `evidence_reviews.json` retains all required review fields and specific remaining uncertainties. Its source IDs resolve through `source_receipts.json`.

Identical prelisted URLs are cached and reused. Initial first-use page views are charged to their first owning candidate; two later views of the same OpenAI changelog are charged to candidates 5 and 10, each of which had initiated only one earlier view. Every candidate initiates at most two views. Reusing an already acquired page across eligible cases makes no additional request. Each reviewed case is restricted to its own two-or-fewer prelisted URLs, even when another case acquired potentially useful evidence elsewhere.

## H / T / D / C / U

- **H:** A candidate's single date can refer to different release/access stages; no sign of an AI-price response is assumed.
- **T:** Fixed 12-case queue, at most two owned retrieval attempts per case, at most 24 total; 20 used. The sample was selected before retrieval without price outcomes.
- **D:** Delivery passes when every fixed candidate has a traceable review or explicit insufficiency and request bounds are respected. This does not pass an immutable-identity, effective-price or causal gate.
- **C:** Competing explanations include corrected source dates, documentation updates, timezone ambiguity, changing API aliases and a model family being confused with a particular version.
- **U:** Selection, extraction coverage, source timing, revision identity and access population are separate uncertainties. No invented combined standard uncertainty or causal confidence interval is reported.

## Reproduce and verify

Python 3.11+ standard library; no network, credentials or model execution is needed.

```bash
python data/collection_48/build_stage_audit.py --check
python data/collection_48/verify_stage_audit.py
# Optional checks against the original local tool-capture cache:
python data/collection_48/record_receipts.py --cache /path/to/cache --check
python data/collection_48/verify_stage_audit.py --cache /path/to/cache
```

`build_stage_audit.py` regenerates the candidate CSV, stage-assertion CSV, summary and manifest. The independent verifier imports neither builder nor receipt recorder. It checks locked-target identity, allowed source scope, attempt ownership, timestamp consistency, schema, hashes, all 12 reviews and 19 assertions. With the cache, it also checks 20 exact tool-response hashes and cited line presence. It does not mathematically certify the manual source interpretations or create missing original HTML.

The output is a separate overlay. Existing price reactions, the 292-event legacy registry and the 2026-11-29 price cutoff remain unchanged.
