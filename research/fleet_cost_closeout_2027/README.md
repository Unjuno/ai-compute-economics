# CP69 — Final fleet sizing, reactive startup and same-model overflow sensitivity

2026-12-10 JST. Final bounded exploratory supplement to CP68. No real autoscaler, production scheduler, independent GPU execution, live API calls, new price observation, causal estimate, or prospective forecast. The objective is to close the conditional compute-economics analysis, not to establish optimal infrastructure for actual workloads.

## 1. Fixed evidence and assumed operating model

CP68 analyzer Git blob eff0759b27ef81479b1c93896d62c4a1aa752dc5, summary 90f07b80fddb7db1e5c2478ebe950bb8805bb20a, encoded payload a69e8f898da861990d1f3fa6c253cef735ecac22. Raw CP68 SHA-256 756d7b7b8d98e250b1425b6e473db82ddc36083f9201111fa104eef0be825255. Reuse exact 96 arrival traces, seeds 6801–6808, verified against the prior hashes. Source Winder.AI Llama 3.1 8B Instruct, FP16 vLLM 0.30.0, H100 SXM 80GB, 200 measured closed-loop requests, 917.2 mean input and 256 output tokens; concurrency anchors 1/10/50. Clocks unreported. CP68's two deterministic fluid timing curves are retained, not inferred open-loop service distributions. No extrapolation to new models, hardware, or measured multi-GPU speedup.

Analyst-selected 15 policies per mean/pattern/curve:
- API-only comparator.
- Fixed independent fleets (1, 2, 4 identical hypothetical replicas, cap 10/50): round-robin assignment with a queue per replica, or least-active admission to ready replicas with no local queue and excess requests sent to API.
- Reactive hybrid: one always-on replica at cap50, one additional cold replica triggered at an arrival when the first has at least 10 or 40 active requests; cold delay 39.6 seconds (maximum reported vLLM startup in CP67/68), shutdown after 60 seconds of idleness. Extra replica does not take requests while starting; no waiting for a cold replica. Bill from launch until shutdown including startup, ideal cancellable per-second rental, no extra warmup or boot failures. Existing queued requests are not migrated. All local admissions drain. No assumption of real cloud autoscaling capability or instantly provisioned hardware.

Six mean arrival rates 0.1,0.5,2,5,10,16 requests/s; homogeneous Poisson or periodic burst with alternating 10s low/high intensities 0.2x/1.8x, random phase; two timing curves, eight seeds; 60s burn and 480s measurement. Separate interactive (TTFT<=300ms, E2E<=2.5s) and relaxed (1.5s,4s) SLOs. Initial paid startup before time zero, charge full burn/measurement and per-replica drain. API cost charged for all overflow including burn-in. No shutdown of fixed fleets before the measurement horizon. In-flight limit, queue, and reactive trigger are model assumptions, not actual batch scheduling.

## 2. Cost model and scope of identification

| Symbol | Meaning | Unit / type / domain |
|---|---|---|
| N | measurement-window arrivals | integer request count, >=0 |
| L | locally completed measurement requests satisfying both latency thresholds | integer, 0..N |
| M | measurement-window requests routed to remote API | integer, 0..N |
| R | all API requests, including burn-in | integer, >=M |
| H | sum of all paid replica seconds, including boot and drain | GPU-s, nonnegative real |
| g | reported GPU rental rate | USD/GPU-hour, positive real; currency non-SI |
| A | assumed API bill per average-length request | USD/request, positive real |
| alpha | assumed lower remote joint-compliance fraction | dimensionless, 1,.99,.95 |
| G | conservative modeled count of compliant requests | integer, L+floor(alpha*M) |
| C | modeled rental/API cost per 1000 compliant measurement requests | USD/1000 requests, defined if G>0 |
| S | assumed cold delay | seconds, positive real |
| D | high-intensity burst duration | seconds, positive real |

If alpha is an assumed lower fraction of the M remote requests that comply, at least floor(alpha*M) are compliant; using the floor is conservative compared with the implied ceiling. Since local and remote routes are disjoint, G=L+floor(alpha*M). This is an assumed count for cost sensitivity, **not** an inferred API reliability bound. Without remote paired latency measurements, alpha is unknown and may vary by load. Average-length API bill A=(917.2*i+256*o)/1e6 where i,o are named July tariffs in USD/million native input/output tokens. No cache/discount, no proof of served revision or matched quality. Charge all remote attempts whether compliant or not. Total modeled cost is g*H/3600 + A*R; divide by G and multiply by 1000 to obtain C. Units cancel to USD/1000 requests. This is not a full economic cost, margin or invoice. Local output quality and actual completion success also unmeasured for this modeled traffic.

The cold-start observation gives a simple necessary timing constraint: if an extra GPU is triggered at a burst's start and readiness delay S>D, then for every time in the interval [0,D] it remains unavailable because readiness time S lies after the interval. Here S=39.6s and D=10s. It cannot add capacity within that initial high phase. This does not rule out helping later bursts if kept on. Startup and burn-in charges are included; the 60s burn-in exclusion means results below do not quantify first-burst/cold-start SLO failures.

## 3. Finite-sample comparison

Six means x two patterns x two curves x 15 policies = 360 scenarios; eight replicates = 2,880. Independent tuning seeds 6801–6804 and unchanged evaluation seeds 6805–6808 (synthetic, not independent market data). At least 20 arrivals per seed, G/N>=98% in every tuning seed; fixed queues also require mean intensity strictly below initial full-capacity aggregate. Choose minimum worst-seed cost, deterministic row order tie. Optimize separately for each of two SLOs, three assumed remote compliance fractions and ten named July API tariff IDs. No post-test policy substitution. All scenarios, including rejected, retained.

At mean10 req/s, periodic bursts, capacity curve, cap50, relaxed SLO, held-out four seeds, alpha=.95 and highest of the ten July named API scenario prices (Azure source label, $0.43132/1000 average-length requests):

| Policy | Minimum joint modeled compliance across seeds | Worst cost USD/1000 compliant | Mean GPU-hours per seed |
|---|---:|---:|---:|
| Fixed queue 1 GPU | 42.7819% | 0.276518 | 0.161591 |
| Fixed queue 2 GPUs | 100% | 0.238547 | 0.322687 |
| Fixed hybrid 1 GPU | 99.1294% | 0.202001 | 0.161472 |
| Fixed hybrid 2 GPUs | 100% | 0.238547 | 0.322687 |
| Reactive hybrid, threshold10 | 100% | 0.233878 | 0.310802 |
| Reactive hybrid, threshold40 | 100% | 0.233046 | 0.309463 |

One-GPU hybrid routes 16.0576% of measured arrivals remotely; its local compliant fraction of all arrivals is 83.9424%. The reactive policies each launch the extra replica once per held-out seed and retain it for most of the horizon; 39.6s boot cannot handle the initial 10s high phase. The relative costs are conditional and not current service comparisons. The two GPUs and API fallbacks are idealized scenarios.

All 1,440 optimization cells select on tuning and pass all held-out seeds *under their own assumed API fractions and synthetic service models*. Split by remote assumption:

| Assumed remote compliance | Cells | API-only selected | Fixed queue | Fixed hybrid | Reactive hybrid |
|---|---:|---:|---:|---:|---:|
| 100% | 480 | 376 | 35 | 69 | 0 |
| 99% | 480 | 296 | 115 | 69 | 0 |
| 95% | 480 | 0 | 281 | 189 | 10 |

These counts repeat overlapping tariffs, scenarios and traces; they are not independent experiments, percentages of real workload, or probabilities that a policy is optimal. API-only cannot meet a 98% requirement when the modeled remote count is floor(.95*N), by construction. The dependence of selections on that assumption is the key result. The analysis does not prove the feasibility of any real API at any load, availability of extra GPUs, price equivalence, or future SLO reliability.

## 4. Verification and stop condition

H: fixed fleet, admission/overflow, and delayed cold-start policies differ in modeled latency and cost; assumptions about external latency change the selection. T: pinned CP68 code and 96 exact traces, 2,880 replicates, disjoint tuning/evaluation, 1,440 selection cells, and independent explicit remaining-work checks. D: numerical reproduction PASS; actual demand, inference, API reliability, bills, quality-equivalent routing, and causal market effects UNCERTAIN. C: real arrival distribution, cache/prefill and scheduling, cold startup/warmup, provisioning failure, remote congestion and correlation, price revisions, billing, and task success. U: finite scenario sensitivity only, not a confidence interval or calibrated uncertainty. This is a final exploratory sensitivity design chosen by the analyst, not preregistration.

Python 3.12.3/Linux x86_64, CPU binary64, stdlib only. Two complete replays byte-identical; raw JSON 474345 bytes SHA-256 c80027bef3f4b86dd9238a86be6d076dc6f50575d05acdc27519c9b7bf3dcc67. Saved compressed/Base64 result is lossless. Independent verifier PASS: 4,320 run/selection checks, 96 regenerated trace hashes, 384 exact CP68 single-GPU baseline links, 32 explicit remaining-work hybrid reference replays at fixed coordinates. Summary report slices independently checked too. No claim of independent third-party replication. No new external source downloads during CP69; source-specific rights from prior stages retained.

```sh
python -m research.fleet_cost_closeout_2027.verify
python -m research.fleet_cost_closeout_2027.analyze \
  --cp68-source research/queue_cost_model_2027/analyze.py \
  --cp68-summary research/queue_cost_model_2027/summary.json \
  --cp68-payload research/queue_cost_model_2027/result.json.gz.b64 \
  --output /tmp/cp69.json
sha256sum /tmp/cp69.json
```

CI checks the saved-result arithmetic, pins, selection, trace and reference replay. Full replay done separately. Stop supplement expansion here: further empirical improvement requires actual open-loop traces, exact serving revisions, matched hardware/quality and itemized billed costs. No new model search, speculative scenario extensions, or historical significance search. The prior scheduled prospective observation plan remains separate. See [final integrated closeout](../../docs/checkpoints/69-final-supplement-closeout.md).
