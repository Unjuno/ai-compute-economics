# CP64 — Conditional demand/supply identification on GPU-market proxies

2026-12-10 JST. Analysis-only exploratory supplement, building on CP30, CP54c/e, CP63. Three pinned input Git blobs. Both GPUs share the same 124 adjacent full-week changes (91 backfill, 33 exporter) from June 2024 to November 2026. No bridge over missing weeks or source regimes. No new market collection, causal estimates, fitted elasticities, or prospective forecasts. The elasticity range and equilibrium formulation are analyst-chosen illustrative assumptions, not preregistered or empirical bounds.

## 1. Model and identification

| Symbol | Meaning | Unit / display | Domain and type |
|---|---|---|---|
| Q | marketplace rented count gauge period mean | count (dimensionless) | positive scalar, not market-wide transactions |
| S | total observed count gauge period mean | count (dimensionless) | positive scalar |
| u | rented share | 1 | Q/S in (0,1) |
| P | offer price proxy | USD/GPU-hour (currency non-SI, hour=3600 s) | positive scalar |
| q,p | 100 ln(current/prior) for Q,P | 1, log pp | real scalars |
| d,s | hypothetical demand/supply intercept shifts | 1, log pp | real scalars |
| e_d,e_s | positive absolute demand/supply price elasticities | 1 | positive scalars |
| V_p,V_q,C | finite-sample price/quantity variances and covariance, denominator n | (log pp)^2 | real scalars, positive variances |
| n | eligible weeks | count | positive integer |

Use the hypothetical equations q=d-e_d*p and q=s+e_s*p. Adding e_d*p to the first and subtracting e_s*p from the second gives d=q+e_d*p and s=q-e_s*p. For every positive pair e_d,e_s and each observed pair p,q these constructed shifts satisfy both equations by substitution. Without restrictions on shifts or external exclusion restrictions, no unique elasticity pair or structural shocks are identified. Even this model requires market-clearing prices and quantities, not established for our offer/count proxies.

For any fixed price proxy, the extrema of the affine shift on e in [0.25,2] are at its two endpoints. Taking the minimum and maximum over all four proxies gives sharp extrema for this discrete proxy set and interval of elasticities; a range containing zero does not certify a common sign. This is not a confidence interval or a calibrated economic uncertainty interval. For unrestricted e>0, q and the coefficient of e of the same weak sign imply that sign when at least one is nonzero. If their signs oppose, the positive root -q/coefficient exists; below and above that root, signs differ. Union over all four proxies yields the unrestricted sign diagnostic. Floating tolerance 1e-10 log pp.

Four price proxies are rented state, available state, composite price using the ratio of period-mean counts, and Fisher-type state-weighted relative as in CP54e. Q is the rented count gauge in all cases; using a price other than the rented-state price is an intentional measurement sensitivity diagnostic, not an alternative verified equilibrium. q=100 ln(Q1/Q0)=100 ln(S1/S0)+100 ln(u1/u0) follows from Q=S*u at both endpoints. All ratios cancel units. Different price proxies are never added.

## 2. Conditional sign results

| GPU | Four price proxies disagree in weekly sign | Bounded demand sign fixed | Bounded supply sign fixed | Unrestricted demand sign fixed | Unrestricted supply sign fixed |
|---|---:|---:|---:|---:|---:|
| H100 | 55/124 | 85/124 | 90/124 | 29/124 | 40/124 |
| A100 | 47/124 | 74/124 | 69/124 | 47/124 | 30/124 |

Bounded signs require agreement over the four proxies and all e in [0.25,2], not just a single grid point. H100 has 64 and A100 39 weeks with both signs fixed under the bounded diagnostic. With rented price only, corresponding demand/supply sign fixed counts are 96/117 and 100/94. Thus both price proxy choice and elasticity restrictions materially affect conclusions. All counts including negative/positive separately and regime splits are saved. These are conditional algebraic signs, not discovered real supply/demand shocks.

## 3. Overlapping release windows

Use CP54c's open_only and closed_only weekly registration classifications (not isolated treatments). Each supported anchor requires five complete weekly changes before and five beginning with the anchor; all ten changes have one source regime. There are 97 supported anchors, with 20 open-only and 23 closed-only in the principal contrast. Five-week sums are log changes; subtract the equal-length pre-window and then compare group means. Never treat this as difference-in-differences with an untreated counterfactual.

| Open-only minus closed-only contrast, post minus pre (log pp) | H100 | A100 |
|---|---:|---:|
| Rented count q | +3.9734 | +13.3505 |
| Total observed count component | +16.0504 | +11.3131 |
| Rented-share component | -12.0770 | +2.0373 |
| Rented-state price p | +2.9453 | +2.5825 |
| Available-state price p | -1.3788 | +8.8414 |
| Composite price p | +1.1027 | +3.2212 |
| Fisher-type price p | +1.5510 | +4.0379 |
| Conditional demand contrast, bounded four-proxy extrema | [1.2158,9.8640] | [13.9961,31.0333] |
| Conditional supply contrast, bounded four-proxy extrema | [-1.9172,6.7310] | [-4.3324,12.7048] |

Under the hypothetical equilibrium equations and bounded elasticities, demand contrast is positive for both, supply contrast is not sign-identified. A100's positive demand contrast survives unrestricted positive elasticities over all four proxies because q>0 and every p>0. H100 does not: the available-state price contrast is negative. This does NOT identify the effect of releasing open weights, actual demand, or an exogenous structural shock. The open-only group differs in observation periods and composition. Backfill-only paired comparison has 18/16 anchors; exporter has 2/7 and is withheld (minimum five in each group). H100 backfill-only post-minus-pre quantity contrast +10.2915, stock +26.3650, share -16.0734; rented price contrast -1.2108, rather than pooled +2.9453. The pooled price direction is not regime-robust. Full same-week/post-only/paired contrasts retained.

## 4. Can a zero-covariance restriction identify the elasticities?

Expand the covariance of the hypothetical shifts:

Cov(d,s) = Cov(q+e_d*p,q-e_s*p)
         = V_q + e_d*C - e_s*C - e_d*e_s*V_p.

Setting this equal to zero and collecting e_s terms gives e_s*(C+e_d*V_p)=V_q+e_d*C. Whenever the denominator is nonzero, e_s=(V_q+e_d*C)/(C+e_d*V_p). This is one equation for two unknown elasticities. When C<0 and p,q are not perfectly correlated, C^2<V_p*V_q implies -C/V_p < -V_q/C. The denominator changes sign at the first threshold, numerator at the second; a strictly positive solution requires e_d strictly between them. For C>=0 and positive variances every positive e_d gives positive e_s. Thus a continuum is possible, not point identification. Zero sample covariance is not independence or a population moment restriction.

For the illustrative rectangle [0.25,2]^2, the covariance expression is affine in one elasticity holding the other fixed. Its maximum/minimum therefore occurs at a corner by applying this fact twice. Its continuous image of the connected rectangle is an interval, hence zero is attainable exactly when the corner extrema straddle zero (including endpoints). This tests exact finite-sample compatibility of that restrictive conditional construction, not a statistical hypothesis test.

| GPU / pooled sample | Rented price-quantity correlation | Positive e_d interval allowing zero covariance with some positive e_s | Zero covariance attainable with both elasticities in [0.25,2], by price proxy |
|---|---:|---|---|
| H100 | -0.2727 | (0.9705,13.0459) | 0/4 |
| A100 | -0.3876 | (0.7242,4.8204) | 2/4 (rented, available) |

For pooled H100 rented-price proxy, the covariance is positive throughout the assumed rectangle [285.699,457.178] in squared log-pp units. At assumed e_d=2, exact zero sample covariance instead requires e_s=10.4127. For A100 e_d=2 gives e_s=1.6009. In the old regime H100 0/4 and A100 2/4 price proxies allow exact zero covariance in the rectangle; in the new regime both 4/4. These results demonstrate assumption and regime sensitivity, not estimates or an economic rejection of orthogonal market shocks. In particular, both elasticities might lie outside the illustrative range, shocks might correlate, or the proxy equilibrium model might not hold.

## 5. H/T/D/C/U and verification

H: price/quantity alone cannot uniquely identify structural shifts; conditional directions and exact moment compatibility depend on proxy definitions, elasticities and regime. T: fixed 248 weekly observations, four price proxies, exact interval endpoints, all regime comparisons, 97 full-support anchor windows. D: algebra and reproducibility PASS, true market elasticity, structural causal shocks and model-release causal effects UNCERTAIN. C: listing selection, market regime, price discrimination, actual transactions, capacity/availability and correlated shocks. U: no statistical confidence intervals, combined measurement uncertainty or calibrated elasticity bounds. These are explicitly exploratory calculations after CP63.

Python 3.12.3, Linux x86_64, CPU binary64, standard library. Two actual analyzer runs yielded identical compact JSON SHA-256 5b9e6d35c6a3e2afea6489377d1b13d52a8f59bc4e0762ebecddf5994962cda5. Analyzer SHA-256 a38c47e9bd8659554546ff95917c1c3dc098dbd55dd27c45f47041d9b5a0c848; separate verifier SHA-256 88ec167e3484aa32263385fa84c974e71d40a5dce20c8e797f0493b90bbf6137. Independent 314 check groups: pinned inputs, price and quantity reconstruction, sign ranges, moments, event windows. These are not independent experiments or proof of scientific identification. No new CI gate in this analysis-only checkpoint.

```sh
mkdir -p /tmp/cp64-inputs
cp data/collection_30/market_periods.csv.gz /tmp/cp64-inputs/
cp research/gpu_mix_2027/weekly_links.csv /tmp/cp64-inputs/
cp research/joint_market_2027/weekly_joint_panel.csv /tmp/cp64-inputs/
python -m research.structural_identification_2027.analyze --inputs /tmp/cp64-inputs --output /tmp/cp64.json
cmp /tmp/cp64.json research/structural_identification_2027/result.json
python -m research.structural_identification_2027.verify --inputs /tmp/cp64-inputs
```

Sources: [CP30](../../data/collection_30/README.md), [CP54c](../joint_market_2027/README.md), [CP54e](../gpu_mix_2027/README.md). 500.farm/Vast.ai derived public aggregates, no raw-response redistribution. Coin Metrics CC BY-NC 4.0 and source-specific rights retained. No changes to frozen data or scheduled observations.
