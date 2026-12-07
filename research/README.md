# Research control plane

This directory is the stable entry point for the append-only research branch. Do not confuse the legacy refresh pipeline (`src.pipeline`, `analysis.full`, generated `docs/status.md`) with the fixed historical study.

- [Dataset register](datasets.csv): path, grain, period, units, usage status, provenance and limitations.
- `registry.json`: historical checkpoint commit pins, active checkpoint, and hash of the frozen-file inventory.
- `frozen_inventory.csv`: exact SHA-256/size of each frozen collection file and additional legacy dependency. Root README and generated status reports are not frozen research input.
- [Research status and next work](../docs/research_status.md): maintained narrative, separate from the legacy generated table.
- [Final exploratory v1.0 report](../reports/final_research_v1_0_ja.md).

## One command interface

Python 3.11+ for metadata/hash checks; NumPy 2.2.6 for CP24/25 numerical verification. PyArrow 20.0.0 only for the optional external quality archive check. Pin tested Python 3.12/CPU environment if requiring byte-identical regeneration. No network or credentials in offline mode.

```sh
python -m src.research status
python -m src.research verify
python -m src.research verify --historical  # full git history required
python -m src.research verify --numerical   # CP23–35 independent verification, NumPy
python -m src.research reproduce            # temporary directory, no source mutation
# Optional locally cached primary bytes:
python -m src.research verify --numerical --cache-root /workspace/ai-compute-collection
```

The reproduce command rebuilds CP23 decomposition/timing, CP24 lag diagnostics, CP25 history comparison, CP26 cross-cadence integration CP27 provider sensitivity and CP28 archive reconciliation and timing sensitivity, CP29 comparability diagnostics CP30 GPU market quantity/price analysis CP31 contract-rate context CP32 recognized revenue/capacity yield and CP33–35 final event/source/common-support comparisons in an isolated temporary copy, and compares recorded hashes. It does not regenerate external TPI, quality-source or first-parent acquisition or selected source-fix audit; use their documented commands and preserved cache for that. The upstream correction sensitivity file is a fixed input unless the optional raw source audit is rerun. A failure stops the workflow; never silently replace the active snapshot. Existing v0.3 validation remains separate.

## Change policy

1. Acquire external bytes with explicit license, source URL, capture interval, hash and failure receipt. Never treat an inaccessible source as zero or invent missing history.
2. Add a collection/checkpoint, preserve old numerical outputs and exact pins. Correct misleading prose with explicit correction records; do not edit prior data silently.
3. Use exact identity or explicitly labelled candidate joins. Keep pricing definitions, market, cadence, source timing and license separated.
4. Run independent verification, deterministic rebuild, legacy tests, and validate historical manifest at its own commit. The root README and docs/status.md are moving documents, not part of a historical snapshot's current-byte validity.
5. Update inventory and registry only when consciously promoting a new checkpoint. New analysis can be added without promoting unvalidated external data. Do not force-push or merge to main automatically.

The historical GPU input is pinned separately at `research/pinned_inputs/gpu_h100_series_cp23.csv`. Numerical verification and reproduction stage its exact bytes at the legacy path only in a temporary tree. This prevents later live-source regeneration from mutating the research input. The historical manifest checks verify this copy against the CP23 commit. Direct legacy checkpoint commands expect their original paths; use the control plane when working with refreshed data.

CP28 also pins the previously tracked BroadRouter observation CSV and its acquisition manifest, staging both at their historical paths in the temporary tree. This does not verify the underlying archived pages.

CP30 optional source-cache verification includes captured public 500.farm aggregate responses. Offline reproduction reuses frozen weekly/monthly period aggregates; it does not reacquire raw market snapshots.

CP31 optional source-cache verification checks captured SEC HTML and reviewed source-span hashes. Offline reproduction uses the frozen manually reviewed contract-evidence table.

CP32 optional raw checks use nine newly captured SEC filing bodies and two unchanged CP31 captures. Offline reconstruction operates on frozen reviewed evidence and does not reacquire filings.

## Exploratory v1.0 close

CP33 and CP34 are immutable intermediate collection commits; CP35 promotes their frozen inventories together with the final analysis in one research branch update. The final report is the primary entry point. For all-model profiles, join event IDs to CP34 calendar links and unique windows; CP35 common-support summary does not imply independent observations. Stop exploratory acquisition unless a documented CP33 evidence gate or predeclared design can be advanced. No background refresh of the frozen study.
