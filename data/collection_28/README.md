# Collection 28 — archival tariff context and record-timing sensitivity

Parent CP27 a23fd69. Extend the exact weekly positive stable-key catalogue ledger, not the underlying market-effective rate history. Keep all 712 CP27 rows and columns unchanged in the extended ledger.

## Acquisition and archival comparison

33 purposively selected upstream commits, 62 distinct raw parent/child files (including cache reuse), all valid JSON. 126 exact commit/weekly key matches, 120 unique changes with commit reachable at the selected current main snapshot and not the prior snapshot. The source class is narrow; batch/refresh/alias labels do not prove an error. DeepInfra 2025-10-05: 25 exact pairs at the merge; OpenRouter 2026-09-06: 38 exact provider-refresh pairs. The 2025-08-24 DeepInfra candidate commits do not establish exact pairs in this pass. No claim of exhaustive commit-level attribution or actual historical push time.

Cross-check all 712 changes against the previously acquired BroadRouter compilation, which records archived provider page prices. 3,337 total observations; 3,315 eligible paid standard USD observations. Input snapshot is pinned (the original data and manifest are already tracked in the repository, copied without change into research/pinned_inputs). Compilation CC BY 4.0; each provider and Internet Archive credited via original observation IDs and URLs. No new raw provider HTML reproduced. Attempted direct opening of four Wayback URLs (see source_attempts.csv); inaccessible in the web retrieval interface. Thus archival evidence here means comparison to the existing normalized compilation, not independently re-extracted primary archived pages. Capture date is not effective date.

Provider mappings deliberately exclude reseller and Vertex/Azure/Bedrock routes when archive evidence is first-party. Exact archive slug, exact name/series, explicitly enumerated Groq and Gemini family context, or unique DeepInfra owner-suffix candidate only; no fuzzy match or automatic version stripping. The same display name is not verified fixed model version, region, endpoint or billing tier. For candidate series, search from 90 days before prior weekly cutoff to 90 days after current cutoff. Compare nearest capture on/before prior cutoff and nearest capture on/after current cutoff; no conflicting same-day capture chosen for convenience. 101 candidate transition rows, 133 distinct referenced archival observations. 42 changes have both nearest captures already at the catalogue current pair, 11 old/new capture brackets, 12 only the preceding capture at current pair, 17 other nearby-price contexts; 2 official-date contexts and 3 explicit version contexts. Other rows: 609 no candidate, 16 no nearby capture. Context is not validation of actual effective rates.

143 newly contextualized rows; 359/712 now have any evidence context; 353 remain without context. Gross absolute weighted key contribution share covered = 93.6604%, not verified market repricing share. The remaining priority queue is based on abs weighted log contributions; source context may still require official source and endpoint verification.

## Concrete timing evidence

- Google official [August 8, 2024 announcement](https://developers.googleblog.com/en/gemini-15-flash-updates-google-ai-studio-gemini-api/) gives effective Aug 12, 2024 and new Gemini 1.5 Flash <=128K input/output USD 0.075/0.30 per million tokens. BroadRouter Aug 3 prior pair 0.35/1.05; Sept 4 already new pair. The two catalogue alias/key changes are observed between Sep 8 and Sep 15 (date-label difference 28–34 days from official effective date), both exact at upstream commit 2d2282101b5f. Two aliases, one official rate event; independent old price page extraction not performed. Date interval is based on weekly snapshots, not exact update timestamp.
- Groq Llama 3 70B new 0.59/0.79 pair appears in the compilation on May 1 and June 2, before the June 23 catalogue change. Llama 3 8B current 0.05/0.08 already observed June 2, before June 30 catalogue change. Family mappings are manual contextual joins, not proof of contract identity. DeepInfra MythoMax current archive price 0.06/0.06 on Aug 11 2025 differs from both old 0.22/0.22 and new 0.072/0.072 on Aug 24. Do not force a price match. Several DeepInfra Oct 5 pairs already appear Sep 26 in archive compilation.
- Mistral Small 3.1 official [release](https://docs.mistral.ai/resources/release-notes/2025-03-17-mistral-small-3-1-release) Mar 17 2025 and [later July 2025 announcement](https://mistral.ai/news/devstral-2507/) names 0.1/0.3 prices. Catalogue Mar 16 unversioned Small alias changes precede that release; no exact dated alias migration established. Mistral Medium 3 [May 7 2025 release](https://mistral.ai/news/mistral-medium-3/) gives 0.4/2; catalogue medium-latest changes June 1. Treat as model-version context, not same-SKU repricing; exclude all three from delayed-listing neutralization.
- OpenRouter [official routing guide](https://openrouter.ai/blog/tutorials/how-to-get-the-lowest-cost-llm-inference-on-openrouter/) distinguishes different serving provider rates for the same model. Exact catalogue refresh evidence on 38 rows is not a fixed-serving-provider tariff history.
- Five new exact maintainer-fix/explicit-unit-error pairs (Gemini preview outputs twice, OCI Grok outputs twice, watsonx JAIS once). These remain sensitivity candidates, not proven incorrect historical tariffs. Groq fix-label rows handled by archive timing context rather than new fix mask. All prior CP27 masks unchanged.

## Analysis

Neutralize the existing 141 CP27 selected weighted within-link relative changes, and five additional source-fix candidates (146). Distinct 42 delay-placement sensitivity transitions: nearest archive captures before/after both show new price or separately documented Gemini date, excluding existing fix masks and known version contexts. Combined mask 188. No inferred price levels or historical backdating. Also a separate relocation diagnostic moves exactly the previously weighted two Gemini key contributions (-0.88018689594 log pp) from Sep 15 link to week ending Aug 18 (official date Aug 12), retaining their recorded weights, not reweighting an effective-date basket. It conserves cumulative log change; not a new market index or independent two-event count.

2024-06-02=100; 2026-11-29 endpoint, 75% input, provider-label balanced matched prices:

| Scenario | End index |
|---|---:|
| Raw first-parent | 59.1606 |
| CP27 fix mask 141 | 82.9373 |
| Expanded fix mask 146 | 82.6977 |
| Delayed listing mask 42 only | 60.3811 |
| Fix + delayed mask 188 | 84.4038 |
| 146 fixes + Gemini relocation | 82.6977 |

Same CP24 10 time-series designs, two samples (92 H100-common weeks, 124 token weeks), six scenarios =120 fits. Baseline open-minus-closed 0–4-week count-associated coefficient sums: raw -0.5336 / +0.2199 (92/124), expanded fixes +0.0984 / +0.7458, combined +0.1061 / +0.7274, Gemini relocation +0.0984 / +0.6891. The Gemini date is outside the H100 common sample, so that sample result is identical to expanded fixes. Conditional HAC4 standard errors for combined are 0.1056 / 0.4643. Not confidence intervals for causal effects. No direction or lag identified. All source series remain separate; CP28 only extends weekly diagnostics, not CP26 monthly/Friday/GPU joins.

## Reproduction and verification

Python 3.12.3 / NumPy 2.2.6 CPU float64, one BLAS thread for regression. Archive reconciliation and source trace use stdlib.

```sh
python3 data/collection_28/trace_additional_commits.py /workspace/ai-compute-collection fetch
python3 data/collection_28/trace_additional_commits.py /workspace/ai-compute-collection build
python3 data/collection_28/reconcile_archived_prices.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_28/analyze_record_timing.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_28/verify_record_timing.py --cache-root /workspace/ai-compute-collection
```

Offline research reproduction uses frozen trace rows and staged archive inputs, rechecks reconciliation and analysis deterministically. Optional cache rechecks 62 source raw files and reachability. Independent verifier checks inherited rows, 126 exact pairs, 120 reachable keys, 133 archive references and nearest-date arithmetic, 146+42 masks, 130 index links, 120 QR/HAC4/8 estimates. It does not independently validate the model identity mapping or source archival extraction; all candidate mapping basis visible in data. Use original raw provider pages and explicit effective tariff dates for stronger claims. No true historical market price or causal effect identified.
