# Collection 29 — adjacent source boundaries, official tariff evidence, scope comparability

Parent CP28 00bdfa4. The 712 weekly positive stable-key tariff-pair changes and all existing evidence columns are retained. No new calendar cutoffs, historical market rates, causal effect or invoice claims.

## 1. First-parent boundary search

Select the 20 residual CP28 key-week changes with greatest absolute weighted contribution, deterministic tie break (date/key). Use the same pinned first-parent graph from CP25 and the two weekly endpoint commits. Bisect the predicate "current observed exact provider/mode/input/output pair present" while retaining a false lower bound and a true upper bound. This algorithm finds ONE adjacent false-to-true boundary even when the predicate is nonmonotonic; it does not find the first, last or only change without examining every intermediate commit. Neither commit clocks nor graph order prove actual historical push/integration or market-effective time. Invalid/unavailable midpoint blocks rather than imputes.

88 distinct pinned raw files (cache reuse included), all valid JSON. All 20 searches reach adjacency, 16 have both original weekly endpoint pairs at that boundary. Reuse these exact adjacent commit pairs across the residual rows in the same week: 31 distinct contexts, 27 exact prior/current matches; four have intermediate prior values. E.g. Vertex Gemini 1.0 Pro aliases (four rows) change from weekly prior 0.25/0.50 to intermediate 0.03125/0.09375 to final 0.50/1.50 USD/Mtok. The last boundary adds character-rate fields 1.25e-7/3.75e-7 USD/character. Official Google Cloud text billing for this family is character-based; last token fields are 4x those character rates. A fixed conversion is not justified for arbitrary workloads. The context is unit comparability, not a market price jump. DeepInfra Aug 24 2025 6 residual key changes can be traced to main merge ancestry; inspect boundary_expanded_matches.csv for actual pair evidence rather than treating merge titles as rates.

## 2. Official-rate comparability

23 fetched page bodies (HTTP 200), 21 selected normalized line span hashes. HTTP 200 is not proof of relevant article content: Cohere launch, Groq model and Gemini pricing captures have incomplete visible content; indexed official web review is distinguished in case notes from archived local span evidence. Current rate cards are not historical effective rates. Source pages and raw source JSON stay in local cache; publish factual metadata, URLs and hashes only.

17 curated cases, 29 key links, with evidence grades:
- A: explicit fixed-revision evidence, official date and standard rate change (one o3-2025-04-16 case; official same-model claim and snapshot ID). This is source-reported identity, not verified immutable implementation or invoicing.
- B: named product, official before/after standard rates and starting date, but fixed snapshot equivalence not independently established (GPT-5.6 Luna, Terra, one provider/day).
- C: weaker prior-price, alias/identity or by-date evidence (Claude 3.5 Haiku and Gemini 1.5 Flash).
- D: incompatible tier/unit/modality, alias revision, source repair, promotional or current-only context; excluded from comparable dated flat-rate sample.

The strict A sample contains one case; A+B contains three product rates, all OpenAI, two provider/days. No defensible open-vs-closed comparison from that sample. C adds two dated contexts, not equally strong. Five A/B/C cases across four provider/reported dates; 16 descriptive windows (reported-date week vs recorded-catalogue week, one/five week links). Duplicate anchors and overlapping windows not independent. GPU H100 only where source has complete support; otherwise blank. Compare raw token, other serving labels (omit that exact label and recompute weights), and scope/fix sensitivity; count other registered model events. Not a counterfactual. Rate change date is not model release date.

Examples:
* Anthropic [Dec 3 2024 dated update](https://www.anthropic.com/news/3-5-models-and-computer-use) reports 0.80/4 for Haiku 3.5. Prior 1/5 supported by contemporary ITmedia and lmprices archival compilation (not independent original HTML extraction). Catalogue change between Feb 23 and Mar 2 2025, calendar day labels 83–89 days AFTER the update. This is by-date evidence, not exact effective time or observed historical market reaction.
* Gemini [June 17 2025](https://developers.googleblog.com/en/gemini-2-5-thinking-model-updates/) unified thinking/nonthinking pricing. Old catalogue pair 0.15/0.60 vs new 0.30/2.50 differs from the official comparison with old thinking output 3.50; do not treat this as one fixed tier's price increase.
* Cohere [Dec 13 release](https://docs.cohere.com/v2/changelog/command-r-7b) and [model card](https://docs.cohere.com/v2/docs/command-r7b) give ID command-r7b-12-2024 and 0.0375/0.15. Indexed launch article also gives that pair; captured launch article lacks the relevant visible body. Prior catalogue has reversed pair 0.15/0.0375; exact adjacent June 21 2026 source boundary. Treat as a source-inconsistency sensitivity, not a verified tariff event.
* MiniMax M3 official current page shows discounted 0.30/1.20 vs list 0.60/2.40 for <=512K. Date and historical tier applicability absent. SambaNova and Vertex GPT-OSS rates match current after pair only; no historical effective date. DeepSeek promotional/tier/alias contexts remain separate.

## 3. Scope and sensitivity

Inspect raw metadata of all 167,717 positive key/date observations across the 131 pinned weekly catalogues. Nonempty explicit output modality list on 13,814; unknown on 153,903 (91.76%). Literal scope flags: 1,337 Vertex Gemini 1.0/1.5 legacy character-family observations (includes four exact 1.0 alias names), 202 explicit nontext-only output list, 533 realtime-only endpoint list; union 2,070. Overlap allowed. Do not treat missing metadata as text-only eligibility. This is a partial, explicit incompatibility screen, not a verified text-market basket; no assumed modality price conversion.

405/712 changes now have evidence context (+46 from CP28), 307 without, covering 97.7385% of gross absolute weighted log contributions. Broad context includes metadata flags, boundary, and official rates; NOT effective tariff verification rate. Three new selected fix-sensitivity rows (Azure JAIS explicit unit error title, Cohere reversed pair, Groq gpt-oss-20b explicit fix title/current card), 149 total. Keep 42 CP28 timing masks separate. Exclusion recomputes matched-provider/key denominator per link; neutralization zeroes selected link changes only. Original series unchanged.

2024-06-02=100; 2026-11-29 end; input75%, provider-label balanced matched catalogue:
| Scenario | Final index | Common 92-week open-minus-closed association |
|---|---:|---:|
| Raw | 59.1606 | -0.5336 |
| CP28 146 fixes | 82.6977 | +0.0984 |
| CP29 149 fixes | 82.9150 | +0.0980 |
| 149 fixes + 42 timing | 84.6256 | +0.1057 |
| Exclude legacy character family | 58.7936 | -0.5319 |
| Exclude explicit nontext/realtime | 59.1675 | -0.5369 |
| Exclude all flags | 58.8088 | -0.5351 |
| 149 fixes + all scope flags excluded | 82.4143 | +0.0963 |
| 149 fixes + 42 timing + scope exclusion | 84.1267 | +0.1040 |

CP24 broad-count fixed design, two samples 92/124 weeks, nine scenarios =18 regressions; sums of lag 0–4 coefficient differences in log points per registered org/day, conditional HAC4/8. For final scenario common-sample HAC4 SE 0.1058. No causal interval or statistical inference claim. Direction remains specification dependent. GPU/other cadence panels unchanged.

## 4. Reproduce and verify

Python 3.12.3, NumPy 2.2.6 CPU float64 one BLAS thread.
```sh
python3 data/collection_29/trace_boundary.py /workspace/ai-compute-collection
python3 data/collection_29/collect_official_receipts.py /workspace/ai-compute-collection
python3 data/collection_29/build_evidence.py /workspace/ai-compute-collection
OPENBLAS_NUM_THREADS=1 python3 data/collection_29/analyze_comparability.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_29/verify_comparability.py --cache-root /workspace/ai-compute-collection
```
Offline isolated reproduction rebuilds analysis from frozen evidence, not network source acquisition. Independent verifier checks all 20 searches, reuse enumeration, 31 contexts, 712 inherited records, 29 official case links, 2,070 scope flags, 130 links, 18 QR/HAC4/8 regressions, five case rows and 16 descriptive windows. Optional cache checks raw 88 boundaries, 23 pages, 21 span hashes and all 131 raw weekly snapshot metadata. The source statements/identity grading are manual research judgments, not formal proof of provider histories. Remaining 307 keys prioritized; actual historic tariff dates, exact fixed revision/region/tier, quantities, GPU invoice rates and causal design remain unresolved.
