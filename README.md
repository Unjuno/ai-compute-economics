# AI Compute Economics

**Reproducible evidence on AI compute prices, model releases, and Bitcoin network context.**

[日本語](README.ja.md) · [Figure and data guide](publication/FIGURE_GUIDE.md) · [Reproduce](docs/REPRODUCING.md) · [Research index](research/README.md) · [Cite](CITATION.cff)

This project asks how LLM API tariff catalogues and GPU rental offers change around model releases, and whether Bitcoin price and hashrate add useful forecasting information. It preserves source definitions, missing observations, historical snapshots and the calculations needed to audit each conclusion.

**Publication closeout: CP59, 10 December 2026.** The scientific results and public figures remain the frozen CP55 edition (9 December 2026); CP56–58 complete the operational preflight. [Release scope and handoff](docs/checkpoints/59-release-closeout.md). The bounded retrospective studies and their public presentation are complete. The package is published on the default [`main` branch](https://github.com/Unjuno/ai-compute-economics), integrated through [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1). The merge preserves the full historical checkpoint ancestry. See the [completion record](research/forecast_completion_2027.json) and [publication checkpoint](docs/checkpoints/55-publication.md).


**Final integrated supplement (CP69, 10 December 2026): [results, evidence boundaries and stop condition](docs/checkpoints/69-final-supplement-closeout.md).** CP55 is the frozen scientific edition; CP60–69 add external measurement, inference-cost and synthetic operating-scenario diagnostics without changing those figures. This is the finished bounded retrospective/exploratory package, not completed prospective validation.

## What the evidence supports

| Question | Result and boundary |
|---|---|
| What moved historically? | Frozen weekly catalogue and GPU offer proxies can be described alongside BTC price and network hashrate. These are different measurements, with source breaks and missing weeks. |
| Did open model releases reduce GPU prices more than closed releases? | The descriptive group contrast changes sign when the preceding window is included on the same matched anchors. Overlapping events and composition changes prevent a causal interpretation. |
| Did adding hashrate improve forecasts? | In the same 65 historical evaluation weeks, the hashrate model did **not** beat the zero-change benchmark in any of the three series. This is a fixed-vintage retrospective comparison. |
| Is the future evaluation already complete? | No. Synthetic diagnostics and their verification software are complete; the final prospective specification, pre-issued forecasts and their future outcome evaluation remain pending. |

The complete evidence is in the [historical synthesis](reports/final_historical_synthesis_ja.md), [integrated research report](reports/final_research_v2_0_ja.md), and [retrospective forecast report](reports/forecast_retrospective_complete_ja.md) (Japanese).

## 1. Prices and network context have different measurement scopes

![Four historical panels show the token catalogue sensitivity index, H100 and A100 rented-offer proxies, BTC price, and Bitcoin hashrate. GPU gaps and source changes are unconnected.](docs/figures/market_history.svg)

**131 weekly calendar slots, 2 June 2024–29 November 2026.** The token sensitivity index moves from 100 to 84.13. GPU panels show USD per GPU-hour for rented-offer proxies; each GPU has 127 observed weeks and four missing weeks. Solid and dashed segments distinguish acquisition regimes. BTC panels use weekly means of daily price closes and network hashrate estimates. These levels do not establish a relationship between mining capacity and AI compute supply.

The token series is a historical catalogue sensitivity measure, not a constant-quality paid-price index. The GPU series is not an invoice price or a constant-composition index. The token axis starts at 80 and is labelled accordingly; the other level panels start at zero. Sources and definitions: [CP36](data/collection_36/README.md), with [Coin Metrics attribution](data/collection_36/NOTICE.md).

[SVG](docs/figures/market_history.svg) · [PNG](docs/figures/market_history.png) · [CSV: all 655 series-week rows, including missing values](publication/tables/market_history.csv)

### Supplemental external measurement audit (CP60, 10 December 2026)

[CP60 external-data measurement bridge](research/measurement_bridge_2027/README.md) uses a hash-verified public Zhu dataset (21,791 price rows). Over the aligned 2025-01–2026-07 month labels, our fixed catalogue sensitivity changes −3.22%, the upstream matched-chain series −10.30%, and the upstream rolling quality-adjusted series −52.80%. Our separate raw-data matched chain and nine quality-fit sensitivities are reproducible. Quality overlap restriction reverses the fitted quality coefficient: do not treat the full-range estimate as a fixed-quality market truth. Paid-gateway summaries and task-cost proxies are separate measurements. The frozen CP55 figures remain unchanged.

### Supplemental analyses CP61–65 (10 December 2026)

- [CP61: Catalogue turnover, matched price changes and quality support](research/measurement_decomposition_2027/README.md)
- [CP62: Release observation coverage and initial versus subsequent tariffs](research/release_observation_2027/README.md)
- [CP63: Monthly GPU state and timing/coverage sensitivity](research/market_transmission_2027/README.md)
- [CP64: Conditional demand/supply identification](research/structural_identification_2027/README.md)
- [CP65: Output-token task proxies and rental-only thresholds](research/inference_cost_bridge_2027/README.md)

CP65 audits 821 positive task-proxy rows. At assumed input:output 3:1, translating the saved blended-rate times output-count proxy to a no-cache scenario bill introduces a constant factor of four, which does not change fixed-ratio relative indices. For 82 selected July observations, 551/3,321 pairwise tariff/task-cost rankings reverse. The 183 open-weight-flagged July keys have rental-only break-even median 346.73/129.24 output tokens per paid GPU-second at H100/A100 available-offer prices. These are conditional thresholds, not measured speeds, hardware feasibility, actual invoices or profitability. CP55 figures and prospective gates remain unchanged.

### CP66: measured throughput and conditional rental economics (10 December 2026)

[Benchmark cost bridge](research/benchmark_cost_bridge_2027/README.md): 24 matched Lambda H100/A100 configurations, two 15-cell Winder.AI H100 runs, and nine Spheron H100 load measurements. Holding the 2024 Lambda throughput table fixed, H100 is faster in all 24 cells but has lower rental-only output-token cost in 20/24 April and 0/24 July 2026 available-offer scenarios. Winder vLLM at the reported $3.49/h changes from $6.457 to $0.263 per million output tokens between concurrency 1 and 50; the high-load rental-only scenario meets seven of ten July named API tariffs at full paid-time activity, two at 25%. These are source-measured throughputs recombined with historical quotes/tariffs, not our own GPU benchmark, actual invoices, or verified equal-quality service. Six source files are revision/hash pinned.

### CP67: joint latency and rental-cost bounds (10 December 2026)

[Joint SLO cost frontier](research/slo_cost_frontier_2027/README.md) derives finite-sample joint TTFT/completion count bounds from Winder's rounded nearest-rank percentiles. Two marginal p99 passes imply at least 196/200 joint passes, not 99% joint or future reliability. Across 14 comparable repeat configurations, four illustrative SLOs, three rental prices, four paid-time activity fractions and four startup-amortization cases, 1,488 eligible costs are computed. Under the reported $3.49/h and fully active amortized conditions, the FP16 minimum worst-repeat upper rental-only cost per 1,000 jointly compliant requests is $1.646 (100 ms/2 s limits), $0.205 (300 ms/2.5 s), $0.069 (1.5 s/4 s). Corresponding sufficient comparisons against ten historical July named API tariffs: 0, 5, 7. These are deterministic bounds on recorded summaries and hypothetical workload costs, not new inference, future SLOs, matched quality or bills.

### CP68: stochastic arrivals and queue-cost scenarios (10 December 2026)

[Queue-cost model](research/queue_cost_model_2027/README.md): 480 synthetic scenarios and 3,840 replicates, calibrated only to CP67's closed-loop capacity anchors. At mean 10 requests/s, the hypothetical vLLM-anchored fluid cap-50 capacity curve yields held-out joint relaxed-latency compliance 100% under Poisson arrivals versus 44.60% under alternating burst intensity. The synchronous bulk surrogate yields 30.58% versus 15.10%. Among 96 policy-selection cells, 50 select on tuning seeds and 46 pass all separate held-out seeds; strict-SLO cells pass 0/4 selected. These are stylized queue disciplines, not production scheduler, real arrivals, GPU measurements, future SLO guarantees or invoices. The full simulation output is compressed and hash-pinned; readable summary and independent explicit-queue checks are included.

### CP69: final fleet and overflow sensitivity

[Final fleet-cost scenarios](research/fleet_cost_closeout_2027/README.md) compare 15 hypothetical policies across 360 scenarios and 2,880 replicates using CP68's exact arrivals. The 1,440 cost/SLO selections depend strongly on assumed remote compliance (95/99/100%). At mean 10 requests/s with periodic bursts, a one-GPU hybrid routes 16.06% of arrivals remotely; its minimum held-out modeled compliance is 99.13% at an assumed 95% remote compliance. Cold startup 39.6s exceeds the 10s high phase, so reactive scaling cannot serve that initial phase. All are synthetic conditions, not observed API latency, production scaling or invoices. [Final integrated report](docs/checkpoints/69-final-supplement-closeout.md).

## 2. Release-window comparisons depend on the preceding period

![On the same 20 open-only and 23 closed-only anchors, the mean open-minus-closed total contrast reverses sign after subtracting the preceding window, for both A100 and H100.](docs/figures/release_windows.svg)

This comparison uses the same **20 open-only and 23 closed-only anchor weeks** for both displays. The post window contains the anchor-week change and four following changes; the pre window contains the five preceding changes. The open-minus-closed total contrast changes from **−0.56 to +3.66 percentage points for A100**, and from **−2.17 to +1.96 for H100**, after subtracting each anchor's pre window.

These are descriptive means, without a confidence interval or an independent-event interpretation. All 112 supported post windows in the wider comparison contain other registered event clusters. The total is decomposed into within-rental-state price and rental-state composition contributions. This composite offer proxy differs from the rented-offer series in Figure 1; neither is a fixed-quality price index. [CP54f methods and limits](research/event_mix_2027/README.md).

[SVG](docs/figures/release_windows.svg) · [PNG](docs/figures/release_windows.png) · [CSV: 12 plotted contrasts](publication/tables/release_windows.csv)

## 3. A simple forecast benchmark remains difficult to beat

![Mean absolute error is smallest for M0, the zero-change forecast, in token sensitivity, H100 and A100. The hashrate model M2 does not beat M0.](docs/figures/forecast_errors.svg)

All models use the same **65 target weeks, 6 July 2025–29 November 2026**. M0 predicts zero weekly change. M1 uses an intercept and the two-week lags of the outcome's weekly log change and BTC price's weekly log change. M2 adds the two-week lag of hashrate's weekly log change. Training ends at least two weeks before each target and requires at least 52 eligible rows. These are weekly log-change models, not dollar-price forecasts.

| Series | M0: zero change | M1: BTC baseline | M2: add hashrate |
|---|---:|---:|---:|
| Token catalogue sensitivity | **0.0516** | 0.2346 | 0.2462 |
| H100 rented-offer proxy | **3.5793** | 3.6916 | 3.7277 |
| A100 rented-offer proxy | **3.6623** | 3.7460 | 3.7286 |

Values are mean absolute errors in **log percentage points**; lower is better. The panels have independent vertical scales. A100's M2 improves slightly on M1, but still loses to M0. A later-captured historical data vintage was used, so this is not evidence of what an investor or operator could have forecast in real time. No significance claim follows from these bars. [CP54h](research/forecast_power_2027/README.md), [CP54k](research/forecast_claim_2027/README.md).

[SVG](docs/figures/forecast_errors.svg) · [PNG](docs/figures/forecast_errors.png) · [CSV: nine MAEs](publication/tables/forecast_errors.csv)

## 4. Synthetic detection rates do not certify a market advantage

![In a synthetic experiment with equal 5, 10 and 20 percent loss-difference shifts, joint comparison selection rates differ across token, H100 and A100. Error bars show pointwise Monte Carlo intervals.](docs/figures/claim_detection.svg)

A market claim requires the hashrate model to pass **both** comparisons: against M1 and against M0. This figure presents the fixed primary CP54k `pooled4` scenario and marginal-envelope intersection-union procedure. Each setting has **8,000 accepted synthetic samples**, selecting the first **40 supported weeks within 46 calendar positions**. The injected shift is 5%, 10% or 20% of that market's historical M0 error, applied equally to the two loss differences.

At the 10% setting, both comparisons pass in **0.5625% of token samples, 61.6% of H100 samples, and 21.7375% of A100 samples**. Error bars are pointwise 95% Wilson Monte Carlo intervals, not total uncertainty or simultaneous coverage. Source-pool centering does not guarantee equal conditional expected loss after support selection: the shifts are experimental parameters, not certified true risk improvements. See the [interpretation correction](research/forecast_claim_2027/interpretation_addendum.json) and [full methods](research/forecast_claim_2027/README.md).

[SVG](docs/figures/claim_detection.svg) · [PNG](docs/figures/claim_detection.png) · [CSV: nine rates, joint counts and interval bounds](publication/tables/claim_detection.csv)

## Reproduce the figures

Use **Python 3.12** and the pinned packages. After cloning the repository and installing dependencies, figure reconstruction uses checked-in inputs offline; no GPU or API key is needed.

```sh
git clone https://github.com/Unjuno/ai-compute-economics.git
cd ai-compute-economics
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python -m publication.build --check
python -m publication.verify
```

The first check rebuilds into an isolated temporary directory and requires byte-identical figures, tables, provenance notes and manifest. The second independently checks the numerical tables against frozen inputs, file hashes, SVG/PNG structure and publication links. [The figure guide](publication/FIGURE_GUIDE.md) documents every transformation; [the manifest](publication/manifest.json) records exact source and output hashes. Rendering uses Matplotlib 3.10.8, Agg and bundled DejaVu Sans; numerical values use CPU binary64.

For the complete historical and supplemental checks, use [REPRODUCING.md](docs/REPRODUCING.md), including **Node.js 22** and full Git history. CI separates `publication`, `frozen-research` and the legacy `reproduce` job; require all three on the exact commit under review. These are reproducibility checks, not a benchmark of computation speed or scientific validity.

## Repository map and completion boundary

| Path | Purpose |
|---|---|
| [publication/FIGURE_GUIDE.md](publication/FIGURE_GUIDE.md) | Figure sources, transformations, units, uncertainty and reuse conditions |
| [publication/tables](publication/tables) | Exact plotted values in four CSV files |
| [research/README.md](research/README.md) | Registered frozen study, supplemental analyses and change policy |
| [research/datasets.csv](research/datasets.csv) | Dataset grain, period, provenance and limitations |
| [reports](reports) | Detailed reports, predominantly in Japanese |
| [data/collection_43](data/collection_43) | Earlier integrated research package and downloadable dashboard |
| [docs/REPRODUCING.md](docs/REPRODUCING.md) | Figure-only, full research, legacy and optional raw-source checks |

Completed: bounded retrospective evidence, synthetic evaluation diagnostics, reproducible public figures, and reviewable source/verification code. Pending work and evidence: the final prospective specification, scheduled observations, forecasts issued before their targets, future outcome evaluation, transaction-level effective prices, and a design identifying causal release effects. A configured collector or a simulation pass does not complete those future tasks. [Machine-readable status](research/forecast_completion_2027.json).

The older checkpoint-by-checkpoint landing page is preserved in [the pre-publication commit](https://github.com/Unjuno/ai-compute-economics/blob/921323d420c3eec4e300b6a27ad139e8153295ef/README.md).

## Citation and rights

Use [CITATION.cff](CITATION.cff) and record the exact Git commit. No DOI or peer-reviewed publication is claimed. Original project software uses [MIT](LICENSE); third-party datasets and their adaptations retain source-specific terms. In particular, Coin Metrics Community data and adaptations retain **CC BY-NC 4.0** and attribution requirements. GPU Economy compilation terms must not be assumed to cover the separate 500.farm-derived series. Review [source notes](docs/sources.md), collection notices and the [figure guide](publication/FIGURE_GUIDE.md) before reuse.
