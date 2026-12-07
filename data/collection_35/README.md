# CP35 — exploratory research v1.0, final common-support comparison

This is the final bounded exploratory research checkpoint, not certification of a causal model or full market price census. Frozen price dates end 2026-11-29; candidate/source research cutoff 2026-12-06 JST with limited CP33 source recheck 2026-12-07. Prior collections are preserved. See [final Japanese report](../../reports/final_research_v1_0_ja.md).

## Common-support design

Take CP34's unique weekly calendar windows, requiring all three token series (matched raw, scope/fix/timing sensitivity, dynamic basket), and both H100/A100 500.farm rented offer proxy, total observed count and mean daily rental-state share. No extrapolation or substitution for missing levels. Select one complete source-instance regime per GPU within each window, retain the regime labels. Pool descriptive *window summaries* across regimes only; do not splice levels. CP34 has per-regime summaries. Same anchors do not imply synchronous prices or independent observations. H=0 includes event week, H=1/2/4 ends one/two/four weeks after it, all compared against prior week end. Five-link horizon H=4. Compare the equal-length preceding interval only when every source has complete support. Use ±1 day shifts and broad/core definitions; these do not certify event timing.

475 joint windows; 120 summaries. At H=4 broad, date shift 0: 112 unique anchor weeks, 94 classified open-only/closed-only/mixed. All 112 have later registered events and no isolated organization/day window, including 15 with no registered anchor event. "Only" excludes the opposite main role, not all auxiliary events. At H=1 only 7 main-role windows have one registered organization/day over the whole window (4 open-only, 3 closed-only); at H=2 only 1; H=0 has 31 but includes same-week price observation. These are not evidence of causal isolation. At H=1 one entire window has no registered events, but it is not an untreated counterfactual. Even a single registered org/day can include several lifecycle records, shared shocks, or unrecorded events.

Five-link medians on common support (ordinary % for price/count, percentage points for share):

| Anchor group | weeks | Token raw | Token scope/fix/timing | H100 offer | A100 offer | H100 observed stock | H100 rental-state share pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| open-only | 24 | -0.0965 | -0.0540 | -2.6997 | +1.0341 | +18.2515 | -1.4457 |
| closed-candidate-only | 27 | -0.1120 | -0.0267 | -1.0483 | +3.5754 | -6.3570 | +8.3138 |
| mixed | 43 | -0.4180 | -0.0373 | -1.9643 | -0.5625 | +2.1401 | +1.1778 |
| no registered anchor | 15 | -0.0546 | -0.0373 | -3.1194 | -0.3724 | +25.5909 | -1.3156 |
| other registered | 3 | -0.6961 | -0.6961 | +2.7209 | +4.0021 | -4.2821 | +2.7659 |

Across six H=4 date/definition variants, difference of open-only vs closed-only medians is -0.0058 to +0.3053 pp for raw token, -0.0515 to +0.0084 for sensitivity token; -1.7293 to -1.1085 for H100 and -5.6763 to -1.7391 for A100. The negative GPU *median contrasts* in this limited sensitivity set do not establish robustness to alternate estimands, source populations or periods (CP30 regression/era sensitivities change sign). No p-values, causal confidence intervals, elasticity or attributable model influence. The source correction masks are not an actual market price reconstruction.

## Reproduction and closing gate

Python 3.12 stdlib:
```sh
python3 data/collection_35/build_final_comparison.py
python3 data/collection_35/verify_final_comparison.py
```
Independent verification compares every joint window and all 120 summaries to CP34 and checks exact common support. CP33/34 and CP23–32 are also registered in cumulative research verification. Final report identifies measurements, descriptive associations, accounting identities and unidentified quantities separately. Stop exploratory work at v1.0; resume only when new evidence or a predeclared testable design addresses a remaining gate in CP33. There is no background acquisition or promise of a future causal estimate.
