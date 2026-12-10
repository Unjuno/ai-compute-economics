# CP68 — Queueing and conditional inference economics

2026-12-10 JST. Exploratory synthetic extension of CP67, not an observed deployment or a calibrated production queue model. No new GPU inference, live market collection, actual SLO validation, invoices, or causal estimates. Frozen CP55 and scheduled observation gates unchanged.

## 1. Source, anchors, and scope

[CP67](../slo_cost_frontier_2027/README.md) result Git blob 38ca0add943dbddf04dd07518fb9f20ad2a22d12. Winder.AI fixed source revision 6f181fd8a8833158c7c5322b4b6d9340c8bc8774. One H100 SXM 80GB HBM3, FP16 Llama 3.1 8B Instruct; SGLang 0.5.20 and vLLM 0.30.0, two reported runs per configuration, 200 requests per run, concurrency 1/10/50, mean 917.2 input tokens and 256 output tokens. Exact clocks not reported; source measured closed-loop aggregate throughput, not open-loop arrivals or simultaneous batch duration. Source hourly rate $3.49/GPU-hour is a reported rate, not a verified invoice.

Use slower repeat wall time divided by 200 as seconds/request at each tested concurrency, multiplied by concurrency n to construct duration anchor s(n). Use larger repeat TTFT p99 and E2E p99 as timing anchors. Interpolate these duration quantities linearly between 1,10,50. The capacity curve uses s(n); tail-padded curve uses max(s(n), interpolated E2E p99). TTFT proxy min(duration, interpolated TTFT p99). The measured quantiles do NOT become simulated quantiles or future upper bounds. They are deterministic timing inputs for explicitly hypothetical service curves. No kernel, dynamic-batching, cache, or scheduler implementation is replicated.

| Engine | n | capacity duration seconds | maximum measured TTFT p99 seconds | maximum measured E2E p99 seconds |
|---|---:|---:|---:|---:|
| SGLang | 1 | 1.663485 | 0.0477 | 1.6727 |
| SGLang | 10 | 2.0762 | 0.2601 | 2.1167 |
| SGLang | 50 | 3.541 | 1.111 | 3.5692 |
| vLLM | 1 | 1.705075 | 0.0644 | 1.7242 |
| vLLM | 10 | 2.0733 | 0.2607 | 2.1272 |
| vLLM | 50 | 3.47475 | 1.2217 | 3.7168 |

## 2. Queue model and derivation

| Symbol | Meaning | Unit / domain / type |
|---|---|---|
| t,a_i | event time, ith arrival | s, nonnegative real |
| lambda | mean request arrival intensity | request/s, positive real |
| n,c | active count, concurrency cap | integer counts, 1<=n<=c<=50 when busy |
| s(n) | assumed service duration at fixed n | s, positive real |
| mu(n) | assumed aggregate capacity | request/s, n/s(n) |
| b | bulk wait timer | s, 0, .05, .2 |
| h(t) | fluid service work completed per active request | normalized work units, real |
| w_i | first-token work fraction assigned at admission | dimensionless, [0,1] |
| L | jointly compliant measured arrivals | integer count, 0..N |
| T | paid horizon excluding startup | s, positive real |
| S | conservative startup time | s, positive real |
| g | reported hourly rate | USD/GPU-hour, non-SI currency, positive real |
| C | rental-only cost per 1,000 jointly compliant requests | USD/1000 requests, positive if L>0 |

Two hypothetical service disciplines:
* Bulk: nonoverlapping synchronous groups at cap c; oldest request timer b starts when it arrives. If idle, launch when full or timer expires. Admit up to c already arrived; complete group after duration s(n). This is not vLLM's actual continuous batching.
* Fluid: work-conserving FIFO admission to c active requests. Every admitted job starts with one normalized work unit. With n active, each receives work rate 1/s(n), total n/s(n). Between events n is constant: progress increment is elapsed seconds divided by s(n), dimensionless. Completion occurs when accumulated work reaches one. First-token event occurs at a fixed work fraction w_i=TTFTproxy(n_admit)/s(n_admit) assigned on admission; this is a stylized assumption, not measured prefill. Event simulation integrates piecewise progress exactly under these assumed rules. An independent implementation tracks per-job remaining work rather than a virtual-time heap.

For the model at cap c, mu(c)=c/s(c). If the maximum assumed capacity over allowable n is below the mean arrival rate, long-run arrivals exceed possible completions; the backlog cannot stay bounded under that rate in this model. The chosen piecewise-linear curves have increasing n/s(n). The guard lambda<mu(c) is necessary for the finite policy selection, not sufficient for a latency SLO or a proof of queue stability. Bursts may exceed capacity even at lower mean intensity.

Each replicate pays for the full 60-second burn-in, 480-second measurement horizon, and drain after last arrival if needed, plus the maximum reported engine startup across the two runs/configurations. Burn-in arrivals are excluded from measured success count but included in cost. No additional source warmup cost, early shutdown, autoscaling, other resources or actual billing. If L>0 then C=1000*g*(T+S)/(3600*L). Seconds cancel hours by 3600 s/hour, giving USD per 1000 requests. Divide by zero is withheld. API comparison uses July named posted rates and 917.2/256 average token counts, assuming every API request is compliant at those lengths; not a measured API SLO, invoice or matched quality.

## 3. Experimental design and finite-sample results

Analyst-selected six means 0.1,0.5,2,5,10,16 req/s; homogeneous Poisson and periodic alternating ten-second segments with intensity 0.2x/1.8x, random uniform phase over 20 seconds. Both have same expected count over the 540-second horizon. Generate arrivals from independent exponential increments per segment, reuse identical traces for every policy/curve at a given mean/pattern/seed. 96 unique trace receipts with counts and SHA-256. Two engines, three caps, bulk three timers except cap1, fluid timer zero: 20 policies. Two arrival patterns and two timing curves times six rates times 20 policies = 480 scenarios; eight seeds each = 3,840 replicates. Four illustrative CP67 SLOs: strict (TTFT<=100ms and completion<=2s); interactive (300ms/2.5s); relaxed (1.5s/4s); batch-like (3s/6s).

Tuning: seeds 6801–6804 only. Among policies with lambda<mu(c), at least 20 measured arrivals and at least 98% jointly compliant in EACH tuning seed, choose minimum worst-seed cost per 1000 compliant requests, lexicographic deterministic tie. Evaluate chosen policy unchanged on seeds 6805–6808; no substitution from test results. These are finite synthetic stress tests, not inferential coverage. Results for all non-selected policies retained.

At mean 10 req/s, vLLM cap50 and the capacity curve (held-out seeds pooled):
| Arrival | discipline | bulk timer | Joint relaxed compliance | Worst seed synthetic E2E p99 |
|---|---|---:|---:|---:|
| Poisson | fluid | n/a | 100.00% | 3.2575 s |
| Periodic burst | fluid | n/a | 44.60% | 7.3806 s |
| Poisson | bulk | 0.2 s | 30.58% | 5.8365 s |
| Periodic burst | bulk | 0.2 s | 15.10% | 8.9773 s |

Tail-padded vLLM fluid cap50 at 10 req/s gives 99.896% / 39.638% pooled relaxed compliance (Poisson / burst). Neither hypothetical discipline models the real scheduler. Thus the large differences illustrate model/arrival sensitivity, not actual performance. In the burst case high-rate 18 req/s exceeds the capacity-curve cap50 rate of 14.3895 req/s, allowing backlog accumulation despite mean 10. At mean16 no candidate passes the capacity guard.

Across 96 optimization cells (6 means x 2 patterns x 2 curves x 4 SLOs):
| SLO | selected on tuning seeds | passed all held-out seeds |
|---|---:|---:|
| Strict | 4 | 0 |
| Interactive | 10 | 10 |
| Relaxed | 18 | 18 |
| Batch-like | 18 | 18 |
| Total | 50 | 46 |

Strict selected at mean0.1 only; test min seed fractions 97.78% for Poisson and 95.24% for periodic burst for both curves. At low rate, charging always-on horizon leads to high cost even if latency passes. For relaxed capacity-curve vLLM fluid cap50, held-out worst cost at mean5 req/s is $0.23849 (Poisson) and $0.23694 (burst) per 1000 compliant requests; five of ten July named API scenario rates met. Mean10 Poisson cost $0.11926 and five tariffs; no eligible tuning-selected relaxed policy for mean10 burst. These costs are not actual bills or procurement advice; include model-selected startup and burn-in and assume API compliance and average lengths.

## 4. Verification, interpretation, and reproduction

H: identical average intensity can produce different finite joint-latency compliance and conditional cost under burst and service-discipline sensitivity. T: fixed 480 policies/scenarios, 8 common seeds, 96 arrival hashes, disjoint tune/test. D: deterministic replay and accounting PASS; real production queue dynamics, causal market effects and future SLO UNCERTAIN. C: closed-loop service anchors not equivalent to open-loop per-request service distributions; synthetic burst shape, cache, mixed lengths, scheduler, queue discipline, idle/startup and service quality. U: sensitivity and finite seed minima, not confidence intervals or calibrated uncertainty. No externally preregistered statistical hypothesis; choices made during this exploration.

Python 3.12/Linux x86_64, CPU binary64, stdlib only; two actual full replays identical. Raw result JSON 395313 bytes, SHA-256 756d7b7b8d98e250b1425b6e473db82ddc36083f9201111fa104eef0be825255. Compact transport result.json.gz.b64 (gzip mtime=0, Base64), decoded bytes are exactly that JSON. summary.json is human-inspectable and includes all tune/test results, input/output hash and schema. Independent verifier: 3,936 run/selection checks, 96 regenerated trace hashes, 96 explicit queue reference replays with a fixed held-out seed and low/moderate rates. Reference replay validates selected numerical scenarios, not production model validity. Full two-run replay was performed separately; CI will run the independent saved-result and reference checks.

```sh
python -m research.queue_cost_model_2027.verify
python -m research.queue_cost_model_2027.analyze --cp67 research/slo_cost_frontier_2027/result.json --output /tmp/cp68.json
sha256sum /tmp/cp68.json
# compare exact decoded JSON bytes
python -c "import gzip,base64,pathlib; p=pathlib.Path('research/queue_cost_model_2027/result.json.gz.b64'); assert gzip.decompress(base64.b64decode(p.read_bytes())) == pathlib.Path('/tmp/cp68.json').read_bytes()"
```

Source Winder.AI via CP67, Zhu 2026 via CP60/66 (CC BY 4.0 compilation, upstream rights retained), CP30 500.farm/Vast.ai-derived aggregates. No external raw source files added, no new GPU use, costs, scheduled observations, or production forecasts.