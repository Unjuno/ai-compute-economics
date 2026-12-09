# Public figure and data guide — CP55

This guide documents the four public figures, their exact plotted tables and the limits of their interpretation. Source snapshot: **`921323d420c3eec4e300b6a27ad139e8153295ef`**, audited 9 December 2026 JST. This package presents existing frozen results; it adds **zero market observations, zero statistical model fits and zero production forecasts**.

[English overview](../README.md) · [日本語概要](../README.ja.md) · [Reproduction](../docs/REPRODUCING.md) · [Input pins](inputs.json) · [Generated manifest](manifest.json)

## 1. Outputs and evidence types

| Figure | Evidence and numerical input | Exports | Plotted table |
|---|---|---|---|
| Market history | Descriptive frozen levels; [CP36 aligned panel](../data/collection_36/aligned_weekly_levels.csv) | [SVG](../docs/figures/market_history.svg), [PNG](../docs/figures/market_history.png) | [655 rows](tables/market_history.csv) |
| Release windows | Descriptive matched-group differences; [CP54f summary](../research/event_mix_2027/summary.json) | [SVG](../docs/figures/release_windows.svg), [PNG](../docs/figures/release_windows.png) | [12 contrasts](tables/release_windows.csv) |
| Forecast errors | Fixed-vintage retrospective errors; [CP54k saved MAEs](../research/forecast_claim_2027/result.json), independently checked against [CP54h predictions](../research/forecast_power_2027/result.json) | [SVG](../docs/figures/forecast_errors.svg), [PNG](../docs/figures/forecast_errors.png) | [9 MAEs](tables/forecast_errors.csv) |
| Claim detection | Synthetic joint-claim selection frequencies; [CP54k results](../research/forecast_claim_2027/result.json), read with the [interpretation correction](../research/forecast_claim_2027/interpretation_addendum.json) | [SVG](../docs/figures/claim_detection.svg), [PNG](../docs/figures/claim_detection.png) | [9 counts, rates and intervals](tables/claim_detection.csv) |

Four numerical input files and two supporting documents are pinned by Git blob SHA, SHA-256 and byte length in `inputs.json`. The supporting documents are the CP54k interpretation correction and the [CP36 attribution notice](../data/collection_36/NOTICE.md). `manifest.json` additionally records generator/verifier hashes, output hashes, runtime and figure metadata. [Market notes](market_figures_notes.json) and [forecast notes](forecast_figures_notes.json) retain machine-readable captions, sources, support and limitations.

## 2. Figure 1: historical levels

**Measurement.** The panel contains 131 consecutive Sunday-ending calendar slots from 2024-06-02 through 2026-11-29. The five displayed series are the token catalogue sensitivity index, H100 SXM rented-offer proxy, A100 SXM4 rented-offer proxy, BTC USD price and Bitcoin network hashrate. The GPU pair shares one panel; the other series have separate panels.

**Transformation.** Read the five existing level columns, retain their recorded values and units, and reshape to one row per series-week. No new index rebasing, smoothing, interpolation, forward fill, statistical estimation or aggregation is performed by the figure code. Weekly BTC means and the TH/s-to-EH/s conversion are already present in the frozen input. The token base is the first displayed week at 100.

**Support and display.** Token and BTC series each have 131 observations. Each GPU has 127 observations and blanks on 2024-06-02, 2026-03-15, 2026-09-06 and 2026-09-13. `source_regime` and `segment_id` preserve distinct source periods and missing-week gaps. Each GPU has three disconnected plotted segments. The exporter regime begins on 2026-03-22; solid lines identify backfill and dashed lines identify exporter observations. Missing values are empty CSV fields, never zero prices. The token vertical axis spans 80–103 and is explicitly labelled; the other level axes start at zero.

**Interpretation.** The token catalogue sensitivity series ends at 84.126749493. This does not establish a corresponding change in effective payments or in quality-adjusted inference cost. GPU rented offers are quote-based proxies with changing composition, not invoices. The frozen BTC history was captured after the period; it is not a point-in-time availability record. Weekly GPU/BTC means and Sunday catalogue snapshots have different measurement cadence. Hashrate measures estimated Bitcoin network computation; it is not a direct measure of AI GPUs, electricity consumption or conversion of mining facilities.

See [CP36 methods](../data/collection_36/README.md), [CP29 catalogue comparability](../data/collection_29/README.md) and [CP30 GPU market definitions](../data/collection_30/README.md).

## 3. Figure 2: matched release-window contrasts

**Fixed selection.** Read the primary CP54f `all`, `shift0`, `H4`, `paired_net` summary rows. Both displayed contrasts use exactly 20 open-only and 23 closed-only anchor weeks. Do not replace the matched post sample with the larger post-only sample. The broader summaries contain 97 paired anchors across all groups and 112 supported post anchors; these are not independent experiments.

**Windows.** The post statistic contains the anchor-week link and the next four links. The equally long pre statistic contains the immediately preceding five links. Group labels are those in the existing registry; they do not certify exact access-start timestamps or remove confounding events.

**Transformation.** For each GPU and each of the total, within-state and state-mix components, subtract the closed-only group mean from the open-only group mean. For the first bar use the paired post values; for the second use the paired post-minus-pre values. This produces 12 differences. Decimal subtraction preserves the stored eight-decimal precision. Component sums may differ from total by up to 0.00000002 percentage points because the source means are already rounded.

| GPU | Total: matched post, open minus closed | Total: matched post minus pre, open minus closed |
|---|---:|---:|
| A100 SXM4 | −0.55658325 pp | +3.66376199 pp |
| H100 SXM | −2.16919119 pp | +1.95533177 pp |

**Limits.** Every one of the 112 supported post windows overlaps other registered event clusters. The displayed means carry no new sampling confidence interval. Pre-period subtraction does not supply an untreated counterfactual or a parallel-trends design. This is not a causal difference-in-differences estimate. Within-state prices can still change fine geographic, machine or bundle composition. The two-rental-state composite endpoint here differs from the rented-offer-only levels in Figure 1. [Full CP54f method and results](../research/event_mix_2027/README.md).

## 4. Figure 3: common-period forecast errors

**Target and models.** Use the same 65 target weeks, 2025-07-06 through 2026-11-29, for all three models and three outcomes. M0 predicts zero weekly log change. M1 is an OLS model with intercept and the two-week lags of the outcome's weekly log change and BTC price's weekly log change. M2 adds the two-week lag of hashrate's weekly log change. Each origin uses eligible training targets no later than two weeks before the target and at least 52 training rows. Figure production reads saved errors; it does not refit the models.

**Transformation and check.** Read the nine historical MAEs saved in CP54k. Independently compute absolute-error means from CP54h's 195 prediction rows (65 weeks for each of three outcomes, with all three models on each row). The builder and separate verifier both require agreement with the saved values. Only the text labels are rounded to four decimal places. CSV values and bar heights retain source precision.

**Interpretation.** M0 has the lowest MAE in every panel. M2 has a slightly lower A100 MAE than M1, but a higher MAE than M0. No market meets the descriptive requirement that M2 beat both comparators. Bars start at zero, with separate panel scales. Absolute magnitudes should not be used to rank markets because target definitions differ. No empirical significance interval is asserted. The frozen-vintage comparison is not a real-time historical backtest, and the historical token endpoint differs from the strict prospective endpoint. [CP54h](../research/forecast_power_2027/README.md) and [completed retrospective synthesis](../reports/forecast_retrospective_complete_ja.md).

## 5. Figure 4: synthetic joint-claim selection

**Fixed selection.** Display only CP54k `pooled4`, method `marginal_envelope_iut`, settings `equal_required_5`, `equal_required_10` and `equal_required_20`. The same percentage of the market's historical M0 MAE is added to both required loss differences. The inherited family that shifts one difference twice as much is excluded. Selection is the directly counted intersection of both passing comparisons, not a product of marginal success probabilities.

**Support.** Each setting uses 8,000 accepted artificial samples, retaining the first 40 supported positions from 46 calendar slots. All three panels use 0–100%. Only three tested settings are connected; the lines do not imply estimates at intermediate settings or extrapolation. The same artificial draws are reused across markets and shifts, so the plotted points are not independent experiments.

**Uncertainty.** Saved joint counts and pointwise 95% Wilson interval bounds are converted to percent for plotting. The independent verifier recomputes those bounds from the counts. These intervals measure finite Monte Carlo uncertainty conditional on the construction. They are neither simultaneous bands nor uncertainty about real-market parameters, source selection, measurement error or future structural change. No combined uncertainty or universal coverage factor is estimated.

**Critical interpretation boundary.** Centering the source pool does not establish a zero expected loss difference after conditioning on support and selecting its first 40 eligible weeks. Therefore the artificial shifts are not certified true risk improvements, and the displayed frequencies are not a real-market power guarantee. The [correction](../research/forecast_claim_2027/interpretation_addendum.json) is a mandatory input to this presentation. CP54l's structural refits use residual-standard-deviation signal units, a different construction; they cannot be compared directly with these percentages. [CP54k theory and diagnostics](../research/forecast_claim_2027/README.md), [CP54l refits](../research/forecast_refit_2027/README.md).

## 6. Variables, units and arithmetic

These definitions cover the displayed quantities and the transformations above. Currency and counted GPU-hour units are explicitly non-SI; they are not silently treated as physical energy or capacity.

| Symbol / field | 意味（日本語） | SI unit; displayed unit | Definition | Domain / conditions | Type |
|---|---|---|---|---|---|
| `week_ending` | 週末日 | Calendar label; no SI unit | Recorded Sunday-ending study week | 131 fixed dates; no compressed-row time substitution | Date label |
| `token_sensitivity` | tokenカタログ感度指数 | 1; index points | Frozen CP29 sensitivity series as aligned by CP36 | Positive recorded values, first displayed value 100 | Scalar |
| `h100_offer`, `a100_offer` | 貸出中GPUの提示価格代理値 | No SI currency unit; USD per GPU-hour | Recorded rented-offer proxy for the named model | Positive observed values or missing; regimes kept separate | Scalar or missing |
| `btc_usd` | BTC価格の週平均 | No SI currency unit; USD per BTC | Mean of seven labelled daily closes, already frozen | Positive observed value | Scalar |
| `hashrate_eh_s` | ネットワーク推計計算率 | s⁻¹; EH/s | Daily estimated hashes per second, averaged within the week; one EH is 10¹⁸ hashes | Positive observed value; not GPU FLOP/s | Scalar |
| `difference_pp` | 公開群間の平均差 | 1; percentage points | Open-only mean minus closed-only mean within the same matched summary | Real; total, within-state or state-mix component | Scalar |
| `MAE` / `mae` | 平均絶対予測誤差 | 1; log pp | Mean absolute discrepancy between the recorded weekly log change and its model prediction over the 65 common targets | Nonnegative; log pp means 100 times a natural log of a same-unit price ratio | Scalar |
| B | M1に対する損失改善 | 1; log pp | M1 absolute error minus M2 absolute error | Real; positive favours M2 | Scalar |
| C | M0に対する損失改善 | 1; log pp | M0 absolute error minus M2 absolute error | Real; positive favours M2 | Scalar |
| `injected_*_shift_log_pp` | 人工的に加える差 | 1; log pp | Five, ten or twenty percent of the recorded CP54k historical M0 scale, added equally to B and C | Three fixed settings; not certified conditional expected gains | Scalar |
| `both_pass_count` | 二条件同時通過数 | 1; count | Number of accepted simulations in which both required comparisons pass | Integer from 0 through 8,000 | Integer scalar |
| `accepted_samples` | 採用人工標本数 | 1; count | Denominator of the reported joint frequency | Exactly 8,000 in each plotted setting | Integer scalar |
| `both_pass_rate` | 二条件同時通過割合 | 1; percent after display conversion | Joint success count divided by accepted sample count | 0 through 1 | Probability estimate |
| `wilson95_low`, `wilson95_high` | 点ごとのMC区間端点 | 1; percent after display conversion | Saved Wilson lower and upper bounds for a single joint count | Ordered values between 0 and 1 | Two scalar probability bounds |

**Unit check.** The two prices inside a log ratio have the same units, so the ratio and its log are dimensionless. Absolute errors and their B/C differences retain the same log-pp scale. Multiplying a historical MAE by a dimensionless percentage preserves that scale. Dividing a success count by a sample count produces a dimensionless probability; multiplying by 100 only changes its display to percent. A rental quote in USD/GPU-hour cannot be converted into USD/token or joules without additional workload and power measurements.

**Numerical example.** For H100, CP54k records the historical M0 scale to ten decimal places as 3.5792702932 log pp. Its actual 10% injected shift is 0.35792702932 log pp in each required comparison, as recorded in the CSV. The unrounded historical MAE displayed in Figure 3 is 3.5792702931815383 log pp. The saved joint count is 4,928 of 8,000 accepted samples, yielding 61.6%. The shift scale and the selection rate are different quantities.

## 7. Runtime and verification contract

Run from a checkout of this package:

```sh
python -m pip install -r requirements-analysis.txt
python -m publication.build --check
python -m publication.verify
```

Use Python 3.12, Matplotlib 3.10.8, NumPy 2.3.5, Pillow 13.0.0 and the FreeType 2.6.1 bundled with the supported Matplotlib wheel. The complete plotting dependency pins are in [requirements-analysis.txt](../requirements-analysis.txt). Backend: Agg. Font: bundled DejaVu Sans. PNG resolution: 170 dpi. SVG keeps searchable text; stable SVG IDs and metadata avoid timestamp-dependent bytes. Arithmetic uses CPU binary64, with decimal subtraction for the already rounded release means. There is no GPU model, accelerator clock, quantization zero-point or inference ABI requirement. This is not a runtime benchmark.

`build --check` validates six source pins, rebuilds into a temporary directory and compares all **15 generated files** byte for byte: eight images, four CSVs, two notes and one manifest. It does not alter the checkout. `build --write` is the explicit intentional refresh operation. The independent [verify.py](verify.py) imports neither figure module and checks the four numerical tables, counts, support, source hashes, publication links, SVG structure and PNG dimensions. It does not independently rerun every historical or simulated model fit.

The documented acceptance rule is **PASS only if all declared checks succeed; FAIL on any mismatch or missing required file**. Missing private raw archives leave optional original-source verification unperformed; they do not invalidate the stated offline derived-data replay and must not be described as checked. CI executes the publication gate alongside both existing research jobs. [Full reproduction guide](../docs/REPRODUCING.md).

Potential failure modes include wrong model or units, filling missing weeks with zero, joining across source changes, unmatched release samples, replacing a joint count with marginal counts, changed input bytes, font/runtime changes, and stale image or data links. The verifier includes direct checks for these numerical and artifact boundaries. Figure legibility and scientific interpretation also receive human-style visual and reading review; passing code does not eliminate measurement or identification limitations.

## 8. Attribution and reuse

Original project software is [MIT-licensed](../LICENSE). That license does not relicense external data, excerpts or their adaptations.

- **Coin Metrics Community Data:** BTC price and hashrate inputs, and relevant adaptations, retain CC BY-NC 4.0. Credit Coin Metrics and this project's transformations; follow the [CP36 notice](../data/collection_36/NOTICE.md). Figures 1, 3 and 4 depend on the BTC context directly or through historical forecasts/simulation inputs. No provider endorsement is implied.
- **500.farm-derived GPU aggregates:** the offer series and rental-state decomposition have their own documented acquisition history and conditions. Read [CP30](../data/collection_30/README.md), [CP36](../data/collection_36/README.md) and [CP54f](../research/event_mix_2027/README.md). Do not apply the GPU Economy compilation's separate CC BY 4.0 terms to these series.
- **Token catalogue sources:** preserve the catalogue/provider notices and the documented source corrections; the sensitivity series is a project transformation. See [CP29](../data/collection_29/README.md) and [source notes](../docs/sources.md).
- **Other repository source families:** GPU Economy and BroadRouter/BroadNet compilation attribution conditions do not remove rights in provider text or trademarks. The source register and individual manifests remain authoritative for the captured material.

Use [CITATION.cff](../CITATION.cff) plus the exact commit identifier for the project, and separately acknowledge contributing data sources. This guide records documented conditions; it is not a new legal clearance for every possible downstream use.
