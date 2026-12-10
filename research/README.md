# Research control plane

This directory is the stable entry point for the append-only research history, now integrated into `main`. Do not confuse the legacy refresh pipeline (`src.pipeline`, `analysis.full`, generated `docs/status.md`) with the fixed historical study.

**Public presentation, CP55 (2026-12-09 JST): [English overview](../README.md), [Japanese overview](../README.ja.md), [four-figure guide](../publication/FIGURE_GUIDE.md), and [reproduction instructions](../docs/REPRODUCING.md).** The public package presents existing frozen results with four SVG/PNG figures, four plotted CSV tables, six source pins and an independent verifier. It adds no observations, model fits or forecasts and does not promote the frozen registry. The separate `publication` CI job checks deterministic figure replay and numerical/link correspondence. [Checkpoint](../docs/checkpoints/55-publication.md). The public package is integrated into the default `main` branch through [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1), with checkpoint ancestry preserved.

**Frozen retrospective completion (2026-12-09 JST): [Retrospective forecast evaluation, CP54h–l](../reports/forecast_retrospective_complete_ja.md).** CP54k closes claim-specific paired power and composite-null boundary diagnostics; CP54l closes structural signal/reversal refitting. Existing history does not establish M2 superiority to both M1 and zero-change forecasts. The scheduled pilot and future prospective evidence remain pending. The source-pool-centering/conditional-support limitation is recorded explicitly; conditional stress passes do not certify real-market error control.

Reproduce the two final supplements with `node research/forecast_claim_2027/analyze.mjs --check`, `node research/forecast_claim_2027/verify.mjs`, `node research/forecast_refit_2027/analyze.mjs --check`, and `node research/forecast_refit_2027/verify.mjs`. The frozen-research CI job runs all four. [Machine-readable completion record](forecast_completion_2027.json) separates completed retrospective work from pending prospective evidence.

- [Long-term research roadmap 2027–2029 (Japanese)](../docs/long_term_roadmap_ja.md) and [structured plan](roadmap_2027.json): execution begun; current gates in [execution status](execution_status.json).
- [Research goal and acceptance gates (Japanese)](../docs/research_goal_ja.md): proposed v2.0 scope and planned CP39–43.
- [Dataset register](datasets.csv): path, grain, period, units, usage status, provenance and limitations.
- `registry.json`: historical checkpoint commit pins, active checkpoint, and hash of the frozen-file inventory.
- `frozen_inventory.csv`: exact SHA-256/size of each frozen collection file and additional legacy dependency. Root README and generated status reports are not frozen research input.
- [Research status and next work](../docs/research_status.md): maintained narrative, separate from the legacy generated table.
- [Final exploratory v1.0 report](../reports/final_research_v1_0_ja.md).
- [BTC hashrate extension](../reports/btc_hashrate_ja.md): CP36, preserving the CP35 exploratory v1.0 snapshot.

## One command interface

Python 3.11+ for metadata/hash checks; NumPy for numerical verification and Matplotlib 3.10.8 for CP36 figures (current pinned dependencies: `requirements-analysis.txt`). Earlier checkpoints record their original runtime separately. PyArrow 20.0.0 only for the optional external quality archive check. Pin the tested Python 3.12/CPU environment if requiring byte-identical regeneration. No network or credentials in offline mode.

```sh
python -m src.research status
python -m src.research verify
python -m src.research verify --historical  # full git history required
python -m src.research verify --numerical   # cumulative CP23–54 checks; NumPy and Node 22+
python -m src.research reproduce            # temporary directory, no source mutation
# Optional locally cached primary bytes:
python -m src.research verify --numerical --cache-root /workspace/ai-compute-collection
```

The reproduce command rebuilds CP23 decomposition/timing, CP24 lag diagnostics, CP25 history comparison, CP26 cross-cadence integration, CP27 provider sensitivity, CP28 archive reconciliation and timing sensitivity, CP29 comparability diagnostics, CP30 GPU market quantity/price analysis, CP31 contract-rate context, CP32 recognized revenue/capacity yield, CP33–35 final event/source/common-support comparisons, and the CP36 BTC hashrate extension in an isolated temporary copy, and compares recorded hashes. It does not reacquire external TPI, quality, first-parent catalogue or BTC sources, or regenerate the selected source-fix audit; use their documented commands and preserved source bytes for that. The upstream correction sensitivity file is a fixed input unless the optional raw source audit is rerun. A failure stops the workflow; never silently replace the active snapshot. Existing v0.3 validation remains separate.

CI has separate legacy-pipeline and frozen-research jobs. The research job checks historical pins with full git history, runs the numerical verifiers, and compares isolated regenerated outputs with their recorded hashes. A legacy-pipeline success alone does not establish that the research job passed.

## Change policy

1. Acquire external bytes with explicit license, source URL, capture interval, hash and failure receipt. Never treat an inaccessible source as zero or invent missing history.
2. Add a collection/checkpoint, preserve old numerical outputs and exact pins. Correct misleading prose with explicit correction records; do not edit prior data silently.
3. Use exact identity or explicitly labelled candidate joins. Keep pricing definitions, market, cadence, source timing and license separated.
4. Run independent verification, deterministic rebuild, legacy tests, and validate historical manifest at its own commit. The root README and docs/status.md are moving documents, not part of a historical snapshot's current-byte validity.
5. Update inventory and registry only when consciously promoting a new checkpoint. New analysis can be added without promoting unvalidated external data. Do not force-push or merge to main automatically.

## CP51–54 evaluation readiness

[Integrated Japanese report](../reports/evaluation_readiness_ja.md). The cumulative verifier and
isolated rebuild include the fixed-task evidence protocol, exact hypothetical power-allocation
scenarios, causal feasibility register, and synthetic forecast contract. CP54's 15 boundary tests
run with the numerical checks. Actual task runs, production forecasts and new causal estimates
remain zero. The prior 546 frozen files are unchanged. The scheduled pilot and final 2027 evaluation
must be completed with real observations; see [execution status](execution_status.json).

The historical GPU input is pinned separately at `research/pinned_inputs/gpu_h100_series_cp23.csv`. Numerical verification and reproduction stage its exact bytes at the legacy path only in a temporary tree. This prevents later live-source regeneration from mutating the research input. The historical manifest checks verify this copy against the CP23 commit. Direct legacy checkpoint commands expect their original paths; use the control plane when working with refreshed data.

CP28 also pins the previously tracked BroadRouter observation CSV and its acquisition manifest, staging both at their historical paths in the temporary tree. This does not verify the underlying archived pages.

CP30 optional source-cache verification includes captured public 500.farm aggregate responses. Offline reproduction reuses frozen weekly/monthly period aggregates; it does not reacquire raw market snapshots.

CP31 optional source-cache verification checks captured SEC HTML and reviewed source-span hashes. Offline reproduction uses the frozen manually reviewed contract-evidence table.

CP32 optional raw checks use nine newly captured SEC filing bodies and two unchanged CP31 captures. Offline reconstruction operates on frozen reviewed evidence and does not reacquire filings.

## Exploratory v1.0 close

CP33 and CP34 are immutable intermediate collection commits; CP35 promotes their frozen inventories together with the final analysis in one research branch update. The final report is the primary entry point. For all-model profiles, join event IDs to CP34 calendar links and unique windows; CP35 common-support summary does not imply independent observations. Stop exploratory acquisition unless a documented CP33 evidence gate or predeclared design can be advanced. No background refresh of the frozen study.

## CP36 extension

The user-requested BTC hashrate extension adds a separately documented design, source receipts and reproducible analysis. It preserves CP35 data and conclusions as a historical snapshot. Hashrate is a Bitcoin network estimate, not a GPU capacity or electricity-use measurement; aligned calendar associations do not identify causal effects. Reproduction reads frozen BTC observations and does not refresh them from the network.

## CP37 retrospective forecast comparison

[Report](../reports/btc_forecast_ja.md). The CP37 design was committed before calculation. Same past-only training and forecast weeks; 52-eligible-week rolling sensitivity. Node.js 22+ required for CP37 `verify --numerical` and `reproduce`; `node data/collection_37/forecast.mjs --check` runs the standalone check. CP37 is a frozen-vintage pseudo-out-of-sample diagnostic, not a point-in-time backtest. CP35/36 are unchanged.

## CP38 facility evidence gate

[Report](../reports/mining_ai_conversion_ja.md) and [evidence collection](../data/collection_38/README.md). Selected primary disclosures separate cessation, construction, contracted and delivered/billable capacity. `python data/collection_38/verify_evidence.py` validates curated files, source mapping and arithmetic, not full original-source bytes. CP38 is included in the control plane; no causal-ready control/outcome panel.

## CP39–43 bounded v2.0 delivery

[Integrated Japanese manuscript](../reports/final_research_v2_0_ja.md) and [dashboard](../data/collection_43/dashboard.html). The registry includes all five new collections; CP39 design is pinned and later collection files are co-published atomically at CP43. `python data/collection_43/build_v2.py --check` and `python data/collection_43/verify_v2.py` use Python 3.12 standard library; integrated numerical and reproduce commands include them. CP41 optional source-cache extraction verifies the original EIA and Mittal bytes separately. Do not treat bounded delivery as causal identification or a verified market-wide index.

## CP44 official provider tariff history

[Report](../reports/bedrock_tariff_versions_ja.md). CP44 uses exact official AWS version files and separate term date and publication time. Run `python data/collection_44/build_bedrock.py --check` and `python data/collection_44/verify_bedrock.py`. Both included in the cumulative research control plane; optional original-file cache checks are separate. CP43 and historical outputs retained. No actual paid tariff or historical real-time-vintage validation.

## CP45–50 prospective foundation

[Integrated report](../reports/prospective_foundation_ja.md) and [operations](../docs/prospective_operations_ja.md). New capability/event-stage audits and actual ad-hoc source/GPU baselines are independently verified. Dataset/inventory promotion includes capture-time code/config hashes; raw external bodies with restricted public redistribution are retained in a private archive. The core and GPU collectors have separate fixed configurations. Current weekly successes and prospective predictions are zero. The weekly task is configured, not a guarantee that future collections succeed.

## CP54a prospective calendar preflight

[Japanese report and reproduction command](preflight_2027/README.md). Supplemental, unpromoted audit of the 52-week calendar and sharp missing-week support bounds. No new observations or forecasts; no change to the active frozen checkpoint. The standalone Node check is wired into the frozen-research CI job.

## CP54b GPU support diagnostic

[Japanese report](gpu_support_2027/README.md). Four actual ad-hoc levels, 154/168 reported stratum-days; adjacent-week proxy comparison gate and boundary tests in CI. This supplemental audit does not promote the frozen registry, add scheduled observations, or enable forecasts. Same reported strata is not a constant-composition index.

## CP54c bounded joint market movement analysis

[Japanese report](joint_market_2027/README.md), [results](joint_market_2027/summary.json), [weekly panel](joint_market_2027/weekly_joint_panel.csv). Historical rank-magnitude diagnostic across token, H100, A100, with release/access groups and BTC movements. Not a price or causal impact index. Frozen CP54 and scheduled pilot unchanged. CI exact regeneration.

[Historical synthesis and closeout](../reports/final_historical_synthesis_ja.md). Separate bounded retrospective completion from the scheduled pilot and future prospective study.

## CP54d token catalogue support

[Japanese report](token_support_2027/README.md). Three exact version snapshots, two fixed catalogue comparisons with scope/context sensitivity. CP46 raw SHA-256 matched; derived replay in CI, optional raw replay. No effective-rate certification, prospective observation or forecast. Frozen CP54 and earlier supplements unchanged.

## CP54e GPU rental-state composition decomposition

[Japanese report](gpu_mix_2027/README.md). 248 historical model-week links, exact symmetric state-price/mix decomposition, fixed-state-weight/Fisher-type sensitivity; separate CP49 12 daily links. No fine-stratum constant-quality index, forecast or causal inference. CI exact replay; prior frozen registry unchanged.

## CP54f event-linked GPU price and mix diagnostics

[Japanese report](event_mix_2027/README.md). 112 H4 common post anchors, 97 equal-length pre/post anchors; all 292 event rows retained with support or exclusion. Group mean signs change after preceding-window comparison; all post windows overlap later registered events. Six generated outputs and CI replay. No causal or predictive claim, prior frozen registry unchanged.

## CP54g prospective support diagnostic

[Japanese report](prospective_support_2027/README.md). All 80 overlapping historical annual windows, two candidate calendars and four actual ad-hoc receipts. Verified private-cache bridge and outcome-link support ledger, no production forecasts. The actual weekly cache acceptance awaits pilot. Existing frozen registry unchanged.

## CP54h forecast error and power sensitivity

[Japanese report](forecast_power_2027/README.md), [results](forecast_power_2027/result.json). Frozen CP36 lag-two retrospective replay, 65 common test weeks, paired-loss HAC and conditional power/MDE sensitivities. No calibrated finite-sample test or production forecast; zero-change benchmark retained, frozen registry unchanged.

## CP54i conditional finite-sample calibration

[Japanese report](forecast_calibration_2027/README.md), [results](forecast_calibration_2027/result.json). Joint calendar block simulation and coefficient-null refit; 51,000 accepted/structural runs. Both nominal and fixed pooled calibration fail the all-scenario criterion. No production forecast, frozen registry unchanged.

## CP54j robust forecast evaluation candidates

[Japanese report](forecast_robust_2027/README.md), [results](forecast_robust_2027/result.json). Nine contrasts with zero benchmark, envelope calibration and eight conditional stress environments, token hurdle diagnostics. 24-cell simulation gate passes only conditionally; power/real evaluation remain unresolved. Frozen registry and production stop unchanged.

## CP56 nonempty pilot rehearsal

[Japanese report and offline check](pilot_rehearsal_2027/README.md). The unchanged collectors, bridge and support audit are exercised with explicitly synthetic nonempty private stores, mixed failures and corrupted bytes. No new observations, forecasts or frozen registry changes. CI runs the rehearsal; actual archive restoration and first scheduled capture still need real evidence.

## CP57 actual private archive restoration

[Report](private_archive_2027/README.md), [actual baseline result](private_archive_2027/baseline_result.json). Verified the original private ZIP and all 28 payload hashes, restored and round-tripped 16 core/GPU files, replayed the four real ad-hoc receipts with pinned capture-time verifiers. New byte-transport utility and synthetic round-trip CI; no private raw data published, no scheduled success or production forecast.

## CP58 weekly operations

[Current-code real archive replay and weekly staging](weekly_operations_2027/README.md). Current GPU and core verifiers pass on the four actual ad-hoc receipts; a single-attempt coordinator stages and checks cumulative archives. The first scheduled capture and private-service round trip remain future evidence. No frozen-input or forecast gate change.

## CP59 publication closeout

[Release scope and handoff](../docs/checkpoints/59-release-closeout.md). The scientific edition stays CP55; CP58 operational rehearsal CI passed. This is the public retrospective stopping point; future observations are separate evidence. No frozen data or analysis outputs changed.

## CP60 external measurement bridge

[External dataset and quality-support diagnostic](measurement_bridge_2027/README.md): actual pinned external archive replay, same-calendar comparisons, independent matched-endpoint chains and nine quality-fit sensitivities. No new causal effect or prospective forecast. CP55 numerical artifacts remain frozen.

## CP61–65 supplementary measurement and identification

- [CP61 — Catalogue turnover, matched price changes and quality support](measurement_decomposition_2027/README.md): 価格構成・品質支持の分解.
- [CP62 — Release observation coverage and initial versus subsequent tariffs](release_observation_2027/README.md): 公開付近の料金と観測開始の分離.
- [CP63 — Monthly GPU state and timing/coverage sensitivity](market_transmission_2027/README.md): GPU市場への伝播・時間差.
- [CP64 — Conditional demand/supply identification](structural_identification_2027/README.md): 需給構造の条件付き識別.
- [CP65 — Output-token task proxies and rental-only thresholds](inference_cost_bridge_2027/README.md): タスク費用の単位とレンタル閾値.

CP60–65 are supplemental rather than frozen-registry promotions. CP61/62 use the pinned external archive; CP63/64 use checked-in derived panels; CP65 adds a unit audit and conditional rental-only throughput threshold, not actual inference cost or GPU performance. Preserve CP55 figures and the scheduled observation plan. All results and replays are scoped to the documented fixed inputs.

## CP66 measured-throughput cost bridge

[CP66 — third-party throughput and conditional rental costs](benchmark_cost_bridge_2027/README.md). Fixed public source receipts, 24 paired hardware cells, 15 engine/load cells with first-run comparison, nine additional workload cells, named tariff and duty-cycle sensitivity. No new GPU inference, quality or invoice measurements; no new causal effects or prospective forecasts. CP55 figures remain frozen.

## CP67 joint latency bounds and conditional costs

[CP67 — finite-sample joint compliance and SLO-constrained cost optimization](slo_cost_frontier_2027/README.md). Two comparable source runs across 14 configurations, 1,488 cost scenarios, 384 group optimization cells, finite startup-amortization thresholds. Separate precision groups; no queueing assumptions, new GPU inference, actual bills or future SLO guarantees. CP55 figures remain frozen.

## CP68 stochastic queue-cost sensitivity

[CP68 — two synthetic service disciplines and stochastic arrival patterns](queue_cost_model_2027/README.md). CP67 capacity anchors; 480 scenarios, 3,840 replicates, 96 hashed arrival traces, disjoint tuning and held-out seeds; 50 selections and 46 held-out passes in 96 cells. Closed-loop anchors do not validate the hypothetical open-loop models. No real demand, GPU inference, actual billed cost, or future SLO guarantee. Frozen CP55 and prospective gates unchanged.

## CP69 final supplemental closeout

[Integrated report and stop condition](../docs/checkpoints/69-final-supplement-closeout.md) · [Fleet cost and overflow sensitivity](fleet_cost_closeout_2027/README.md). 360 synthetic scenarios, 2,880 replicates, 1,440 selection cells, two exact replays and independent arithmetic/reference checks. No observed production autoscaling or API SLO. CP60–69 complete the bounded supplemental package, CP55 remains frozen, and the existing prospective plan remains separate. Further empirical claims require new evidence.
