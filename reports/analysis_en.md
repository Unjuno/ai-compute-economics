# AI Compute Economics — full archive analysis

Version 0.3. Initial verification: December 5, 2026 (Japan time).
See the [complete Japanese report](analysis_ja.md), [methodology](../docs/methodology.md), and [source audit](../verification/SOURCE_AUDIT.md).

## Findings

The retrieved archives do not establish a uniform fall in GPU and API prices following open-weight releases.
These are descriptive comparisons of listed prices, not transaction prices, realized bills, or causal estimates.

- 3,337 token-price observations from 11 providers; 161 non-promotional changes:
  100 cuts, 52 increases, 9 mixed moves.
- 400/500 repeatedly observed provider/API-name series showed identical input/output prices in all archived observations.
- DeepInfra accounts for 121/161 changes (75.2%).
- H100 reconstruction: matched index -17.90% versus panel median -36.60% over 100 final weeks.
- Direct H100 observations: matched index +11.40% versus panel median -10.97% over 14 final weeks.
- Prototype same-API-name provider-balanced index: 2024-03=100 to 2026-10=61.4.
  This does not hold model quality or usage fixed. New names are not linked on entry.

![GPU prices](figures/h100_price_history.png)
![Price changes by provider](figures/token_provider_changes.png)
![Prototype token index](figures/token_monthly_index.png)
![Release comparisons](figures/release_comparison.png)

## Event comparison

| Release | Date | H100 +4 weeks | Other-provider tariffs | Names/providers | Unchanged |
| --- | --- | --- | --- | --- | --- |
| DeepSeek-R1 | 2025-01-20 | -14.10% | +0.51% | 53 / 8 | 52 / 53 |
| Qwen3 | 2025-04-29 | +0.00% | -0.48% | 43 / 8 | 40 / 43 |
| gpt-oss 120b and 20b | 2025-08-05 | -3.72% | +0.43% | 76 / 7 | 74 / 76 |

GPU: previous complete week to the complete week beginning four weeks after the release week.
API: last capture strictly before and last capture strictly after, each within 42 days; releasing provider excluded;
input/output mix 75/25; equal geometric weights across providers.
An endpoint comparison may include a pre-release price change. The interval classification is a separate output.
The full event list has 23 selected releases; windows overlap and the list is not exhaustive.

## Limits that matter

Median adjacent capture gap: 30 days; p90: 41; maximum: 944.
Events without 42 days of source follow-up: DeepSeek-V4.1-Flash-1017 (2026-10-17).
Promotions, EUR observations, flagged anomalies, free/zero quotes, partial weeks, and same-day ordering are handled explicitly.
Identical API names can refer to different model revisions. Provider claims about optimization are context, not identified causes.
No p-values, quality adjustment, marketwide usage weights, or profit estimates are produced.
Source arithmetic for the initial frozen publication snapshot was independently checked; every underlying archived provider page was not independently reread.

## Reproduce

~~~bash
python -m unittest discover -s tests -v
python -m src.pipeline validate
python -m verification.reproduce
python -m analysis.full
python -m analysis.report
python -m pip install -r requirements-analysis.txt
python -m analysis.render
~~~

Python 3.11+; statistics and validation use the standard library. Plotting uses pinned Matplotlib and Agg on CPU.
Raw source bytes, source URLs, hashes, normalized data, all event comparisons, and selected sensitivity specifications are included.
