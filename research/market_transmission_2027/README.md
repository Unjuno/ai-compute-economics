# CP63 — Model observation activity, GPU quantities and monthly price changes

2026-12-10 JST. Exploratory supplement to CP62. No new HTTP market collection or causal estimates. Five frozen input Git blobs checked; monthly source support and all calculations saved. Analysis-only: no new CI gate, no change to prospective forecast schedule or CP55 frozen results.

## 1. Scope and sample

January 2025 through July 2026; 18 adjacent calendar-month changes, 16 common valid GPU links. March and April 2026 links excluded because March is incomplete and spans the backfill/exporter boundary. GPU values from CP30 complete calendar months: observed count gauges and weighted mean of daily stratum p50 offers, not invoices, shipments, installed capacity, GPU utilization, or actual compute quantities. Price, stock and rented-share identities use period mean counts (not the average of daily shares). Each link has one identical source regime at both endpoints. BTC monthly averages rebuilt from complete daily CP36 observations. Project token index takes the last Sunday of each month, external rates take their saved archive-month labels. These are calendar alignments, not simultaneous timestamps.

Features: CP62 first-observed same/next-release-month ID counts and source open_weights flags (later metadata selected; all 224 IDs have the artificial_analysis label); CP62 posted-price gap among months with both groups, matched-price chain and composition terms. CP33 broad main events count unique organization/day clusters separately, union for total; the difference of open vs closed-service-candidate counts cancels mixed clusters. No equivalence between CP62 source flags and CP33 service/weight categories. A missing price gap is not zero. All descriptive associations and sensitivity specifications are retained, not significance-selected.

## 2. GPU market-state trajectories

Ordinary endpoint changes within each source regime, not connected across the boundary:

| GPU | Period | Rented-offer proxy | Rented count | Total observed count | Rented-share ratio relative change |
|---|---|---:|---:|---:|---:|
| H100 SXM | 2025-01 to 2026-02 | -30.25% | +109.18% | +47.74% | +41.59% |
| H100 SXM | 2026-04 to 2026-07 | +44.25% | -49.84% | -45.30% | -8.30% |
| A100 SXM4 | 2025-01 to 2026-02 | -32.80% | +196.67% | +228.91% | -9.80% |
| A100 SXM4 | 2026-04 to 2026-07 | -2.19% | -4.49% | +3.54% | -7.75% |

13 old-regime links and three new-regime links. H100 price and observed stock changes have pooled Pearson r=-0.690, A100 +0.037; price and rented count r=-0.364/+0.432. Opposite price/rented-count directions occurred 8/16 links for each GPU, but with distinct directions: H100 seven down/up and one up/down; A100 eight down/up. These signs alone cannot identify supply or demand curves. Counts include platform entry/exit, host selection and verification changes.

Within-state price versus rented/available composition: average absolute contributions old/new regime H100 3.110/21.101 versus 0.321/1.941 percentage points; A100 8.133/9.870 versus 0.799/0.874. These contributions are not variance shares; absolute values do not add to the absolute total change. This suggests the observed price moves primarily within the two broad rental states rather than from their mixture, but the finer GPU strata remain uncontrolled.

## 3. Are model observations connected to GPU prices?

Pearson correlations on identical 16 links unless noted. These are finite sample descriptions.

| Predictor | H100 price | A100 price |
|---|---:|---:|
| CP62 near-release observed IDs | +0.628 | +0.558 |
| CP33 registered main org/day clusters | -0.230 | +0.040 |
| CP62 open-minus-not-open observation count | +0.402 | +0.278 |
| CP33 open-minus-closed candidate cluster count | -0.173 | -0.297 |
| CP62 matched token-price change | +0.148 | +0.494 |
| Project token sensitivity change | -0.090 | +0.063 |
| BTC hash change | +0.225 | +0.205 |
| BTC USD change | +0.157 | -0.025 |
| CP62 near-release open/not-open log-price gap, n=13 | +0.149 | -0.191 |

The near-release count/price relationship has important fragility. H100 Spearman +0.155, backfill-only +0.061; excluding May 2026 reduces Pearson to +0.063 (all month deletion results retained). May is the largest observed H100 price increase (+41.12 log pp) and observed stock decrease (-39.89 log pp), with 31 near-release IDs and only five main registered org/day clusters. A100 Spearman +0.683, backfill-only +0.508 and delete-one range +0.501 to +0.624: a more persistent contemporaneous association in this small selected sample.

Near-release counts correlate +0.753 with all incoming endpoint keys, +0.596 with first-observed metadata-missing keys, and -0.183 with registered main organization/day clusters (n=16). Thus the measure is strongly linked to archive observation coverage rather than corroborated by the independent registry. A coverage diagnostic residualizing both the near-release count and GPU price change on incoming key count yields partial r=+0.423 (H100) and +0.281 (A100). Using near-release IDs / incoming key count instead gives +0.334/+0.393. This is not an adjustment for an exogenous confounder: incoming counts contain the observed near-release count and selection can induce bias. No causal reading.

A100 external matched-token-price change correlates +0.494 with GPU price, +0.611 with rented count. H100 +0.148/-0.059. The project token sensitivity correlations are small and definition-dependent. Neither price gap, counts, nor recorded BTC changes establish cross-market causal transmission.

## 4. Temporal diagnostics

Predictor calendar month t versus target change labeled t-1, t, t+1, retaining the same eligible predictor months at all three offsets and requiring all three adjacent links in one regime. Near count and registry n=12; price gap n=10. No forecast: current prices and release metadata are later-retrieved. The preceding-month column is a timing diagnostic, not a randomized placebo.

| Predictor / GPU | t-1 | t | t+1 |
|---|---:|---:|---:|
| Near count / H100 price | -0.001 | -0.004 | +0.044 |
| Near count / A100 price | +0.195 | +0.515 | +0.217 |
| External matched token-price change / H100 | -0.315 | +0.088 | +0.090 |
| External matched token-price change / A100 | -0.237 | +0.508 | +0.020 |
| Registered main clusters / H100 price | -0.207 | +0.187 | -0.072 |
| Registered main clusters / A100 price | -0.179 | +0.137 | +0.034 |

The higher pooled contemporaneous correlations do not translate into a consistent next-month relationship. On the lag-comparable sample, H100 near-count contemporaneous r is essentially zero. A100's external matched-price relationship is mostly contemporaneous. These are exploratory associations on 12 months, not evidence of no future predictability. Do not select the most favorable lag from the additional saved diagnostics.

## 5. Definitions and exact arithmetic

| Symbol | Meaning | SI unit / display | Domain / type |
|---|---|---|---|
| t | calendar month | month label | category |
| R,A,S | average rented, available, total marketplace counts | count, dimensionless | positive scalar, S=R+A within rounding |
| u | ratio of average rented/total counts | 1 | R/S, (0,1) |
| p_r,p_a | state-specific offer prices | USD/GPU-hour (hour=3600 s, currency non-SI) | positive scalar |
| P | composite offer proxy | USD/GPU-hour | u p_r+(1-u)p_a |
| L_X | log change of positive X | 1, 100 log units | 100 ln(X_t/X_(t-1)) |
| x,y | observed feature/outcome | field-specific | finite scalar |
| r | Pearson correlation | 1 | [-1,1], nonconstant supports n>=8 |

R=S*u implies ln R=ln S+ln u at each positive endpoint. Subtraction and multiplication by 100 give L_R=L_S+L_u. The CP54e midpoint decomposition of P gives exact price and state-mix terms: mean(u)*(p_r1-p_r0)+(1-mean(u))*(p_a1-p_a0) and (u1-u0)*(mean(p_r)-mean(p_a)); sum P1-P0. Dividing each by P0 and multiplying by 100 gives percentage-point contributions. For correlation, center each series on its sample mean; inner product divided by product of Euclidean norms is dimensionless. Partial correlation uses residuals after least-squares projection onto the centered incoming count and is independently checked against (r_xy-r_xz*r_yz)/sqrt((1-r_xz^2)(1-r_yz^2)). No extrapolation from within-state price to unit cost of inference.

H: observation-based model activity and GPU market-state changes exhibit compatible descriptive timing and source-robust association. T: 18 fixed calendar links, 16 eligible shared GPU links, all reported features, within-regime, rank, all deletion and same-month lag support diagnostics. D: accounting and reproducibility PASS; stable cross-market transmission and causal identification UNCERTAIN. C: archival selection, source regime changes, capacity/demand shifts, common shocks, model identity, measurement timing, small samples. U: no combined measurement uncertainty, confidence intervals or statistical power estimate. Reporting guard n>=8 is only a numerical minimum, not a validity or inference threshold. Specification decisions made during exploration after CP62, not independent preregistration.

## 6. Reproduction

Python 3.12.3, Linux x86_64, CPU float64, standard library. No GPU or DuckDB required for this saved-input analysis. The pinned underlying data remain attributed to 500.farm/Vast.ai (derived aggregates only), Coin Metrics CC BY-NC 4.0, Zhu (2026), The Price of Intelligence, DOI 10.5281/zenodo.22177190, CC BY 4.0 compilation with upstream rights retained. No raw external archive, provider source text or credentials added.

Stage these existing repository inputs into a directory with filenames as shown:

```sh
mkdir -p /tmp/cp63-inputs
cp data/collection_30/market_periods.csv.gz /tmp/cp63-inputs/
cp data/collection_36/btc_daily.csv /tmp/cp63-inputs/
cp data/collection_36/aligned_weekly_levels.csv /tmp/cp63-inputs/
cp data/collection_33/final_event_register.csv.gz /tmp/cp63-inputs/
cp research/release_observation_2027/result.json /tmp/cp63-inputs/cp62_published.json
python -m research.market_transmission_2027.analyze --inputs /tmp/cp63-inputs --output /tmp/cp63.json
cmp /tmp/cp63.json research/market_transmission_2027/result.json
python -m research.market_transmission_2027.verify
```

Two actual replays gave byte-identical JSON SHA-256 15591618965f7cd7359d7b60658c0a84ed3aaa3cb123f48aff20363f343e054a. Analyzer SHA-256 3773518b7c57948260f343f1f36c41c8edbe2d90e4d66a674c9fe7423bcdf2e0. Independent standard-library correlation and accounting verification PASS, 338 arithmetic/support groups; not 338 independent experiments. Direct replay and saved-result verification were performed; no new CI gate added in this analysis-only checkpoint.
