# CP62 — Release-date context, observation turnover and new-model list prices

2026-12-10 JST. Analysis-only exploratory supplement. CP60 frozen public Zhu v1.0.1 archive (SHA-256 7560ba942b61be85b9d9c4504ea5ac332fe1dbc693998cef7cf1e6c98efbacf7), CP60 eligible Wayback/first-party/primary positive input-output endpoint keys, January 2025 to July 2026. 3:1 input/output blend. No new HTTP market observations, causal estimates, or prospective forecasts. Design selected after metadata inspection, not independent preregistration.

## 1. Observational turnover and launch evidence

Historical Wayback rows have no direct release-date or open-weights metadata. All 405 rows with valid date and binary weight metadata come from later Artificial Analysis records, 405 distinct literal IDs, no conflicting pairs. Only 342 of 2,234 eligible historical source model IDs match these literal IDs. Backward joining is retrospective and not proof of stable identity. Across the 18 adjacent-month links, 1,937 newly observed endpoint transitions, 806 disappearing transitions; 42 returning endpoint transitions and 17 new endpoints of previously observed model IDs. Of 1,878 first-observed source model IDs (1,878 keys), 224 have an exact ID metadata match and capture date at or after reported release in the same or next calendar month; 69 are at least two calendar months later, 11 captured before reported release, 1,574 lack metadata. The near-release criterion is observational; date disagreements and left censoring are retained. The 1,878 IDs are not independently verified product releases.

Independently join the CP33 frozen 292-event register (Git blob 8b120410eaabb3101743174a2f48ed423f11a5c7) using CP60 strict quality crosswalk, unique upstream developer, exact NFKC/casefold names ignoring spaces, hyphens and underscores, a unique broad open/closed candidate event. 33 strict crosswalk keys have registry context; among first-observed keys 21 link to 11 distinct events; only 6 also have literal-ID external date metadata (4 exact-date agreement, 2 disagreement). Neither context matching nor normalization certifies model access or open-weight licensing.

## 2. Price change versus turnover

18-month exact telescoping decomposition in 100 log units (ordinary percent change in parentheses):
- Matched adjacent endpoint prices: -4.114744 (-4.031238% chained).
- All incoming observation composition: -0.392097.
- All disappearing observation composition: +37.412444.
- Overall geometric mean: +32.905603 (+38.965572%).

Incoming near-release first-observed keys contribute +10.871708 log points relative to the current month's common-key mean; metadata-missing first-observed keys -5.181158; remaining incoming categories are in result.json. Disappearing keys that do not return before the fixed window ends and whose model ID is absent in the next snapshot contribute +32.898003 log points. The repeated transition decomposition and CP61 endpoint decomposition use different reference sets, but have the same endpoint total. No observed disappearance establishes retirement.

For months t-1 and t, let A,B be eligible key sets and C=A intersection B. With y=ln(p/(1 USD per million tokens)), the difference of the all-key mean equals (mean_C y_t - mean_C y_(t-1)) plus (mean_B y_t - mean_C y_t) plus (mean_C y_(t-1) - mean_A y_(t-1)). Inserting/subtracting the two C means proves this identity. Each incoming category G has contribution |G|/|B| times (mean_G y_t - mean_C y_t); summing the disjoint categories recovers the incoming term. Outgoing groups use |G|/|A| times (mean_C y_(t-1) - mean_G y_(t-1)). Summing over adjacent calendar links telescopes to the endpoint difference. All components are dimensionless log differences; ordinary percentages are 100*expm1(log difference), not additively decomposable.

## 3. Near-release model comparison

All 224 qualifying first-observed IDs are in the artificial_analysis provider/source label. Reported open_weights=True: 117 IDs; False: 107 IDs. False is a source flag, not a verified closed-service classification. Price outcome is posted input/output blended rate, not paid or quality-equivalent price. Model equal weights within strata, strata equal weights in the primary contrast; all qualifying IDs happen to have one initial endpoint key.

| Specification | Open / not open IDs | Common month/provider strata | Open vs not-open ordinary price ratio minus one |
|---|---:|---:|---:|
| Both classes present, primary | 113/100 | 15 | -86.0006% |
| At least two each | 91/91 | 11 | -81.2425% |
| At least three each | 84/89 | 10 | -82.4009% |
| Strict theta crosswalk, same-row unadjusted month/provider FE | 22/35 | 8 | -82.5395% |
| Same-row quality adjusted | 22/35 | 8 | -67.1240% |
| Global common theta range, adjusted | 20/21 | 7 | -62.9178% |
| Within-month/provider common theta range, adjusted | 10/10 | 5 | -54.3298% |

All 15 primary strata have lower open-group geometric mean. Leave-one-month/provider-stratum primary range -87.4081% to -80.3944%. The quality fit uses 80 score-linked IDs before restricting to common strata, then 57/41/20 in the shown specifications. On the last narrow overlap, the quality slope changes to -0.2580 from +1.2765 in the full common-strata quality fit. This and the sample loss preclude a general fixed-quality conclusion. No confidence intervals, causal price effects or market representativeness are asserted.

For each supported month/provider stratum, difference of open and not-open mean log prices; aggregate equal stratum weights and exponentiate. The same-provider incumbent-relative contrast agrees exactly because the common baseline cancels. For quality fits use y=alpha_stratum + delta*open + beta*theta + error, within-stratum demeaning, unadjusted and adjusted on identical selected rows. Require >=10 per group and >=3 common strata, nonsingular Gram matrix. Normal equations and elimination identities follow CP60; no inference. Sensitivity choices were made during exploratory analysis.

## 4. Subsequent price changes

Retain the same key at every intermediate month, no interpolation. The one-/three-month follow-up availability is 106/85 open IDs and 96/81 not-open IDs, respectively, before same-stratum restriction. Median model log changes are zero in both groups at both horizons. Common-stratum equal-weight relative changes (open minus not-open, exponentiated): +9.7460% at one month (102/89 IDs, 14 strata), +13.7471% at three months (81/74 IDs, 12 strata). Leave-one-stratum ranges -6.4805% to +16.9091%, and -7.8187% to +24.2861%. Thus initial price differences are more stable in this selected sample than subsequent relative price changes. Attrition, later metadata, source reporting, model capabilities and service definitions remain confounds.

## 5. Variables, dimensional checks, reproducibility

| Symbol | Meaning | SI unit / display | Domain / type |
|---|---|---|---|
| p | positive blend of posted input/output rates | USD per million token (currency non-SI) | positive scalar |
| y | log ratio of p to its reference unit | 1 | real scalar |
| A,B,C,G | eligible and category key sets | 1 | finite sets |
| t | calendar month | month label | category |
| open | source weight flag | 1 | binary |
| theta | external retrospective quality | 1, scale-specific | real scalar |
| delta | within-stratum log group contrast | 1 | real scalar |
| beta | quality coefficient | inverse theta scale | real scalar |

Price ratios cancel units. beta*theta and delta are dimensionless. Counts are repeated key transitions, not independent sample sizes. H: observed price composition and release-linked price gaps can be separated descriptively; T: 18 links, 224 near-release IDs, same-stratum and quality-overlap sensitivity; D: arithmetic PASS, general fixed-quality and causal claims UNCERTAIN; C: source coverage, release/alias mismatch, unobserved quality and price-effective time; U: descriptive sensitivities only, no estimated combined uncertainty.

Runtime Python 3.12.3/Linux x86_64, DuckDB 1.4.4, one thread, CPU binary64. Two full executions from pinned raw archive yielded byte-identical compact JSON (SHA-256 da716e21bfc8d4f8c6234b917e6d5a15be521a38832084c189fd41e40b6e972c); analyzer SHA-256 9f5db2c1e4728a9e2dc5e4144f2f7f0cc7d2bb32219d94dd74f9f4437b87c9f9. Separate saved-result verifier 153 checks including CP61 numerical agreement, coefficient recomputation, counts and leave-one-stratum sensitivity.

```sh
python -m research.release_observation_2027.analyze --archive /path/to/price-of-intelligence-v1.0.1.zip --registry data/collection_33/final_event_register.csv.gz --output /tmp/cp62.json
cmp /tmp/cp62.json research/release_observation_2027/result.json
python -m research.release_observation_2027.verify
```

Requires CP60 external ZIP and DuckDB; see [CP60](../measurement_bridge_2027/README.md). Attribution: Zhu, Yiven (Louis) (2026), The Price of Intelligence, https://doi.org/10.5281/zenodo.22177190, CC BY 4.0 compilation; upstream rights retained. Raw archive/third-party pages are not added. No new CI gate; direct raw replay and saved-result verification were performed separately. This is not a complete legal audit or prospective forecast evaluation.
