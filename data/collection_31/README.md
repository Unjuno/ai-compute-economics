# Collection 31 — filed GPU contract-price evidence

Parent CP30 101cbaf. Purposive sample, not a market-wide index or invoice data. We interpret the first unresolved issue in CP30 as contract-rate evidence. The prior GPU and token series are unchanged. Study agreement cutoff is 2026-11-29; later scheduled service is flagged, never treated as delivered. Disclosure documents captured 2026-12-07 JST; their later publication is not contemporaneous market observability.

## Sources and scope

Eleven public SEC filing pages captured successfully; original HTML and normalized text are retained in the collection environment under contract31_cache, exact source URLs and hashes in source_receipts.json. 26 reviewed source spans have exact character offsets and hashes. No raw filing bodies republished. The source sample is manually selected, not exhaustive; no confidential access or invoice verification.

24 distinct evidence contexts include:
- A: two individual directly stated unit-rate contracts (Boost Run); explicit totals and quantities reconcile.
- B: nine nominal capacity-hour fees calculated from contract totals and GPU count/term; mixed services and scheduled or terminated orders included as qualified cases.
- C: two annualized revenue rates, not full-term cash or commitment.
- D/E: HIVE six-contract rate range and same-date reported on-demand comparison (aggregate, not six price rows).
- F: B200 reported price lacking exact count and date.
- G: utilization-contingent full-utilization fee.
- H/I: three award/projection-exhibit contexts, separate from commercial contract sample.
- X: four unidentifiable rates (three lack GPU count, one lacks rate).

WhiteFiber 256 H100 GPU *servers* and 10 H200 GPU *servers* are not treated as GPU counts. HPE/Soluna's 34m USD commitment terminated for cause; missing count. ChronoScale's 6,144 H100 capacity renewal discloses rate structure but not numeric rate. WhiteFiber's original DNA contract later terminated; the 32-GPU case ended with an early termination penalty. Hyperbolic agreement revenue-start month differs (June in Q2 filing, May in Q3); later filing identifies 512 GPUs, cross-filing join explicit. A 40-GPU contract is 750k in 2025 Q3 vs rounded 0.8m in 2026 Q2; use earlier more precise disclosure, do not claim exactly 750k. Exascale/Fluxion and Sunon service starts are after study cutoff. Nidar government rates reported in projections, not evidence of comparable commercial market price. No duplicate aggregation of replacement 2048 H100 and 464 deployed B200 agreements.

## Calculation

Nominal capacity-hour fee = disclosed term total / (GPU count * term months * 730 hours). For annualized revenue, use 12 months rather than the term. For Sunon's full-utilization monthly fee, divide by 730 and count; this is not guaranteed take-or-pay. 730 = 365*24/12, a convention, not measured delivered/billed hours. Exact calendar term sensitivity only where date-level service start and total are given. Gross fee includes applicable bundles and commercial conditions. Do not subtract financing or prepayment twice, or allocate service costs without evidence.

Boost Run 1280 B300/36 months at 3.45 USD/GPU-hour gives 116,052,480 USD vs reported approximately 116,052,000. 256 H200/12 months at 1.65 gives 3,700,224 vs 3,700,000. Relative residuals -0.000414% and -0.006054%. Initial prepayment fractions 30% and 100%; not proof of collection. B300 managed contract has a malformed monthly-fee unit in source; only total used, no inferred cash schedule.

HIVE reports as of 2026-04-30 around 360 H200 in six 6–12 month contracts, rates 1.45–1.85 versus 3.99 on-demand: 53.63–63.66% lower, same provider/date/device, not exact service conditions, no weighted average or individual contracts.

## Posted context

Use frozen GetDeploying, distinct GPU slug and on-demand/exact stated reservation tenor. Latest source support strictly before agreement day; month-precision signing uses earliest possible day. No future observation, no transition week 2026-07-27, at most 14 days old and >=3 provider labels. 30 candidate rows, 10 context-only comparisons, 17 no prior observations, three thin. Missing is not zero. These are calendar/source context, not matched region/SLA/bundle/prepayment discounts. In particular Boost Run H200 1.65 vs prior posted 12-month median 3.19, -48.28%; B300 3.45 vs prior on-demand 6.495, -46.88%, no supported same-tenor row. HIVE on-demand 3.99 versus external 3.49 illustrates another market difference. Sunon cap and future agreements retain scope qualification. No index, causal regression or weighting by promised future capacity.

## Reproduce

Python 3.12.3 stdlib only. Use frozen source evidence offline:
```sh
python3 data/collection_31/analyze_contracts.py
python3 data/collection_31/verify_contracts.py
# optional original bodies / span check:
python3 data/collection_31/verify_contracts.py --cache-root /workspace/ai-compute-collection
```
Acquisition and evidence-building scripts also preserved; raw files needed for source regeneration. Independent Decimal arithmetic, source-span hashes, all 30 candidate comparisons, missingness and HIVE discount bounds verified. No audited actual paid price, population-wide contract series or causal effect. Source grades and comparator thresholds are exploratory choices.
