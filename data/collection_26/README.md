# Collection 26 — first-parent history across all study cadences

Parent CP25 5225f06. Completes propagation of the pinned upstream main first-parent reconstruction into the existing month-end, Friday/TPI, GPU/event and monthly quality diagnostic comparisons. Original CP23–25 results retained. No provider tariff-effective history, observed historical ref state, source splicing or causal effect inferred.

## Acquisition and consistency

The same upstream main head and 20,546-row graph from CP25 are reused without advancing the study cutoffs. 30 month-end and 29 Friday cutoffs (same CP23 date labels) reacquired with CP05 exact normalization and license checks. Month-end: 42,723 normalized model/date rows, 5,961 lossless runs; Friday: 76,807 rows, 5,638 runs. Combined with CP25 Sunday: 190 date/cadence records, 185 distinct cutoffs, 179 distinct pinned source commits and 296,987 expanded model/date/cadence rows. Not independent observations; same cutoff/commit gives the same normalized hash. Raw bytes and full graph remain in the CP25 cache.

Month-end legacy vs first-parent differs on 3/30 dates (5 legacy-only keys, 16 first-parent-only, one changed common key across those date observations). Friday differs on 13/29 dates (413 legacy-only, 37 first-parent-only, 87 common key differences). Sunday remains CP25's 14/131 changed dates. Different SHA alone is not price difference. The data use committer time on the currently pinned graph, not evidence of historical ref/push, deployment or actual tariff-effective date.

## Recalculation

416 rows across the two histories and 5 monthly/2 Friday mix scenarios, same CP23 matched-key, provider-balanced and all-basket formulas. All legacy endpoints and matched counts reconcile. The dynamic/provider components are exactly additive on each log change. At 75% input, monthly matched provider index: 68.906738 legacy versus 68.896338 first-parent (2024-06-30=100); dynamic provider 75.873978 for both. At 70% input, Friday matched provider index: 90.898879 versus 90.027833 (2026-05-15=100); dynamic provider 88.582752 versus 88.599515. Do not concatenate these chains or treat their cumulative changes as same-period comparisons to the Sunday chain.

Keep all 595 original GPU source-period rows and add first-parent token columns. Recompute the same 1,391 CP23 baseline outside-event-period windows (978 weekly, 413 monthly) and 5,564 window/specification records across broad/core/±1 day. 784 nonempty group summaries; empty groups omitted, not recorded as zero. Source timing and GPU levels unchanged. Compare matched and dynamic first-parent token results against legacy and combined 120-key neutralization for Sunday only; monthly neutralization not imputed. For weekly baseline windows, 312 matched and 310 dynamic returns differ at absolute tolerance 1e-8 percentage points; 78 and 49 respectively reverse nonzero sign at that tolerance. Monthly 53 and 80 differ, no nonzero sign reversals at that tolerance. Windows overlap and duplicate token returns across sources; these are diagnostic counts, NOT independent observations or market shocks.

H100 reconstructed, same 81 broad open/closed/mixed start windows ending four weeks after event week:

| Start group | n | GPU median | legacy matched | first-parent matched | legacy dynamic | first-parent dynamic | first-parent combined neutralized matched |
|---|---:|---:|---:|---:|---:|---:|---:|
| open-only class | 15 | 0.0% | -0.0810% | -0.1229% | -0.3559% | -0.3559% | -0.0617% |
| closed-candidate-only class | 25 | 0.0% | -0.0808% | -0.0976% | +0.9530% | -1.9385% | 0.0000% |
| mixed | 41 | 0.0% | -0.3922% | -0.4180% | -0.5797% | +0.1276% | -0.0649% |

All 81 have later registered events. Class names exclude the other main weight class only; other lifecycle events may coexist. A sign reversal from history selection proves sensitivity of the descriptive result, not the direction of a real causal effect. The CP25 neutralization does not fix true historical prices.

## External sources

External TPI: 29 common Friday labels, 28 adjacent log changes at input mix 70%. Same CP22 source cache (hash checked); no raw external data redistributed. Matched-provider Pearson correlation with TPI changes from -0.0203 to -0.0351; dynamic equal-key correlation changes +0.4357 to +0.4760. These are descriptive correlations, not evidence of causal linkage, historical validation or synchrony. TPI historical basket and record corrections unresolved. Eight aggregate comparison records; the legacy values reproduce CP23. The three CP23 official tariff pairs (o3, GPT-5.6 Luna/Terra) all still match exact provider/key and before/after prices within original weekly interval. Not complete market price evidence.

Monthly quality diagnostic: 165 calendar-month GPU rows retain the original external hedonic estimate, original legacy LiteLLM values and GPU data; two first-parent LiteLLM columns added rebased to Jan 2025. No external quality estimate re-fitted or recast as first-parent-derived. There are still zero strict event-month quality price observations in CP23 crosswalk. No task cost or market quality-adjusted causal claim.

## Reproduction and validation

```sh
# source acquisition needs CP25 cache; optional LO HI chunks for missing snapshots
python3 data/collection_26/collect_other_cadences.py /workspace/ai-compute-collection/upstream_first_parent_cache
python3 data/collection_26/integrate_cadences.py
python3 data/collection_26/compare_tpi.py /workspace/ai-compute-collection/token_final_probe_20261206
python3 data/collection_26/verify_cadence_integration.py --cache-root /workspace/ai-compute-collection
```

All main build/verification uses stdlib; optional cache verifies full graph/raw/license and eight TPI aggregate results. Offline build does not require external source cache; committed derived TPI diagnostic remains separate. Independent verification checks 59 source snapshots and cutoff inequalities, same-cutoff equality across all cadences, 416 indices, all 1,391 windows, 5,564 scenario groupings and medians, all 595 source rows, 165 quality joins and 3 official tariff pairs. Use research control plane for cumulative validation. No actual tariff history, complete correction audit, quantity or causal identification provided. All source receipts and numerical outputs checksummed in manifests.
