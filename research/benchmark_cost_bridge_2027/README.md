# CP66 — Third-party measured inference throughput and rental-cost scenarios

2026-12-10 JST. Exploratory analysis continuing CP65. Three public benchmark sources and the pinned CP60 price archive are combined with CP30 price proxies. **No local GPU inference or quality benchmark was executed.** Workload and hardware clocks, when unreported, remain unknown. Historical prices and measured throughput are deliberately recombined as scenarios, not historical invoices.

## 1. Inputs and provenance

| Source | Pinned revision | Use |
|---|---|---|
| [Lambda vLLM report](https://github.com/LambdaLabsML/vllm-benchmark/blob/3d11da2a5d69b51ddeac2a703396d2e0fc35a902/benchmark_v0.md) | 3d11da2a5d69b51ddeac2a703396d2e0fc35a902 | 24 common hardware/model-count cells from the published table, 2024 report |
| [Winder.AI results](https://github.com/winderai/llm-inference-benchmark/tree/6f181fd8a8833158c7c5322b4b6d9340c8bc8774/results) | 6f181fd8a8833158c7c5322b4b6d9340c8bc8774 | Llama 3.1 8B Instruct, two runs 2026-09-25, 15 cells each |
| [Spheron catalog](https://github.com/spheronai/gpu-benchmarks/blob/323d10ae9b291b48a40df8a0ef9730b5418d16a1/data/catalog.csv) | 323d10ae9b291b48a40df8a0ef9730b5418d16a1 | Llama 3.1 8B Instruct, nine H100 cells, 2026-11-21 |

Six used source files were downloaded and matched to their Git blob IDs from the pinned Git trees. Exact SHA-256, byte lengths, repository and revision are in result.json. The Lambda repo did not have an identified license; we retain no upstream source document or generated text in Git, and report factual derived quantities. A partial attempted download of a detailed Lambda JSON was truncated by our size cap; it failed the blob check and was not used. The Lambda analysis uses its published table, not a full underlying per-request replay. Winder.AI MIT and Spheron data CC BY 4.0, source-specific upstream terms retained. No blanket redistribution clearance asserted. No raw third-party data is copied into this repo.

Prices: CP30 market_periods.csv.gz Git blob 01ccaca135f21f581c2ab6161d47f5225fa27d3c; four complete same-regime months 2026-04..07, and two complete H100 weeks ending 2026-09-27 and 2026-11-22. CP60 Zhu v1.0.1 pinned archive, CC BY 4.0 compilation, DOI https://doi.org/10.5281/zenodo.22177190. For July 2026, ten explicit named catalogue IDs ending in _llama-3-1-instruct-8b, default effort, primary positive rates. Provider prefixes amazon-bedrock, azure, cerebras, coreweave, databricks, deepinfra, friendli-ai, groq, novita, scaleway. Exclude aggregate unprefixed ID, free and distinct variant labels such as turbo/FP8/base; no inference of exact deployed weights or service equivalence. No September or November API price observation is inferred from July.

## 2. Model and dimensions

| Symbol | Meaning | SI relation / units | Domain and type |
|---|---|---|---|
| g | rental offer per GPU-hour | USD/GPU-hour, hour=3600 s, currency non-SI | positive scalar |
| N | allocated GPUs | count | positive integer |
| V | aggregate measured output throughput | output token/s | positive scalar |
| f | assumed paid-time fraction at the measured throughput | dimensionless | (0,1] |
| i,o | named API input/output posted tariffs | USD/million native token | nonnegative scalars |
| r | input/output token ratio | dimensionless | nonnegative scalar |
| T | API price per million output-equivalent token | USD/million output token | r*i+o>0 |
| C | conditional rental-only cost per million output token | USD/million output token | positive scalar |
| f_* | paid active fraction threshold | dimensionless | positive; >1 means infeasible within this scenario |

For paid duration H hours, rental cost g*N*H, total output token 3600*H*f*V. Dividing gives C=1e6*g*N/(3600*f*V). All hours cancel; output is USD per million output token. API cost for M output token and r*M input token is M*(r*i+o)/1e6; so the same-output rental-only condition C<=T is equivalent to f>=f_*=1e6*g*N/(3600*V*T). This is a duty-cycle scenario, not a queueing or arrival-process estimate. Idle and startup cannot be discarded when actually billed. Comparing H100 and A100 at equal N and f, cost ratio = hourly-price ratio divided by aggregate-throughput ratio. No assumptions about GPU peak FLOPS, quantization speed, or model quality substitute for measured V. N cancels only for equal GPU count.

## 3. H100 versus A100

Lambda report: vLLM 0.5.4, 320 prompts (not a fixed simultaneous batch), TP 1/2/4/8, H100/A100 80GB SXM, eight model columns; 24 pairs with numeric results on both GPUs. Source table reports output throughput and inter-token latency. Exact context/ISL/OSL, clocks and deployment allocation not established for every cell; aggregate values read as published. A100 marketplace SXM4 offer series is not isolated to 80GB and multi-GPU bundle/topology prices are not matched. This limits the cost scenario, not the source measured performance comparison.

H100 throughput relative to A100: median 1.91863, min 1.40604, max 2.63063; lower reported inter-token latency in 24/24 cells. At assumed equal f=1:

| 2026 price month | H100/A100 cost ratio median (available) | H100 cheaper (available) | H100 cheaper (rented-offer sensitivity) |
|---|---:|---:|---:|
| Apr | 0.91380 | 20/24 | 22/24 |
| May | 1.25873 | 2/24 | 3/24 |
| Jun | 1.18516 | 3/24 | 2/24 |
| Jul | 1.39826 | 0/24 | 2/24 |

Source data measured in a 2024 report and reused at fixed throughput, no claim of 2026 runtime throughput. 24 hardware/model cells are not independent market observations. Do not extrapolate to all A100/H100 workloads or actual invoices.

## 4. Engine, concurrency, and idle-time sensitivity

Winder.AI: one RunPod H100 SXM 80GB HBM3, driver 580.126.09 CUDA 13.0, reported 700W limit (not clock or power measurement), Xeon Platinum 8480+, 200 measured and 20 warmup requests per run, 256 output tokens/request, mean 917.2 input tokens except Ollama 951.2. Source settings $3.49/GPU-hour, not a verified itemized invoice. FP16 source weights for vLLM 0.30.0, SGLang 0.5.20, TensorRT-LLM 1.2.1; GGUF Q8_0 for llama.cpp and Ollama. These precision groups are not identical models or certified equivalent quality. All 30 cells reported 200 completed and zero failed requests; 15 second-run throughput values cross-check output token count / wall seconds within printed rounding. First versus second-run absolute throughput difference median 0.9514%, max 5.0287% across 14 comparable configurations; TRT concurrency 50 changed CUDA graph coverage and is not a same-configuration repeat. The source does not report clocks.

vLLM example (using source $3.49/h; July named API tariffs, workload ratio 917.2/256, no caching discounts):

| Concurrency | Output tok/s aggregate | TTFT p99 ms | ITL p50 ms | USD/million output at f=1 | Named API rates met at f=1 |
|---|---:|---:|---:|---:|---:|
| 1 | 150.14 | 64.4 | 6.5 | 6.45694 | 0/10 |
| 10 | 1234.74 | 260.7 | 7.3 | 0.78514 | 5/10 |
| 50 | 3687.58 | 1221.7 | 10.9 | 0.26289 | 7/10 |

Throughput gain concurrency 50 vs 1 =24.5609x; TTFT p99 increases 18.9705x; ITL p50 increases 1.6769x. This is a cost-latency tradeoff, not an operating recommendation. Named API scenario rate range $0.121656..$1.684844, median $0.722852 per million output-equivalent. At concurrency 50, f=0.1/0.25/0.5/1.0 meet 0/2/5/7 of ten rates at $3.49/h. Cheapest named rates require f>2.16 (impossible within scenario). At July H100 available proxy $2.621256/h, active-only cost $0.19745, counts 0/5/7/8. If paying for just one 200-request measured window plus the source-reported startup time, rental cost becomes $1.013 per million at $3.49/h (excludes warmup and all other overhead, not a complete billed job). All five engines and three price scenarios retained, including measurement-week H100 available offer $2.657363/h; no contemporary API tariff invented.

Spheron sensitivity: 1x H100 SXM, BF16, repeated same prompt 220 input / 256 output as published, managed engine default exact version unknown, clocks unreported. Nine Llama 3.1 8B rows. Concurrency 32 vLLM 4535.7 output tok/s, SGLang 4546.9; at 2026-11-22 week available offer $2.813982/h, active-only costs about $0.172 each. July named API rates converted using that shorter workload ratio (range $0.0671875..$0.8678125), meet 7/10 at f=1, 5/10 at f=0.5, 1/10 at f=0.25, 0 at f=0.1. Repeated prompts can favor prefix caching. No exact A100 80GB SXM entries in the source catalog; do not substitute PCIe/40GB. Different workload, precision, date and engine version from Winder; do not pool throughputs or call cross-source differences hardware improvement.

## 5. H/T/D/C/U and verification

H: measured throughput advantage need not imply rental-cost advantage; workload concurrency and paid active fraction change conditional API/rental comparisons. T: 24 fixed pairs, 15 second-run cells and first-run comparison, nine additional workload cells, ten explicit tariff IDs, fixed price/date support and duty-grid. D: arithmetic and fixed-input replay PASS; actual workload fit, quality equivalence, bills, margin, causal model-release effect and measured deployment efficiency UNCERTAIN. C: unknown exact serving revision, cache behavior, workload/latency SLO, clocks, memory topology, price heterogeneity, idle/startup/other costs. U: sample range and scenario grid only; no inferential confidence interval or calibrated combined uncertainty. Choices made during exploratory source inspection, not external preregistration.

Runtime Python 3.12/Linux x86_64, DuckDB 1.4.4 for CP60 parquet, single thread, CPU binary64. Actual two raw-data replays byte-identical SHA-256 b651b39e1fbdf21fb56819a7f137e4b53dfefefdd7f597f839085b82c90b9d63. Independent saved-result verifier 1,567 check groups, not independent experiments. Source raw replay is separate from CI (which can check saved values and GPU pins). No inference code from external repo executed.

```sh
python -m research.benchmark_cost_bridge_2027.verify --gpu data/collection_30/market_periods.csv.gz
# Optional full offline replay: stage six source files under
# <source-dir>/<repository-owner>/<relative file path>,
# using input_receipts in result.json for exact revisions and pins.
# Use the CP60 archive and DuckDB 1.4.4.
python -m research.benchmark_cost_bridge_2027.analyze --source-dir /path/to/source-dir --archive /path/to/price-of-intelligence-v1.0.1.zip --gpu data/collection_30/market_periods.csv.gz --output /tmp/cp66.json
cmp /tmp/cp66.json research/benchmark_cost_bridge_2027/result.json
```

CP55 frozen research, weekly collection schedule and prospective prediction gate remain unchanged. Data attribution: Lambda, Winder.AI, Spheron, Zhu (2026) as above; CP30 500.farm/Vast.ai derived aggregates, source-specific rights. The external source files and CP60 archive are held outside public Git in the current analysis environment; future local persistence not guaranteed.