# Collection 17 — joint GPU/token price reaction windows

Frozen Collection 14 prices and register plus Collection 16's 20 added records. 106 open-weight/model-release-index events, 30 API/hosted events, one availability-by-date record excluded. Two open records precede weekly data; 104 inside the 131-week catalogue interval occupy 77 weeks. This is a purposive, incomplete event inventory, not an independent event sample.

## Design and interpretation

- GPU Economy direct and reconstructed H100 indices remain separate. GetDeploying on-demand provider-median quotes for A100, H100, H200, B200 and MI300X use only weeks with at least three providers; exclude the latest potentially incomplete week. These USD/GPU-hour levels may change with provider composition. Mittal H100 SXM matched indices are separated by four market segments. No series splicing, no fill or assumed equivalence.
- Joint complete windows require the same calendar endpoints and every intervening observation for both the GPU series and the LiteLLM index. Weekly baseline is the preceding Sunday; event-week close and 1/2/4 weeks after it span 1/2/3/5 weekly price changes. Monthly baseline is event-month start, endpoint 1/2/3 months later, with token catalogue month-end relabeled next month start. GPU quote times may not be exactly synchronous. Event-week prices may include days before release.
- Fixed 75% input share is the inherited primary scenario; test 0/50/100%, all event dates shifted minus/plus one day, and five explicitly documented alternate release/announcement dates. These are sensitivity specifications, not confidence intervals. For each series/group/horizon report counts, median returns, paired directions, later event overlaps, equal-length prior-period availability, and median log-return post-minus-pre on the pre-complete subset. A zero return is distinguished from absent data; 0.5% near-zero threshold is an additional sign sensitivity.
- All-open-start includes mixed open/API weeks. Open-only, API/hosted-only and mixed starts are separate. A no-registered-full-post-window reference excludes every registered event from the start through the endpoint (exclusive endpoint month for monthly data). This is NOT a verified event-free counterfactual. Report descriptive contrasts only when both groups have at least ten complete windows; ten is a reporting guard, not a power calculation. Overlap, time trends, price-source definitions, unregistered events and availability ambiguity prevent causal interpretation.

## Variables and units

| Variable | Meaning | Unit | Domain/type |
|---|---|---|---|
| G, T | GPU price level/index and token catalogue index | USD/GPU-hour or index points, respectively; financial units non-SI | positive scalar within each source/segment |
| a, b | complete baseline and target dates | calendar date | ordered labels |
| c | prior baseline with equal interval count | calendar date | c < a < b |
| R | 100*(P[b]/P[a]-1), P is either G or T | percent (dimensionless) | real scalar |
| D | 100*(ln(P[b]/P[a])-ln(P[a]/P[c])) | log percentage points (dimensionless) | real scalar, missing unless prior interval complete |
| alpha | input token share | dimensionless | 0, 0.5, 0.75, 1 |
| n | distinct calendar windows per group | count | nonnegative integer; not independent draws |

Unit check: all ratios divide same-source prices/indices, hence are dimensionless and positive; logarithms are defined. Example: 100 to 105 is 5%; if previous 100 to 100, D = 100 ln(1.05) ≈ 4.879 log points, not 5 percentage points.

## Frozen baseline findings

H100 reconstruction / 75% input / reported dates: 56 complete open-start 5-week windows; 54 have another registered event later in window, only 2 open-only windows without subsequent registered events. Median GPU 0%, token -0.3865%; directions both up 6, down 13, opposite 11, at least one flat 26. Direct H100 has 2 complete windows only. There are zero no-registered-full-post-window observations at this horizon for any of the seven GPU sources. No five-week reference contrast is estimable, regardless of median values. Prior-period-adjusted descriptive differences are not abnormal causal returns. See summary for all seven specifications and monthly segment comparisons.

## Reproduction and limits

Run `python3 data/collection_17/analyze_joint_reactions.py` then `python3 data/collection_17/verify_joint_reactions.py`. Standard library only. Computed 11,949 complete window rows across seven specifications; saved all baseline rows and every scenario summary/contrast, not redundant scenario-level rows (regenerate deterministically). The verifier independently recomputes all baseline endpoints and prior-period differences, source hashes, counts, baseline summary medians, and guard checks. Scenario summaries are deterministic rebuilds; not separately source-verified beyond the baseline and internal consistency checks.

Collection gaps: 125/890 candidates lack direct retrieval or targeted online review; many retrieved dates remain unverified. External TPI starts May 2026 and is not merged. No p-values, confidence intervals, ranking of causal influence, or claim of model-induced price decreases. The next identification task is provider/model-specific exposure and quality/entry/exit controls.
