# CP67 — Empirical joint-latency bounds and conditional rental-cost optimization

2026-12-10 JST. Exploratory supplement to CP66. Fixed published Winder.AI summaries from 2026-09-25, and fixed July named API tariffs and H100 price proxies. No new GPU inference, live API requests, causal effects, queueing inference, or invoices. Prior CP55 figures and scientific inputs remain unchanged.

## 1. Scope and source

One H100 SXM 80GB HBM3, source-reported CUDA 13.0/driver 580.126.09, Xeon Platinum 8480+, model Llama 3.1 8B Instruct. 200 measured requests per cell, 20 warmup excluded from wall-clock measurement; 256 reported output tokens/request, average prompt 917.2 except Ollama 951.2. No source clock measurement. Five engines: FP16 vLLM 0.30.0, SGLang 0.5.20, TensorRT-LLM 1.2.1; Q8_0 GGUF llama.cpp b11179 and Ollama 0.34.4. Concurrency 1/10/50, not a constant physical batch size. 15 paired cells, 14 retained as comparable repeats. TensorRT-LLM concurrency 50 changed CUDA graph configuration and is excluded from the paired optimization. FP16 and Q8_0 analyzed separately, not quality-equivalent.

[Source repository](https://github.com/winderai/llm-inference-benchmark/tree/6f181fd8a8833158c7c5322b4b6d9340c8bc8774), fixed revision 6f181fd8a8833158c7c5322b4b6d9340c8bc8774. Six files verified by Git blob and recorded SHA-256: results/h100.json, results/h100-run1.json, measurement.py, load.py, main.py, engines.py. Source code inspected, not executed. The source implements nearest-rank percentiles, rounded to 0.1 ms. Raw per-request paired latency not available from these summaries. In particular, ITL p50 is not a tail request-level service guarantee. CP66 result blob 439e84588781e99fc278aff361684000a50ce0aa fixes all 10 named July tariffs and three scenario prices ($2.6212560305, $2.6573629558, $3.49/GPU-hour). Tariffs are not contemporaneous September API rates.

## 2. Partial identification of joint compliance

| Symbol | Meaning | Unit / type / domain |
|---|---|---|
| N | measured completed requests | count, positive integer =200 |
| X,Y | per-request time to first token and total completion duration | ms (1 ms=0.001 s), nonnegative real scalar |
| x,y | limits on X,Y | ms, positive real scalar |
| k | nearest-rank order statistic | count, integer 1..N |
| a_L,a_U,b_L,b_U | bounds on marginal compliant counts | counts, integers in [0,N] |
| L,U | lower/upper joint compliant count | counts, integers in [0,N] |
| g | rental hourly rate | USD/GPU-hour, positive scalar, currency non-SI |
| t,s | measured warm-window and startup times | seconds, positive scalars |
| f | assumed fraction of paid non-startup time at measured workload | dimensionless, real in (0,1] |
| K | number of identical measured windows per startup | positive integer, or infinite-window limit |
| C | rental-only cost per jointly compliant request | USD/request, positive scalar |
| A | named API scenario price of an average-length compliant request | USD/request, positive scalar |

For percentile fraction p, k=ceil(p*N). If the rounded quantile plus 0.05 ms is at most the limit, the unrounded kth observation is no larger than the limit, and at least k requests pass. If rounded quantile minus 0.05 ms is greater than the limit, the kth observation exceeds it, and at most k-1 pass. Otherwise the quantile supplies no definite constraint. Intersect constraints from p50 and p99; the bounds are conservative under rounding. For the two pass sets A_x,A_y, inclusion-exclusion gives |A_x intersection A_y|=|A_x|+|A_y|-|A_x union A_y|. The union is no greater than N. Also the intersection is no greater than either marginal size and cannot be negative. Thus L=max(0,a_L+b_L-N), U=min(a_U,b_U). With both p99 within their limits and N=200, each lower marginal is 198 and the joint lower count is 196 (98%), not 198 (99%). No independence or paired latency assumed; the bounds need not be sharp after imposing further information such as X<=Y. They concern recorded requests only, not a future population or prediction interval.

Four illustrative limits (TTFT ms, total duration ms): strict (100,2000), interactive (300,2500), relaxed (1500,4000), batch-like (3000,6000). Require L>=196 in both comparable recorded runs. These thresholds were chosen for this exploratory analysis, not preregistered SLOs or market requirements.

## 3. Joint-compliance scenario economics

Assume repeated identical measured warm windows with paid time t/f per window, and one startup of s seconds for K windows; total rental cost allocated per measured window is B=g*(t/f+s/K)/3600. At infinite K omit s/K. With joint count in [L,U] and L>0, C in [B/U,B/L]. Units: USD/hour times seconds divided by 3600 s/hour yields USD; divide by request count for USD/request. Across both recorded repetitions take max of the respective lower bounds and max of the respective upper bounds as bounds on worst-repeat cost. Do not interpret this as a sampling confidence interval or expected operational cost. Warmup time, orchestration, storage, network, energy beyond rental price, actual billing and quality all omitted.

Named API comparator uses the same source-reported average input/output counts for each run, no cache/discount, and assumes the API produces a compliant request. It is neither an observed API latency nor a matched-quality invoice. Per-provider sufficient comparison requires upper rental-only cost <= its scenario API bill in both repeats. The lower-bound comparison merely does not rule out that price relation. The labels in result.json are encoded in bitmasks with explicit order; no provider chosen as an investment or procurement recommendation.

At source-reported $3.49/h, f=1, startup amortized, FP16 only:

| Constraint | Passing comparable configurations | Minimum worst-repeat upper rental USD/1000 compliant requests | Minimum-cost cell | Number of 10 named API tariffs met |
|---|---:|---:|---|---:|
| Strict | 3/8 | 1.645568 | SGLang, concurrency 1 | 0 |
| Interactive | 6/8 | 0.205097 | vLLM, concurrency 10 | 5 |
| Relaxed | 8/8 | 0.068746 | vLLM, concurrency 50 | 7 |
| Batch-like | 8/8 | 0.068746 | vLLM, concurrency 50 | 7 |

Q8_0 passing counts 0/6, 1/6, 2/6, 3/6 respectively; no cross-precision quality comparison. For relaxed FP16 at f=0.25, 0.5, 1 and amortized startup, the cost-minimizing cell meets 1, 5, 7 tariffs, respectively; with K=1 it meets 0, 1, 2. At f=0.25 and amortized startup the lower-bound comparison permits 2 tariffs, upper-bound comparison certifies 1 within this arithmetic scenario. Both repeat windows are required, not the faster run alone.

Minimum K: C<=A for worst count L implies s/K <= 3600*L*A/g - t/f. If right side positive, K>=ceil(s/right side), at least one; otherwise no finite K suffices for this conservative comparison with positive startup. Enforce both repeats by taking the larger of their minimum values if both finite. Example relaxed vLLM concurrency 50, f=1: seven tariffs reachable with one startup amortized over 1..5 repeated 200-request windows, while the other three have no sufficient finite K. At f=0.25, only one tariff has a sufficient finite K (two windows). These are minimum windows of the stated hypothetical repeated workload, not measured request arrival thresholds.

Result contains 1,488 eligible config/price/duty/window/SLO combinations, 384 group optimization cells including infeasible cells, and 124 startup-amortization rows with 10 named rates each. SLO groups, precision categories, three prices, f in {0.1,0.25,0.5,1}, K in {1,10,100,infinite}. Cost-minimizing and coverage-maximizing cells retained independently. No interpolation to untested concurrency.

## 4. H/T/D/C/U and verification

H: The least expensive measured configuration depends on finite-sample joint-latency support and paid-time conditions. T: two fixed 200-request summaries at each of 14 comparable settings, four illustrative SLOs, exact empirical count bounds and 1,488 conditional costs. D: full input replay and arithmetic PASS; future SLO reliability, actual API quality, invoices, all-in cost and economic causal effects UNCERTAIN. C: within-request dependence, workload nonstationarity, cold/warmup behavior, different engine revisions, precision and prompt differences, actual traffic or service-quality effects. U: deterministic bounds on reported finite samples and scenario sensitivity only; no statistical coverage claim or calibrated combined measurement uncertainty. Source p99s are not an estimate of a contractual SLO.

Python 3.12/Linux x86_64, CPU binary64, stdlib only. Two offline raw-source replays byte-identical: result SHA-256 aa5ac7096cbff2e790cf6a1dbb3e634c6bcb4f080ee4aefb8ecab4e08100cf2b. Analyzer SHA-256 dba8359fe93cb993fb1522055fffe8a56eb61ae14417d092b717c976add6a8c0. Independent verifier 3,232 verification groups, not independent experiments. No GPU used for this analysis.

```sh
python -m research.slo_cost_frontier_2027.verify
# Full offline replay: stage the six Winder.AI files from the pinned revision
# under the original relative paths, using source_files in result.json.
python -m research.slo_cost_frontier_2027.analyze --source-dir /path/to/winderai --cp66 research/benchmark_cost_bridge_2027/result.json --output /tmp/cp67.json
cmp /tmp/cp67.json research/slo_cost_frontier_2027/result.json
```

CI verifies saved arithmetic, CP66 input pin, empirical count bounds, all scenario costs, optimization and startup thresholds, not external source downloads or local inference. Source Winder.AI MIT, CP66 source-specific terms retained. No original external source files added to Git; current local cache persistence not guaranteed. No legal clearance or actual service guarantee asserted. Scheduled observations and prospective gates unchanged.
