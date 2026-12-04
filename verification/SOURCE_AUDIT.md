# Independent source audit — 2026-12-05 JST

## Sources and rights

Original HTTPS bytes from [GPU Economy](https://gpueconomy.com/data) and [BroadRouter](https://broadrouter.com/data/llm-api-price-history/) are retained with URL, retrieval time, bytes and SHA-256 in `source_manifest.json`. GPU Economy's documentation requests an identifying User-Agent; the collector supplies one. No access restrictions or credentials were bypassed.

GPU Economy data and BroadRouter's compilation use CC BY 4.0. Credit GPU Economy for its normalization and index; credit BroadRouter for its historical compilation, the named providers for their prices, and Internet Archive for captures. The providers' original page text is not relicensed by BroadRouter. Public normalized outputs can retain factual prices and source URLs while omitting the `quote` excerpts. Both sources concern listed prices, not executed transactions, actual bills, capacity availability or quality-adjusted costs.

## Scope obtained

| Dataset | Independent count | Coverage |
|---|---:|---|
| H100 reconstructed index | 99 weeks | 2025-01-06 to 2026-11-23 |
| H100 directly observed index | 13 weeks, 12 final | 2026-09-07 to 2026-11-30 |
| GPU model-week history | 2,336 rows, 62 models | 1,617 reconstructed + 719 direct |
| Current GPU quotes | 1,389 | 122 providers, 82 GPUs |
| Token prices | 3,337 rows | 2023-01-03 to 2026-11-02, 11 providers |
| Token archives | 308 used, 109 skipped | reasons preserved by publisher |

The direct GPU model histories can start at 2026-08-31; the guarded H100 index begins 2026-09-07. Do not confuse the two populations. Reconstructed history and directly observed history remain separate.

## Independent arithmetic checks

`audit_sources.py` runs offline using Python 3.11+ standard library only. It does not execute downloaded code.

```sh
python audit_sources.py --source-dir path/to/originals --pilot-dir path/to/data/pilot
```

Token JSON and CSV agree for all 3,337 rows on identifiers, dates, timestamps, currency, input/output prices, flags and source links. Duplicate row IDs: zero. Of all rows, 3,331 are USD, 6 EUR, 12 promotional and 1 anomalous. The USD/nonanomalous pool contains 3,330 observations and 579 provider/API-name series; the raw pool has 580 because `mistral/mistral-tiny` is EUR-only.

Sort each eligible series on full timestamp and compare adjacent prices. Count downward-only changes as cuts, upward-only as rises and opposing input/output moves as mixed. Transitions involving a promotional observation are separate. This reproduces all 161 published changes, including provider/model, source URLs, both prices and direction: **100 cuts, 52 rises, 9 mixed**, plus **2 promotional transitions**. Of 500 repeatedly observed series, 400 retain identical prices in every observation. That does not prove there were no changes between captures.

| Interval population | Count | Median days | p90 days | Maximum days |
|---|---:|---:|---:|---:|
| Adjacent eligible observations | 2,751 | 30 | 41 | 944 |
| Nonpromotional changes | 161 | 32 | 49 | 944 |

Quantiles use linear interpolation. Fifty adjacent intervals exceed 90 days; two pairs have the same calendar date but different timestamps. Preserve those timestamps. The effective price-change date is not identified by the first changed capture. Day differences have time units; price comparisons use the same USD-per-million-token unit and no currency conversion.

All 13 directly observed H100 weekly receipts were downloaded. Recompute their medians from included quotes using decimal half-up cent rounding, and recompute the index from matched provider/region price ratios. All medians, quote counts and provider counts match. All indices match within their published one-decimal rounding precision. The last final index is 107.370409 before rounding versus 107.4 published. This validates arithmetic from published constituent records, not every underlying provider website. The full SkyPilot history was not reconstructed independently from every original commit.

Twenty-seven model-week minima slightly exceed cent-rounded medians. The largest difference is USD 0.005/GPU-hour, consistent with different retained decimal precision. Allow this explicit half-cent tolerance without changing source values, and fail larger discrepancies.

## Previous pilot reconciliation

All 112 manually transcribed H100 rows match source dates, USD rates, base-100 indices and provider counts. All 16 selected token change examples match provider/model, capture dates and both prices. `pilot_reconciliation.json` retains exact before/after archive URLs for those examples. This removes transcription uncertainty but does not make the 16 examples representative.

## Meaning and remaining uncertainty

BroadRouter's `anthropic-20241102082318-claude-haiku-3.5` records USD 0.25/1.25 on 2024-11-02, before the 2024-11-04 API availability date in Anthropic's [official release notes](https://platform.claude.com/docs/en/release-notes/overview). This may be a prelaunch announced price. Do not silently reinterpret it as an available production API price or label it a proven extraction error. Preserve the original row and consider an exclusion sensitivity. The original Wayback capture returned HTTP 503 on one audit attempt; its embedded contents were not independently verified. Anthropic's [announcement](https://www.anthropic.com/news/3-5-models-and-computer-use) independently dates the USD 0.80/4 price revision to 2024-12-03.

The price archive is suitable for descriptive analysis with stated coverage, availability and alias caveats. A stable API name does not guarantee stable model weights, quality, tiers or service terms. Overlapping releases and irregular sampling prevent causal attribution from these before/after comparisons alone.

## Recovery record

After a temporary-workspace loss, the eight original analysis files and thirteen GPU receipts were re-downloaded from their known public URLs. **All 21 SHA-256 digests match the earlier downloads exactly.** `source_manifest.json` records both previous and recovery hashes and actual UTC retrieval times. No data were reconstructed from memory. This document and the independent audit implementation were regenerated; the raw source bytes were recovered and audited again. Website HTML copies are not required for the numerical analysis and were not duplicated.

## Source URLs

- https://gpueconomy.com/data
- https://gpueconomy.com/methodology
- https://gpueconomy.com/price-index/reproduce
- https://gpueconomy.com/history.json
- https://broadrouter.com/data/llm-api-price-history/
- https://broadrouter.com/data/llm-api-price-history.json
- https://platform.claude.com/docs/en/release-notes/overview
- https://www.anthropic.com/news/3-5-models-and-computer-use
