# Checkpoint 02 — release-ledger expansion and external TPI cross-check

Date: 2026-12-06 JST. Frozen input commit: [85f50c7](https://github.com/Unjuno/ai-compute-economics/commit/85f50c785de8e951d59de0cfc6de4dc36f819be9).

## Executed
- Read and independently recomputed the frozen 23-event checkpoint against 112 H100 and 184 internal monthly-link rows. Reproduced 8 comparable reconstructed months, 13 events, all four direction counts.
- Added 32 source-checked events in a separate ledger with day precision, dates, developer source URLs, date-basis and license flags. Combined 55 events, 9 organizations, 25 distinct months and 49 distinct weeks. This is not exhaustive. The four direct model-release/news sources can disagree with blog dates; explicit exceptions are documented in notes.
- Calculated every internal price-share scenario (0, 0.5, 0.75, 1). Matched endpoints are the prior/next month's last fully contained GPU week, and adjacent eligible token index months within the same chain segment. No missing data imputation, no provisional weeks, no series splicing.
- External Token Price Index (TPI), not the internal index: source [weekly data](https://tokenpriceindex.com/data), [methodology](https://tokenpriceindex.com/methodology), read 30 published Friday values May 15–December 4, 2026. Input/output ratio 70/30; equal model weights; entries and exits can move the index. No raw TPI dataset is republished: upstream license CC BY-NC 4.0, attribution Token Price Index (tokenpriceindex.com). JSON endpoint was not retrievable; results use rounded public table values. Optional local CSV is supported for noncommercial research and according to upstream terms.
- External weekly audit uses ISO Monday labels for GPU and Friday endpoints of corresponding TPI weeks, baseline previous complete week, horizon 0/1/2/4 weeks after the release week; horizon 0 can include pre-release days. Each week is counted once regardless of events. Requires every intervening week in both series.

## Results
| Series | Input share / horizon | Event windows | Paired | Events in paired windows | Both up | Both down | Opposite | Flat |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| reconstructed + internal | 0 | 25 | 17 | 41 | 2 | 7 | 5 | 3 |
| reconstructed + internal | 0.5 | 25 | 17 | 41 | 2 | 7 | 5 | 3 |
| reconstructed + internal | 0.75 | 25 | 17 | 41 | 3 | 7 | 4 | 3 |
| reconstructed + internal | 1 | 25 | 17 | 41 | 3 | 6 | 5 | 3 |
| observed + internal | 0 | 25 | 0 | 0 | 0 | 0 | 0 | 0 |
| observed + internal | 0.5 | 25 | 0 | 0 | 0 | 0 | 0 | 0 |
| observed + internal | 0.75 | 25 | 0 | 0 | 0 | 0 | 0 | 0 |
| observed + internal | 1 | 25 | 0 | 0 | 0 | 0 | 0 | 0 |
| reconstructed + external TPI | 0w | 49 | 4 | 5 | 1 | 0 | 0 | 3 |
| reconstructed + external TPI | 1w | 49 | 4 | 5 | 1 | 0 | 0 | 3 |
| reconstructed + external TPI | 2w | 49 | 4 | 5 | 1 | 0 | 0 | 3 |
| reconstructed + external TPI | 4w | 49 | 4 | 5 | 2 | 0 | 1 | 1 |
| observed + external TPI | 0w | 49 | 1 | 1 | 1 | 0 | 0 | 0 |
| observed + external TPI | 1w | 49 | 1 | 1 | 1 | 0 | 0 | 0 |
| observed + external TPI | 2w | 49 | 1 | 1 | 0 | 0 | 1 | 0 |
| observed + external TPI | 4w | 49 | 1 | 1 | 0 | 0 | 1 | 0 |

For the internal 75% input scenario, 17 reconstructed paired months vs 8 in checkpoint 01. Multiple release events and overlapping observation windows prevent an independent sample interpretation. External TPI changes can reflect basket composition as well as repricing; the internal index follows matched names. Do not compare their levels as if identical. No causal effect, p-value, or proof of cost decline.

## Files and reproduction
- [Expansion ledger](../../data/events/model_releases_expansion_02.csv), [deferred candidates](../../data/events/checkpoint02_deferred.csv), [script](../../analysis/checkpoint02.mjs), [summary](../../analysis/checkpoint02/summary.json), [internal rows](../../analysis/checkpoint02/internal_monthly.json).
- Run from repository root: `node analysis/checkpoint02.mjs`. Optional local TPI CSV requires headers `week_ending,tpi_usd_per_million` and one Friday per week; no forward fill. The new arithmetic was executed on the actual three pinned inputs in a JS runtime; Node CLI, original Python pipeline/CI, and independent TPI raw bytes were not run in this session. The original v0.3 generated outputs and canonical ledger are intentionally unchanged pending review; do not combine their counts with the extension without explicit union.

## Next checkpoint
1. Finish date/weights reconciliation for deferred candidates and systematically scan missing developers, both open and separate API-only releases; formalize family/derivative coverage rules before promoting the extension.
2. Obtain TPI JSON with license-compatible provenance; investigate historical pre-May 2026 reconstruction separately, and test basket-composition sensitivity. No raw external TPI data are committed here.
3. Rebuild original full analysis, tests and figures after canonical ledger promotion; check date shifts (especially Gemma 4 March 31 vs April 2), event overlap, provider cohort membership and source coverage. Recover prior 360-event/24-series version if available; not observed in this main snapshot.
