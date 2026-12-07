# CP36 — Bitcoin hashrate and AI compute price context

User-requested extension after CP35, preserving exploratory v1.0 and all previous numerical inputs/outputs. [Japanese report](../../reports/btc_hashrate_ja.md). This is an observational association module, not a model-release causal effect or mining-to-AI conversion estimate.

## Fixed design and source

The [design](design.json) was written before computing CP36 associations in this session; it is not an externally preregistered confirmatory study. Three primary outcomes: CP29 token scope/fix/timing sensitivity index, CP30 H100 SXM and A100 SXM4 rented-offer price proxies. Primary contemporaneous regression conditions on BTC USD change and own one-week lag, plus GPU source-regime intercept. Exact-calendar lead lags 1/4, raw token, HAC8 and era splits are secondary. No selection of the most significant lag.

[Coin Metrics Community Data](NOTICE.md), `HashRate` (BTC TH/s) and `PriceUSD` (USD/BTC daily close), 952 consecutive daily records from 2024-04-22 through 2026-11-29. Captured 2026-12-07 20:08 JST; current historical vintage, not values known at each historical date. Raw bytes and acquisition receipt are retained. UpperCamelCase daily metrics use beginning-of-day labels; PriceUSD refers to the **end** of the labeled UTC day. Do not trade at the label's midnight using that close.

136 complete Monday–Sunday BTC weeks include lookback; 131 study levels are 2024-06-02 through 2026-11-29. Weekly hashrate is the arithmetic mean of daily estimates; BTC price is the arithmetic mean of the seven daily closes. TH/s divided by one million yields EH/s. No double application of a moving average, extrapolation, forward fill or compressed-row lag.

Official definitions:

- [HashRate](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/mining/hashrate.md): estimated from chain difficulty and block arrivals, not measured at every miner.
- [PriceUSD](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/market/priceusd.md) and [timestamp convention](https://github.com/coinmetrics/docs-website/blob/master/market-data/market-data-faqs.md).
- [API conventions and Community license](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md).
- [Cambridge CBECI methodology](https://ccaf.io/cbnsi/cbeci/methodology): SHA-256 ASICs and electricity estimation inputs.
- [Newey–West, DOI 10.3386/t0055](https://www.nber.org/papers/t0055); published DOI 10.2307/1913610.

## Outputs and interpretation

| Output | Grain / purpose |
|---|---|
| `btc_daily.csv`, `btc_weekly.csv` | Daily source values and 136 complete weekly means, including lookback |
| `aligned_weekly_levels.csv` | 131 study weeks; source-regime labels; blanks remain missing |
| `weekly_changes.csv`, `support_audit.csv` | Exact adjacent-week log changes / share pp, plus explicit exclusions |
| `regression_sample.csv` | Same 121 calendar weeks for primary regressions and lead comparisons |
| `associations.csv` | Levels separated from changes; GPU level correlations by source regime |
| `regressions.csv` | 19 prespecified specifications; 16 estimated, 3 withheld for n < 52 |
| `btc_cp35_windows.csv.gz` | Original 475 CP35 windows with BTC context; old columns unchanged |
| `btc_event_cohorts.csv` | 120 common-support group summaries, including BTC environment |
| `btc_model_event_profiles.csv.gz` | All 292 registry records, supported BTC H1/H4 context or blank |
| `btc_context.png`, `btc_coefficients.png` | Units, source breaks and nominal conditional intervals |

124 common weekly changes; own-lag requirements leave 121 regression weeks (90 backfill, 31 live). GPU intervals never cross a missing week or regime boundary. Pooled regressions combine only valid within-regime changes; levels are never spliced into a new GPU index. The n=52 reporting guard is operational, not a power guarantee.

Primary hash coefficients (nominal HAC4 95% intervals): token sensitivity +0.040604 [-0.045887, +0.127095], H100 -0.209441 [-0.426711, +0.007828], A100 -0.199033 [-0.361850, -0.036215]. Holm-adjusted p-values across these three tests: 0.357505, 0.117690, 0.049737. **A100 is borderline in the pooled specification; its 90-week backfill-only interval includes zero.** Live-only coefficients are withheld. H100's sign reverses for the secondary one-week-leading BTC specification. No stable direction, causal conclusion or forecasting claim follows.

HAC uses actual calendar distances with Bartlett bandwidth four and finite-sample multiplier; HAC8 is sensitivity. Approximate normal intervals do not include catalogue/offer measurement bias or source-selection uncertainty. No estimated energy demand or J/TH conversion is included. All 475 prior common-support windows retain BTC support; event overlap remains unresolved.

## Reproduction

Python 3.12, CPU float64; tested NumPy 2.3.5, Matplotlib 3.10.8 / Agg / DejaVu Sans. `OPENBLAS_NUM_THREADS=1`, `PYTHONHASHSEED=0`. No GPU, quantization, zero-point or model ABI assumption. Version pins are for numerical and image reproducibility, not a speed benchmark.

```sh
OPENBLAS_NUM_THREADS=1 python data/collection_36/build_btc_analysis.py
python data/collection_36/render_btc.py
OPENBLAS_NUM_THREADS=1 python data/collection_36/verify_btc_analysis.py
python -m unittest tests.test_btc_analysis -v
python -m src.research verify --historical
python -m src.research verify --numerical
python -m src.research reproduce
```

The independent verifier reconstructs means, returns, samples, calendar-kernel HAC regressions, multiplicity, event windows/cohorts and model context from frozen inputs without importing the builder. Unit tests specifically distinguish calendar gaps from row-position gaps. The research CI job checks historical hashes, numerical verification and isolated deterministic regeneration in addition to the existing legacy job. Source reacquisition is separate: replaying the URL later may return revised historical values; do not silently replace this snapshot.
