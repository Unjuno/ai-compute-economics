# CP61 — Price change, sample turnover and quality-support decomposition

2026-12-10 JST. Supplemental exploratory analysis of CP60's fixed Zhu v1.0.1 archive and strict primary/Wayback endpoint filter. No new network observations, price-effect causal identification, forecasts, or changes to frozen CP55 results. Specifications selected after CP60 and initial support inspection; not external preregistration.

## Results

January 2025 to July 2026, 75% input/25% output listed-price blend. Start 356 eligible endpoint keys, end 1,487, both 117, all 19 months 101. Keys are provider/model/effort/channel/source identities, not actual release, retirement or service-availability events. End-only keys 1,370; start-only 239. Of these 1,369/238 have source model IDs absent in the opposite month. These counts measure observation turnover, not verified product entry and exit.

| Definition | Ordinary cumulative change |
|---|---:|
| All endpoint geometric mean | +38.9656% |
| Same keys at two endpoint months | +2.8181% |
| Same keys in all 19 months | +4.7767% |
| Adjacent matched-key chain | -4.0312% |

The 18 links contain 14,199 repeated endpoint-month comparisons, not independent observations: 13,604 unchanged at absolute log tolerance 1e-12, 241 upward, 354 downward. Archival carry-forward and reporting may contribute to apparent rigidity; not transaction-price duration evidence.

## Exact composition decomposition

Let y=ln(p/(1 USD per million tokens)). Define A,B as eligible start/end key sets; C=A intersection B. A bar denotes equal-weight mean over the indicated set and month. Then:

    mean_B(y_end) - mean_A(y_start)
    = [mean_C(y_end)-mean_C(y_start)]
      + [mean_B(y_end)-mean_C(y_end)]
      + [mean_C(y_start)-mean_A(y_start)].

This follows by inserting and subtracting the two common-key means. The terms in 100 log points are +2.7791, -10.1696, +40.2960; sum +32.9056, equivalent to +38.9656% ordinary change. The last two are observational composition differences, not causal impacts of entry or exit. The weighted-entry and exit identities are independently checked. Provider-label midpoint decomposition on 12 common labels: within-label +33.3813 log points, provider mix +0.3766, start/end noncommon corrections +0.7201/-1.5724; same total. Within-label includes model turnover.

## Quality adjustment identification

On CP60's strict common-provider quality crosswalk, 33 start and 147 end observations. 119/147 (80.9524%) ending rows have theta higher than the maximum of the starting rows. The two-period provider-FE regression adds a fixed retrospective quality score. Frisch-Waugh-Lovell residualization gives exact identity a_adj = a_unadj - beta * gamma, where gamma is the coefficient of the ending-period dummy in quality regressed on that dummy and provider FE. Full fit beta=0.4812848, gamma=1.3419678; wedge -0.64586875 log units. Artificial_analysis label accounts for 73.2074% of that wedge; its FE time weight 64.6830%. It is a source label, not necessarily a selling firm.

| Sample/specification | n start/end | Time-only change | Quality-adjusted change | Quality slope |
|---|---:|---:|---:|---:|
| Full CP60 | 33/147 | -21.17% | -58.68% | +0.4813 |
| Common global theta range (CP60) | 30/28 | -43.29% | -29.59% | -0.8607 |
| Within each provider-label theta range | 29/25 | -24.32% | -9.56% | -0.8511 |
| Exact same endpoint keys | 15/15 | -3.91% | -3.91% | -0.4587 |

Common-range trimming changes the estimand. No specification is certified as market-wide true price. Matched endpoint fit has seven distinct fixed-score model IDs per period and four provider labels. Its quality/time cross-product is exactly zero: repeating the same fixed scores with equal weights in each period makes the score orthogonal to the within-provider time dummy. Hence the quality adjustment leaves the fitted time coefficient unchanged. This does not imply no technical progress: the score is fixed by construction; matched incumbents omit entry of new capability.

Five leave-one-provider fits: omitting artificial_analysis reverses the quality slope to -0.1354 and gives -43.84% adjusted change; omitting other labels gives -59.07% to -60.71%. All 128 leave-one-quality-model fits estimable, adjusted change -63.80% to -52.36%. No inferential confidence interval is implied; the main fragility here is provider/support selection rather than a single model ID. Upstream benchmark score errors, actual fixed revision, and transaction price/quantity remain unresolved.

## Variables and dimensions

| Symbol | Meaning | Unit | Domain / type |
|---|---|---|---|
| p | fixed input/output blend | USD per million token (currency non-SI) | positive scalar |
| y | log of p divided by reference unit | dimensionless | real scalar |
| A,B,C | endpoint key sets | dimensionless | finite sets |
| d | ending-month indicator | 1 | 0 or 1 |
| q | retrospective theta | 1 (scale-specific) | real scalar |
| a_unadj,a_adj | time dummy coefficients | 1 | real scalar |
| beta | quality slope | 1 per theta unit | real scalar |
| gamma | within-provider time coefficient for q | theta units | real scalar |

The product beta*gamma is dimensionless like the log price difference. Ordinary rate is 100*expm1(log difference); do not sum ordinary percentage changes across additive log parts. All exact identities checked at absolute tolerance 1e-12.

## Replay and limits

CP60 archive input SHA-256 7560ba942b61be85b9d9c4504ea5ac332fe1dbc693998cef7cf1e6c98efbacf7. CP60 analyzer SHA-256 93b668556346f5bb9245f1b44783b6c80a9b52c69808dc3e5068aabb56a8e330. Python 3.12.3, Linux x86_64, DuckDB 1.4.4, threads=1, CPU binary64. Two actual executions, byte-identical result SHA-256 be3c1c7a0d273dde7b2f91edddf33dc73375caddbaf1e5e8dd818e16d05397a3. Source code SHA-256 fc00910e05e50cc9c6b6bfc8cf2708b8f364b9862fd93269f47ba90d0ea4cc86. Run:

```sh
python -m research.measurement_decomposition_2027.analyze --archive /path/to/price-of-intelligence-v1.0.1.zip --output /tmp/cp61.json
cmp /tmp/cp61.json research/measurement_decomposition_2027/result.json
```

Requires pinned CP60 upstream archive and DuckDB as described in [CP60](../measurement_bridge_2027/README.md). Attribution: Zhu, Yiven (Louis) (2026), The Price of Intelligence, https://doi.org/10.5281/zenodo.22177190, CC BY 4.0 compilation, upstream terms retained. No external archive or raw pages added. H: composition and support materially change measured price/quality-adjustment; T: fixed 19 months, full population of eligible keys, exact decompositions and full deletion diagnostics; D: descriptive identity checks PASS, causal effect and unique market-wide price UNCERTAIN; C: archival selection, key identity, measurement error, omitted variables; U: sensitivity results are not confidence intervals. No new CI step was added in this analysis-only checkpoint; raw replays are separate from existing CI.
