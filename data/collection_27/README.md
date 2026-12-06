# Collection 27 — repricing provenance, billing-basis and provider influence

Parent CP26 e850175. Full inventory of all 712 first-parent adjacent weekly positive stable-key input/output tariff pair changes. Positive key identity is exact model key, serving-provider label and mode; a stable alias is not a verified fixed model version. 75/25 input/output blend, same weights as CP25. Includes paired changes even if blended change is zero. Neither catalogue occurrence nor commit timestamp establishes a market-effective tariff.

## Evidence and acquisition

36 purposively selected commits covering high absolute-contribution provider/week groups and known relevant source titles. Retrieve 66 distinct parent/child JSON snapshots, reusing cached SHA-identical bytes. Four snapshots are invalid JSON; preserve exact bytes/hash/parse error, skip candidate pairs with invalid JSON, never repair them silently. Commit first parent and timestamps from the pinned Git graph, and verify reachable at the selected current snapshot but not the prior snapshot. This applies to side-branch commits too; their committer dates do not represent integration time. 99 exact commit/key pair matches, 74 unique reachable weekly key transitions; duplicate source references are not extra transitions. CP24/25 inherited exact pair records remain separate.

The evidence states partition the 712 transitions: 141 source-fix sensitivity, 23 ambiguous character-billing basis, 42 other source context, two version-refresh candidates, three official full pairs, one official after-pair only, four tariff-regime context, 496 unreviewed. Thus 216 have some evidence context. Absolute weighted key log contributions of context-labelled rows account for 87.8582% of the sum of absolute contributions of all changed keys (92.5770 log points), not 87.8582% of the actual market repricing, volume or price change. Remaining 496 entries ranked by provider/week gross absolute unreviewed contribution. Source selection is purposive, not a representative sample or full commit attribution.

### Distinct reasons for recorded changes

- [Google Cloud migration documentation](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/migrate) identifies Gemini 1.5 billing by characters. [Google's historical announcement](https://cloud.google.com/blog/products/ai-machine-learning/experimentation-to-production-with-gemini-and-vertex-ai?e=48754805) says Pro price cut 50% effective October 7, 2024, Flash reductions in August. The raw Vertex Gemini 1.5 token-field/character-field ratios change across weeks, e.g. input for Flash 4x at Oct 6 to about 0.25x Oct 13 and 4x Nov 10. [Upstream batch 6005450](https://github.com/BerriAI/litellm/commit/6005450c8fe6f354c6d3dbcdc873ddc5c4025c70) includes conversion fixes and pricing updates; all 11 scoped weekly pairs match. Genuine provider cuts may coexist with conversion errors. No pure-correction mask applied to this mixed evidence. 950 positive key/date rows with both character fields documented; family-specific exclusion avoids asserting a constant conversion.
- [Cohere's August 30 2024 release notes](https://docs.cohere.com/changelog/command-gets-refreshed) identify separate dated Command R and R+ models and new-version rates (0.15/0.60 and 2.50/10.00 USD per million tokens). Two unversioned key changes in September match these new rates; keep as version-refresh context, not same-fixed-revision market repricing. Do not neutralize.
- [DeepSeek V3 official announcement](https://api-docs.deepseek.com/news/news1226/) gives February 8 2025 cache-miss input 0.27, output 1.10 after the promotion. One exact key's after-pair in February 9 weekly snapshot matches. The prior pair has not been independently reverified by this source. Separate from the three CP23/26 full verified pairs. Four DeepSeek V4 August 23 2026 records with correction-labelled upstream evidence are also contextually associated with the previously documented time-of-day regime change; excluded from the added correction mask. [Official updates](https://api-docs.deepseek.com/updates/).
- New exact maintainer pricing-fix examples include the Azure Phi-4 multimodal output 320 -> 0.32 and Databricks Claude 3.7 Sonnet output 178.57 -> 17.857 (USD/M tokens). Source commit references in ledger and receipts. Upstream fixes can still reflect stale prices or revised billing, so never equate the mask to proven historic market error.

Official web evidence reviewed online; new official page bodies not archived. Raw upstream files remain in local cache. All relevant licence notices preserved in CP05. No third-party raw TPI values or benchmark data copied.

## Sensitivity calculation

Keep CP25's 120 fix transitions. 21 additional exact reachable maintainer fix transitions after excluding official-pair, revision-refresh and time-tier contexts (four DeepSeek changes). 141 total. Neutralization sets selected within-link log price change to zero while retaining original eligible matched weights; no backdating. Separately exclude Vertex Gemini 1.5 rows from both adjacent baskets based on literal model family/provider identity; recompute provider/key denominators. Field-based exclusion (positive input/output per-character fields at either endpoint) and family-label exclusion produce the same links here. Neither exclusion nor neutralization reconstructs actual prices. 130 adjacent weeks, 2024-06-02 base 100.

| Scenario | End index 2026-11-29 |
|---|---:|
| First-parent raw | 59.1606 |
| CP25 120-fix neutralization | 84.1697 |
| Expanded 141-fix neutralization | 82.9373 |
| Exclude Vertex Gemini 1.5 character-billing family | 60.6400 |
| Exclude family and neutralize 141 fixes | 85.0113 |

The extended neutralization index is lower than CP25 because selected changes include upward as well as downward source fixes. No assumed price-decrease direction.

All 110 provider labels ever matched are removed one at a time; recompute weights each week. Also four pre-specified literal-label-group examples (Vertex/Gemini labels, Azure labels, OpenRouter, illustrative aggregator labels), not verified corporate ownership or independent providers. 115 exclusions including none × raw/expanded fix × two samples = 460 regressions/results. Baseline common 92 and all-token 124 continuous weeks and same design matrix as CP24 broad_count, no outcome-selected specification. 12 additional billing/fix regressions. Raw leave-one-label-out endpoints range 57.3594 (exclude Vertex vision label) to 67.7554 (exclude Novita); expanded-fix 81.7149 (exclude Vertex language label) to 88.8228 (exclude Cohere). These are sensitivity ranges, not confidence intervals.

Common 92 weeks, open-minus-closed cumulative 0–4 week association per additional registered org-day: raw -0.5336 log pp, CP25 +0.1499, expanded +0.0966, expanded plus billing-family exclusion +0.0977. Conditional HAC4 SE for the last two 0.1098 and 0.1100. Expanded-fix leave-one-label-out contrast range -0.0020 (SambaNova) to +0.1145 (Mistral). Result remains sensitive; causal effect and precise response lag unidentified. GPU prices, event inventory and CP26 historical/monthly/Friday joins unchanged; CP27 is an additional weekly diagnostic, not a replacement of all cadence panels. No causal confidence interval or provider market-share estimate.

## Reproduce and verify

```sh
# Original captured cache required for source-audit regeneration:
python3 data/collection_27/audit_repricing.py /workspace/ai-compute-collection fetch
python3 data/collection_27/audit_repricing.py /workspace/ai-compute-collection build
# Offline analytical rebuild from frozen source evidence:
OPENBLAS_NUM_THREADS=1 python3 data/collection_27/analyze_provider_sensitivity.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_27/verify_repricing.py
# Optional original raw source/graph checks:
OPENBLAS_NUM_THREADS=1 python3 data/collection_27/verify_repricing.py --cache-root /workspace/ai-compute-collection
```

Python 3.12.3, NumPy 2.2.6 CPU float64 one BLAS thread; acquisition/ledger uses stdlib. Independent verification reconstructs all 712 transitions and contribution weights, masks, all 130 links, all 460 label-exclusion and 12 billing fits via QR and actual calendar-distance Bartlett HAC4, and optionally exact 66 raw receipts/99 commit pairs and reachability. Raw source audit remains fixed evidence in offline reproduction, not downloaded anew. Unresolved: all remaining price-effective dates and market identity, 496 unreviewed catalogue changes, all-market supply/quantity/contract data, causality.
