# Reproducing the public research package

この手順は、保存済みデータから図表と研究結果を再現するためのものです。新規の価格取得や将来の予測発行は行いません。

## 1. Select the research version

The complete public research package is available on the default `main` branch after [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1) was merged. The merge retains the original checkpoint commits needed for historical verification. Select the exact commit of the result you intend to reproduce; the legacy refresh pipeline and frozen research remain separate verification scopes within the same repository.

Use a full clone, then record the checked-out commit:

```sh
git clone https://github.com/Unjuno/ai-compute-economics.git
cd ai-compute-economics
git rev-parse HEAD
```

For a citation or an exact replication, use the full commit identifier of the version being cited. Historical verification requires the pinned checkpoint commits to be ancestors of the checked-out commit. A shallow clone or an exported ZIP is insufficient for `--historical`. If a clone is shallow, obtain its history with `git fetch --unshallow` before that check.

## 2. Prepare the runtime

Use **Python 3.12** and **Node.js 22** to match the CI environments. The pinned analysis stack is in [requirements-analysis.txt](../requirements-analysis.txt), including Matplotlib 3.10.8 and NumPy 2.3.5.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python --version
node --version
```

Dependency installation and the initial clone require network access. Once the repository, history, and dependencies are present, the documented analysis checks use checked-in inputs offline. No API key, GPU, model inference service, or browser session is required.

Plots use Matplotlib's noninteractive Agg backend, fixed style/fonts and saved numerical inputs. Numerical work uses CPU binary64. Use the pinned Python packages for figure reproduction; other package or font versions can change rendering bytes without changing the underlying numbers. The figure exports include their source tables so readers can separate numerical agreement from rendering agreement.

## 3. Rebuild the four public figures

Run from the repository root:

```sh
python -m publication.build --check
python -m publication.verify
```

This is the fast path for the publication view: it checks pinned inputs, reconstructs the plotted tables and figures, and compares the checked-in outputs. It does not rerun every historical study or turn the synthetic results into real market observations.
The independent publication verifier checks the plotted data, source references and figure/report links separately from the builder.

For an intentional update after reviewing the input and transformation changes:

```sh
python -m publication.build --write
git diff -- docs/figures publication
```

The visual outputs are in [docs/figures](figures); the plotted values are in [publication/tables](../publication/tables). SVG provides a scalable figure; PNG provides an immediately viewable GitHub preview. The figures preserve missing dates, source-regime boundaries, units and applicable support conditions.

## 4. Verify the registered frozen research

```sh
python -m src.research status
python -m src.research verify
python -m src.research verify --historical
python -m src.research verify --numerical
python -m src.research reproduce
```

The historical check verifies original collection bytes at their checkpoint commits, including documented staging of legacy paths. The numerical check and isolated reproduction cover the registered frozen collections through CP54. `reproduce` creates a temporary working tree and compares regenerated outputs; it does not refresh source data or overwrite the frozen inputs.

The root README and generated legacy status are moving documents. The frozen-input inventory and the explicit historical pins determine which original bytes are being verified. See [research/README.md](../research/README.md) and [research/registry.json](../research/registry.json).

## 5. Verify the supplemental analyses

CP54a–l are supplemental to the registered frozen collections. Their commands are explicit in [the CI workflow](../.github/workflows/ci.yml); the Python numerical command above alone does not cover all of them.

```sh
node research/preflight_2027/calendar_audit.mjs --check
node research/gpu_support_2027/support_audit.mjs --check
node research/joint_market_2027/analyze.mjs --check
node research/token_support_2027/audit.mjs --check
node research/gpu_mix_2027/analyze.mjs --check
node research/event_mix_2027/analyze.mjs --check
node research/prospective_support_2027/audit.mjs --check
node research/forecast_power_2027/analyze.mjs --check
node research/forecast_calibration_2027/analyze.mjs --check
node research/forecast_calibration_2027/verify.mjs
node research/forecast_robust_2027/analyze.mjs --check
node research/forecast_robust_2027/verify.mjs
node research/forecast_claim_2027/analyze.mjs --check
node research/forecast_claim_2027/verify.mjs
node research/forecast_refit_2027/analyze.mjs --check
node research/forecast_refit_2027/verify.mjs
```

The forecast simulations use fixed integer RNG seeds and sample counts. Their independent verifiers check stored arithmetic, support, dense HAC calculations and selected refits without importing the corresponding analyzer. Selected-path verification is not a second independent implementation of every simulated path.

A `PASS` from these commands establishes the stated computational checks. The scientific conclusions and their limits remain in the reports. In particular, conditional simulation gates do not certify a real-market forecasting advantage or a general error-control theorem.

## 6. Verify the separate legacy pipeline

The original v0.3 dataset/report pipeline is retained and checked separately:

```sh
python -m src.pipeline validate
python -m verification.reproduce
python -m unittest discover -s tests -v
python -m src.pipeline status
python -m analysis.full
python -m analysis.report
python -m analysis.render
git diff --exit-code -- analysis/full_results reports docs/status.md
```

The legacy report writer generates `reports/analysis_ja.md` and `reports/analysis_en.md`; it does not rewrite the public root README. Legacy refresh commands such as `src.pipeline collect` acquire new data and are outside offline reproduction. Run any deliberate refresh in an isolated checkout and review its provenance and its relationship to the frozen inventory.

## 7. Original-source checks and data rights

Public-figure reconstruction needs only the committed derived inputs. It does **not** require private source archives.

Optional raw-source audits use separately preserved caches. Only if such a cache is already available, run:

```sh
python -m src.research verify --numerical --cache-root /absolute/path/to/your/source-cache
```

A missing cache is not an observed zero, and an offline derived-data check is not proof that every original provider page was independently reread. Some optional archive checks have additional dependencies, such as PyArrow 20.0.0; follow the corresponding collection's instructions rather than adding them to the standard figure path.

[LICENSE](../LICENSE) covers original project software. Third-party source data retain their own terms:

| Source family | Documented reuse condition | Evidence |
|---|---|---|
| Coin Metrics Community BTC data and adaptations | CC BY-NC 4.0; retain attribution and noncommercial conditions | [CP36 NOTICE](../data/collection_36/NOTICE.md) |
| GPU Economy compilation | CC BY 4.0, with GPU Economy/SkyPilot/provider attribution | [Source notes](sources.md) |
| BroadRouter/BroadNet compilation | CC BY 4.0 for the compilation; provider text and trademarks retain their own rights | [Source notes](sources.md) |
| LiteLLM catalogue snapshots | Preserve the captured upstream MIT notice; provider rights are separate | [Source notes](sources.md) |
| Other collections and source excerpts | Follow the collection's manifest and notices | [Dataset register](../research/datasets.csv) |

The repository's software license does not grant blanket MIT rights over all data or figures. A figure carrying BTC-derived results retains the relevant source conditions; inspect the figure's provenance before reuse.

## 8. Operational preflight and closeout

For the separate synthetic operational checks (no live collection or private cache required):

```sh
python -m research.pilot_rehearsal_2027.rehearse
python -m research.private_archive_2027.selftest
python -m research.weekly_operations_2027.selftest
```

See [CP59 release scope](checkpoints/59-release-closeout.md). Public figures and scientific results remain the CP55 fixed edition. Operational verification does not establish future observation success.

## 9. Completion and CI evidence

The publication package completes presentation and reproducibility of the bounded retrospective research. The scheduled pilot, pre-issued real forecasts, strict prospective price support and 2027 outcome evaluation remain future evidence requirements. See [the retrospective completion record](../research/forecast_completion_2027.json).

For the exact commit being reviewed, require all jobs defined by [ci.yml](../.github/workflows/ci.yml) to finish successfully. The existing `reproduce` job checks legacy outputs; `frozen-research` verifies the frozen history and supplemental analyses. The public figure gate adds the publication rebuild and checks. An old commit's green CI result does not establish that a later commit passed.

The final publication report records observed checks. A different local environment may reveal a rendering difference; compare the exported numeric table and the recorded runtime before treating it as a changed scientific result.

## 10. CP60 external measurement audit

`python -m research.measurement_bridge_2027.verify` checks the saved aggregate and project pins offline. Optional raw replay uses the exact public external ZIP and DuckDB 1.4.4; see [CP60](../research/measurement_bridge_2027/README.md). It is a separate supplemental study, not a new CP55 figure input.

## 11. CP61–65 supplements

Follow the pinned input and replay instructions in the [supplemental index](../research/README.md). The CI now includes CP62's saved-result verifier (with CP61 arithmetic comparison), complete CP63/64 checked-in-data replay and their independent verifiers, and CP65 saved-result arithmetic plus GPU-level checks. The external raw ZIP replays for CP61/62/65 require the public pinned archive and DuckDB 1.4.4 and remain separate, offline after acquisition. No CI job runs new live market collection or inference hardware benchmarks.

## 12. CP66 benchmark cost bridge

`python -m research.benchmark_cost_bridge_2027.verify --gpu data/collection_30/market_periods.csv.gz` verifies saved scenario arithmetic and GPU input pins in CI. [CP66](../research/benchmark_cost_bridge_2027/README.md) describes full offline replay using six revision-pinned external source files and the CP60 archive with DuckDB 1.4.4. CI does not download external benchmarks, run GPU inference, or verify actual billed costs.

## 13. CP67 joint latency and cost frontier

`python -m research.slo_cost_frontier_2027.verify` verifies all saved arithmetic, the CP66 result pin, count bounds, optimization and startup thresholds. [CP67](../research/slo_cost_frontier_2027/README.md) documents full offline replay from six pinned Winder files. No new network or GPU activity in CI.

## 14. CP68 stochastic queue model

`python -m research.queue_cost_model_2027.verify` verifies the pinned CP67 input, compressed full-result hash, saved support, every selection, regenerated arrival hashes and 96 explicit queue reference replays. See [CP68](../research/queue_cost_model_2027/README.md) for the complete offline analyzer and byte-identical raw JSON comparison. No external requests, GPU execution or billed service required. Python 3.12 standard library.

## 15. CP69 final fleet-cost sensitivity and supplement closeout

`python -m research.fleet_cost_closeout_2027.verify` checks CP68 pins, compressed full-output hash, trace regeneration, all 2,880 run and 1,440 selection records, 384 single-GPU CP68 links and 32 explicit-work reference replays. See [CP69](../research/fleet_cost_closeout_2027/README.md) for full deterministic offline replay. [Final integrated report](checkpoints/69-final-supplement-closeout.md) defines the scope and stopping point. No new market requests, GPU inference or API requests in CI. CP55 public figures remain unchanged.
