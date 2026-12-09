# Collection 30 — GPU marketplace quantity, rental state and offer prices

Parent CP29 f00173f. This checkpoint extends GPU-side measurement and analyzes the new source separately. No causal estimates, global capacity, contracted demand, invoice rates, physical compute utilization or true market-equilibrium elasticities claimed. All CP01–29 files and the 289-event register remain unchanged.

## Acquisition and measurement

Source: [500.farm public Vast.ai dashboard](https://500.farm/vastai/charts.v2/), V2 exporter metrics; underlying marketplace Vast.ai. The dashboard describes public market aggregates and fair-use limits; no explicit raw-data redistribution license established. Do not embed the dashboard or redistribute raw responses. Use original derived weekly/monthly aggregates, source URLs and retrieval/hash receipts with attribution. The original public code methodology was documented by Huang v1.6.1, DOI 10.5281/zenodo.22053861 (CC BY 4.0 replication package; CP19/22 source-code audit). Access only anonymous public aggregate series, no host/account data. [Vast official market-metrics documentation](https://github.com/vast-ai/docs/blob/main/host/market-metrics.mdx) requires a host key for its own richer historical API, so not used. GetDeploying public aggregate quotes retained separately (CC BY 4.0, [methodology](https://getdeploying.com/dataset/gpu-prices)); its provider API requires authentication and is not used.

Fixed 2024-06-01 to 2026-11-29 inclusive UTC day labels, 912 days. Query 33 bounded count requests for H100 SXM, A100 SXM4, RTX 3090/4090/5090, and 36 count/price-stratum requests only for H100/A100. All HTTP 200 success. Sequential 1.4/1.5 s request spacing, 30/60-day chunks; no raw host identifiers, no credential or bypass. Total 8,524 aggregate count points (4,262 model/day paired rental-state observations), 16,896 stratum count and 16,635 stratum p50 points; overlapping data, not independent observations. Query average over previous day at UTC midnight, label date minus one day. Explicit verified=yes, rented=yes/no, datacenter=yes/no, gpu_count_range=1–3/4–7/8+, not 'any' (avoid double count). Daily count is time average of a count gauge, not unique GPU-days or quantity traded. Source labels count verified marketplace-reported GPUs, not world installed capacity.

Price: count-weighted arithmetic mean of daily stratum p50 offer rates across datacenter/bundle strata, then arithmetic time average over the period. Both rented and available states use the source's current machine offer price field; CP22 established it is NOT contract payment. Do not mistake for pooled individual transaction median. Weight by the same-day mean state count, not an observed transaction volume. All 3,596 GPU/day/state price averages have full positive-count stratum price coverage (no missing-positive-price or orphan-price rows); 261 zero-count strata have zero contribution, not imputed positive weight. Independent aggregated-count and stratum-query totals reconcile max abs difference 5.6844e-14 GPUs.

H100/A100 899 paired days each; RTX 3090/4090 905 each; 5090 654 from Feb 7 2025. The absence of 5090 before first record is not proof of zero supply or actual first market availability. Missing March 10–15 2026 H100/A100; Sept 1–7 2026 all five GPUs. No imputation. Backfill vs live source instance labels for H100/A100: 647 days June 1 2024–Mar 9 2026, 252 days Mar 16–Nov 29 2026; no same-day overlap. Source internal measurement equivalence not independently established. The missing interval prevents adjacent return across this boundary; separate-era results and source support reported. Consumer count query aggregates source instances, so do not infer their regime changes.

800 period rows (5 x 130 weekly/30 monthly). Each period records observation count, missing dates, arithmetic mean total/rented/available count, mean daily rental-state share, ratio of mean rented/total count, min daily total, price-support counts, and source instance labels where observed. First partial week excluded (June 1–2); November 2026 month incomplete by frozen cutoff. Main analysis uses complete 7-day weeks and full calendar months only. No bridge across missing week/month. Reacquired 50 H100/A100 monthly offer and share pairs through June 2026 match original Huang aggregates within rounding. Across all 117 Huang share comparisons, three March 2026 consumer-model differences up to 0.0291 percentage points; exact reason unresolved, retain both. Same upstream reproduction, not independent confirmation of actual rates.

## Analysis

590 complete adjacent model/week changes (124 each H100/A100, 126 each RTX3090/4090, 90 RTX5090). Weekly first/last complete levels, June 3–9 2024 to Nov 23–29 2026, except 5090 first Feb 10–16 2025:

| GPU | mean observed total count | mean daily rented share | rented offer proxy USD/GPU-hour |
|---|---|---|---|
| H100 SXM | 22.92 to 117.18 | 61.95% to 89.78% | 3.1617 to 2.9311 (-7.29%) |
| A100 SXM4 | 62.75 to 432.46 | 53.94% to 85.17% | 1.5341 to 1.0677 (-30.40%) |
| RTX3090 | 1268.50 to 2250.83 | 65.75% to 78.90% | not acquired |
| RTX4090 | 4090.36 to 3868.38 | 76.39% to 81.55% | not acquired |
| RTX5090 | 4.18 to 7659.01 | 36.70% to 86.45% | not acquired |

These are endpoint observations, not market growth rates; very thin early H100/5090 and source-regime differences especially matter. Observed-stock and rental-state growth can coexist; that does not distinguish demand/supply shifts.

For period mean counted rented R, total S and ratio u=R/S, R=S*u. Positive R,S,u. The exact within-series log-change identity is r_R=r_S+r_u, where r_X=100 ln(X_t/X_(t-1)). Counts are GPUs (mean count gauge), u dimensionless, log changes log points. Do NOT substitute arithmetic mean of daily shares for ratio of period mean counts. Identity and same-X OLS coefficient additivity verified. No interpretation as causal demand elasticity.

56 descriptive correlation comparisons. H100 rented offer vs total count log-change r=-0.4091 (124 complete adjacent weeks); vs mean daily rental-state share pp change r=+0.0750. A100 total count r=-0.4399. Within H100 backfill vs live, price/total count correlation -0.2730 (91 intervals) vs -0.6483 (33); price/share -0.0268 vs +0.4695. Same calendar labels but not synchronized, H100 500.farm vs GPU Economy reconstructed r=+0.0783 (93 intervals, 80 with at least one zero return), versus GetDeploying H100 Monday-only r=-0.0879 (31), later weekly aggregate +0.2934 (13). Source coverage, form factor, market, capture timing differ. No pooling; GetDeploying offerings/provider counts not supply counts. Token raw and CP29 combined sensitivity weekly correlations with H100 rented offer -0.0313 and -0.0705 (124). Correlations neither causal nor proof of no connection.

### Registered-event associations

Reuse CP24 broad/core definitions, counts at unique developer/day, lags 0–4, auxiliary counts, linear time trend. New broad-presence diagnostic; broad lagged-market adds four t-1 log changes in H100/A100 observed total count and ratio-of-means share. Same row support across outcomes and specifications. Include t-2,t-1,t full observed weeks for both H100/A100 (allows lagged state changes) and original CP24 sample boundaries. 117 of 124 long weeks; 85 of 92 original H100-common weeks. Partial>=5-day sensitivity 86; minimum daily observed total count>=50 yields the same 85, not an independent robustness test. Backfill-only 88; live-only 29. Reporting guard n>=max(60,4*k), full rank, condition number<=1e8 (not formal power). 200 attempted fits, 182 computed, 18 withheld for live-only support. 461 unique baseline design rows rather than duplicating regressors for each outcome. All estimated results reported, including signs. HAC Bartlett 4/8 actual calendar distances (gaps not adjacency), conditional SE not causal CI. Same-X decomposition of rented-count coefficient sum into observed stock and ratio-share coefficients checks out. H100-A100 price difference is a relative outcome, NOT a validated untreated comparison.

Common 85-week 0–4 coefficient sums, open−closed candidate difference in log points per additional registered org/day (broad/core/lagged controls):

| Outcome | broad | core | broad + lagged market states |
|---|---:|---:|---:|
| H100 500.farm rented offer | +1.3416 | -1.0881 | +2.2524 |
| A100 500.farm rented offer | +2.6237 | -1.2730 | +1.7975 |
| H100 minus A100 rented offer | -1.2821 | +0.1848 | +0.4549 |
| H100 GPU Economy reconstructed | +1.5827 | +1.5162 | +1.7628 |
| Token raw first-parent | -0.4724 | -0.3883 | -0.6829 |
| Token CP29 scope/fix/timing sensitivity | +0.1169 | +0.1699 | +0.1515 |

H100 same-source rented offer broad difference HAC4 SE 2.1556 (core 2.3527). Baseline H100 stock contrast +1.8671; ratio share contrast -4.1150; rented count -2.2479, arithmetic identity. Broad H100 contrast on long 117 weeks +0.4518 vs backfill-only 88 weeks -1.8499. Cannot attribute difference to measurement regime versus calendar period or other events. Event definition/source/coverage/control sensitivity changes signs. Lagged states may themselves respond to earlier events; not exogenous controls. No causal effect, exact response lag, comparative advantage or mechanism identified.

## Reproduction

Tested CPython 3.12.3, NumPy 2.2.6, CPU float64, single BLAS thread. Raw caches preserved on collection machine. Offline analysis and independent verification:
```sh
OPENBLAS_NUM_THREADS=1 python3 data/collection_30/analyze_market.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_30/verify_market.py
# Optional original-data rebuild and raw receipt verification:
python3 data/collection_30/build_market_periods.py /workspace/ai-compute-collection
OPENBLAS_NUM_THREADS=1 python3 data/collection_30/verify_market.py --cache-root /workspace/ai-compute-collection
```
Acquisition code and exact queries in manifest; do not repeatedly refresh historic source data against an unchanging blocker. Current fixed receipts remain authoritative for this checkpoint. Independent verification reconstructs all 800 aggregates and 69 raw receipts (with cache), 117 Huang checks, 590 returns, 56 correlations, six support sets, all 182 estimates via QR/HAC4/8, 18 reporting guards. Source coverage not causal proof; past CP26/29 results untouched. 
