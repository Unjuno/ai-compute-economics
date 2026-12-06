# Collection 24 — lag associations and catalogue correction audit

Parent CP23 `5a0a1de`. Exploratory time-series regressions, not a causal event study. Sources fixed through November 2026. New upstream review of selected catalogue revisions is the only additional external acquisition; no live market series refreshed.

## Upstream data issue

The equal-provider-label matched-price chain can be dominated by a small set of erroneous recorded rates. For example, the 2025-10-19 link is -11.5678 log percentage points, all attributed to the watsonx label. Review ten purposively selected LiteLLM commits using frozen CP05 API-page hashes and the exact upstream commit and first-parent raw catalogue bytes (single-parent commits only). No third-party code executed. Match positive same-key provider/mode and both prior/current input/output tariff pairs to the weekly key-transition ledger. Acquired 18 distinct raw snapshots, retained in cache. 53 distinct weekly transitions match across 10 commits; 24 are linked to two commits explicitly describing incorrect prices, and 43 are linked to the broader set of maintainer fix/audit labels including the 24. Pricing updates with no explicit correction classification are not automatically excluded. Source dates are commit dates, not price-effective dates. The source explicitly calls some entries incorrect; it does not establish a counterfactual historical market tariff or date. No raw catalogue replaced.

The correction sensitivities retain original matched key and provider-label denominators, setting selected log-relative contributions to zero **only at the matched transition**. This is not backdating the correct price. June 2 2024=100 to November 29 2026: raw 67.7836, explicit-incorrect-only neutralization 76.6944, broader-fix-label neutralization 84.1092. October 19 2025: -11.5678 log points becomes -0.6622 or 0.0000. August 30 2026: -5.2915 becomes +0.3207 under broad neutralization. This materially limits interpretation of recorded price changes as market repricing. Corrections are incomplete; unresolved first-parent/integration-time history remains. See `catalog_fix_audit.json`, `upstream_fix_matches.csv`, and `correction_sensitivity_weekly.csv`. Source MIT notices in CP05. The source contribution ledger is diagnostic only.

## Dynamic association design

131 Sunday catalogue levels (130 adjacent returns); H100 reconstructed GPU Economy has 99 levels, 98 adjacent returns. Use unique calendar week (not GPU×week duplicate token observations). The common sample requires four prior and two subsequent price-return dates to be present, to keep lag/lead samples comparable: 92 weeks ending 2025-02-16..2026-11-15. Token-only extended sample has 124 weeks, 2024-07-07..2026-11-15. Subsequent returns only restrict the edges; their values do not enter the baseline predictors.

For each event classification, group by organization/day. Count unique groups per role. Groups containing both open and closed counts contribute to both, not independent observations; auxiliary counts only groups with neither main role. Out-of-scope records excluded. Scope is CP21's 289 non-exhaustive lifecycle records, not confirmed exact weight or API launches. Baseline uses broad count, current and 1–4 prior weeks, auxiliary current and sum of four prior weeks, intercept and linear calendar trend. Sensitivities: core release definition, dates +/-1 day, binary presence instead of counts, quarter fixed effects, two future leads, prior lags only, AR1, and exclusion of weeks with any of the six known official tariff events in current/prior four bins. Date +1 yields identical weekly group counts across all 131 dates (no Sunday boundary shift in this inventory), so it is not an independent robustness result. Excluding known tariff records is incomplete and can remove mediators. AR1 partial sum is not a propagated impulse response. All specified models are reported, no significance filtering.

Dependent variables are weekly 100*ln(price ratio), including matched-provider and dynamic-provider price, components of the dynamic basket, equal-key diagnostics, neutralized matched-price variants, H100 catalogue, input 0/100% scenarios. Same-X OLS makes the dynamic coefficient vector equal to the sum of its four component vectors, verified numerically. There are 108 model fits, 170 leave-one-quarter-out estimates, no repeated windows presented as independent data. Ordinary least squares, SVD full-rank and condition checks. Report only n >= max(60,4*k) and condition <=1e8; arbitrary reporting guard, not power. Bartlett HAC conditional SE with lags 4 and 8 actual calendar-week differences (not adjacency after omissions), finite sample scale n/(n-k); see Newey and West (1987), DOI 10.2307/1913610. These are conditional descriptive SE, not causal intervals or p-values. Quarter deletion ranges are deterministic sensitivity, not CIs.

A lag coefficient is an association of the response with one additional registered org-day count, holding regressors fixed. Sum of 0–4 coefficients is the model-implied cumulative association of a one-week count impulse, not an identified treatment effect. Lead coefficients are association with future event counts, not proof of anticipation or a valid test of causal assumptions. The non-synchronous/effective tariff time limitations from CP22/23 remain.

## Findings on common 92 weeks

Baseline cumulative log-point associations (per one additional org-day):

| Outcome | Open | Closed | Open minus closed | Difference HAC4 SE |
|---|---:|---:|---:|---:|
| matched token (raw) | -0.4191 | -0.2122 | -0.2069 | 0.4218 |
| matched token, explicit incorrect only neutralized | +0.0213 | +0.0506 | -0.0293 | 0.2296 |
| matched token, broader fix labels neutralized | +0.0624 | -0.0750 | +0.1374 | 0.1285 |
| dynamic token | +0.7407 | +0.5740 | +0.1668 | 1.6421 |
| H100 reconstructed catalogue | +1.5158 | -0.0720 | +1.5878 | 1.0362 |

Changing core eligibility flips the raw matched open-minus-closed difference from -0.2069 to +0.5522. The extended token sample's raw broad-count difference is +0.5392 (124 weeks); changing coverage changes the result, not a separate independent replication. Quarter deletion raw matched contrast spans -0.4981..+0.0109; dynamic spans -1.8843..+1.2524; H100 +0.4838..+2.3623. The positive H100 descriptive difference persists across these deletion samples but no causal identification, valid effect interval, or exact response lag established. Source series have different timing and limited coverage. CP24's long-lag model only admits reconstructed H100. All 21 CP23 regimes remain in feasibility table and earlier separate-period diagnostics. Do not force short or monthly series into weekly regression. Further work: exact tariff source/first-parent audit, matched endpoint identity, supply/quantity controls, defensible exposure-based comparison.

## Reproduce

```sh
# pinned CP22/23 source caches needed only for source-fix acquisition/review:
python3 data/collection_24/review_catalog_fixes.py /workspace/ai-compute-collection/weekly_cache /workspace/ai-compute-collection/catalog_fix_cache
OPENBLAS_NUM_THREADS=1 python3 data/collection_24/build_lag_diagnostics.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_24/verify_lag_diagnostics.py
# optional exact raw receipt verification:
OPENBLAS_NUM_THREADS=1 python3 data/collection_24/verify_lag_diagnostics.py --weekly-cache /workspace/ai-compute-collection/weekly_cache --fix-cache /workspace/ai-compute-collection/catalog_fix_cache
```

Tested Python 3.12.3, NumPy 2.2.6, CPU float64 with one BLAS thread (CP23 wheel receipt). All 108 fits and HAC4/8 independently recomputed via QR and calendar-distance sandwich; 170 quarter deletions verified; 53 exact source pairs and all 130 sensitivity links checked against source data. No provider effective-price audit of all 670 transitions. See the repository registry for active/pinned inputs and source limitations.
