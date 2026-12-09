# Collection 32 — recognized revenue per standardized GPU capacity-hour

Parent CP31 4b90fec. Extend the GPU contract-price evidence with same-issuer recognized revenue and capacity-hour information. No individual invoice, actually metered GPU execution hour, payment amount attributable to a fixed SKU, or market transaction-price index identified. The 24 CP31 contexts remain unchanged; one is enriched separately and three additional contract contexts are recorded, not counted as sales transactions.

## Sources and scope

Nine new SEC filing/exhibit bodies captured with HTTP 200, two original CP31 bodies reused with unchanged hashes. Twenty-five reviewed source spans, with offsets and hashes, across the eleven bodies. Same-issuer filings repeat data and are not independent observations. Raw HTML and normalized text remain in the collection computer, with receipts in source_receipts.json and CP31. Reproduction does not require fetching live documents.

Primary source for fiscal years: [Exascale 10-K](https://www.sec.gov/Archives/edgar/data/2109869/000182912626010462/exascalelabs_10k.htm), cross-checked with its [prospectus](https://www.sec.gov/Archives/edgar/data/2109869/000182912626012039/exascalelabs_424b3.htm). Primary quarterly source: [Exascale 10-Q](https://www.sec.gov/Archives/edgar/data/2109869/000182912626012515/exascalelabs_10q.htm), reconciled with CP31's [prospectus](https://www.sec.gov/Archives/edgar/data/2109869/000182912626012527/exascalelabs_424b3.htm). Annual KPI and revenue tables agree across documents; FY26 KPI agrees in quarterly table. Three disjoint periods admit a recognized-reserved-revenue / standardized contracted-capacity-hour diagnostic; Sep2025 quarterly revenue is retained but no corresponding hours supplied, overlaps FY26, and is not used for yield calculations. The issuer defines available and billable GPU-hours as monthly deployed and customer-contracted GPU counts multiplied by 730 hours. On-demand hours are not separately tracked in its KPI. Use only reserved service revenue as the numerator, not total corporate revenue or even total compute revenue. Billable denominator includes customer-contracted capacity under binding arrangements, not measured consumption or verified individual invoiced hours. Reserved arrangements include a combined managed computing platform. Revenue recognition over contractual service time differs from receipt of cash.

## Results and accounting

| Period | Reserved revenue USD | Available nominal GPU-hours | Billable nominal GPU-hours | Reserved revenue / billable nominal GPU-hour | Contracted fraction |
|---|---:|---:|---:|---:|---:|
| FY ended 2025-06-30 | 6,501,569 | 7,154,000 | 6,610,880 | 0.983465 | 92.4082% |
| FY ended 2026-06-30 | 14,652,429 | 10,114,880 | 9,205,008 | 1.591789 | 91.0046% |
| 2026-07 to 09 | 4,224,647 | 3,264,560 | 2,540,400 | 1.662985 | 77.8175% |

Use monthly-average recognized revenue when comparing annual and quarterly periods (not a new quarterly series). Let R be reserved recognized revenue in USD, M period months, A available standardized GPU-hours, B contracted standardized GPU-hours, u=B/A, y=R/B. Then R/M=(A/M)*u*y. All positive, so 100 times the log change of monthly revenue is exactly the sum of the three component log changes. FY25 to FY26: +81.2563 log pp = +34.6336 available capacity/month -1.5305 contracted fraction +48.1532 capacity yield. FY26 to Sep26 quarter: +14.2624 = +25.5412 -15.6544 +4.3756. Not causal components. The quarter is compared to prior fiscal-year monthly average, not prior quarter.

Issuer-reported average theoretical customer-contracted compute power Q is in TFLOP/s. The rated compute power per contracted GPU is q=Q/(B/(730*M)); normalized yield z=R/(Q*730*M), unit USD per (TFLOP/s-hour). y=q*z, a second exact accounting identity. FY25/FY26/quarter rated TFLOP/s per average contracted GPU: 705.2624/1503.6705/1581.6. Yield per standardized GPU-hour rises 61.8552% from FY25 to FY26, whereas the rated-compute-hour yield declines 24.0855%; ordinary percentage changes differ from log-point components. This is a diagnostic of sensitivity to mixed GPU performance, not a constant-quality price index. Precision conventions, workload, memory, networking and actual sustained throughput are not harmonized; no conversion to measured FLOPs, tasks or delivered work. It is not valid to interpret it as a causal efficiency gain or market-wide price movement.

## Contract updates and cash/payment limitations

HIVE [quarterly filing](https://www.sec.gov/Archives/edgar/data/1720424/000106299326005842/form10q.htm) gives the February 13, 2026 signing date and 504 B200 GPUs, two-year term, approximately USD 30m total for the CP31 B200 context. The [annual release](https://www.sec.gov/Archives/edgar/data/1720424/000106299326002965/exhibit99-1.htm) reports May deployment and USD 2.90/GPU-hour. At 730 hours/month and the full stated 504 GPU count, 24 months at 2.90 yields USD 25,607,232, not the reported approximately 30m; the latter is 17.1544% greater and implies USD 3.397478 per nominal capacity-hour. Both disclosed values retained, no forced reconciliation. Aggregate contract mix, rounding, bundled services and billing terms may matter; actual cause unknown. This enriched row is not an additional CP31 contract.

Additional contexts from HIVE and Axe: HIVE GB200 NVL72, 2,304 GPUs, 36 months, approximately USD 225m (June 18 announced agreement and [November release](https://www.sec.gov/Archives/edgar/data/1720424/000106299326005856/exhibit99-1.htm)), nominal bundled fee 3.715991; HIVE GB300 NVL72, 2,016 GPUs, 60 months, approximately USD 350m, nominal 3.963724, expected start changed from 2026 Q4 to 2027 Q1 ([initial filing](https://www.sec.gov/Archives/edgar/data/1720424/000106299326004522/form8k.htm), quarterly update above). Axe B300 2,304 GPUs with storage, 36 months, approximately USD 260m, nominal 4.294034; [initial disclosure](https://www.sec.gov/Archives/edgar/data/1446159/000117184326005556/agpu20260630_10q.htm) and [quarterly update](https://www.sec.gov/Archives/edgar/data/1446159/000117184326007507/agpu20260930_10q.htm). Separate Georgia cluster contract, not combined. None of these derived fees are pure GPU-only unit rates, recognized revenue or payment records. B200/B300 not equated to rack-scale GB200/GB300.

Five HIVE quarterly HPC hosting revenues and two Axe compute-revenue periods retained with empty matching hours. Axe three-/nine-month observations overlap and are approximate; no denominator using current fleet, acquisition value or one planned contract. Including Exascale Sep25 there are eight revenue rows without a matched hours denominator. HIVE November contracted ARR is distinct from currently live ARR and recognized revenue. No paid-price series, confidence interval, regression or model-release effect estimated from this evidence.

## Further acquisition feasibility

Search reviewed public Akash network statistics (all-resource settlement aggregate), public indexed data documentation, authenticated deployment-spend documentation, and an open research export request. These are recorded in source_gap_queue.csv; no private deployment access or direct collection was attempted. Public settlement aggregates are not GPU-only payments, and point-in-time leased GPU counts cannot serve as matched billed hours. Need model-specific lease resources, duration and attributable paid amount with consistent currency and fee scope. Additional rental-price data cards document public quotes rather than transaction payments. This checkpoint does not claim exhaustive search or global absence of invoices.

## Reproduce

Python 3.12 stdlib only. Source acquisition and extraction:
```sh
python3 data/collection_32/capture_sources.py /workspace/ai-compute-collection/revenue32_cache
python3 data/collection_32/build_revenue_evidence.py /workspace/ai-compute-collection
python3 data/collection_32/analyze_revenue.py
python3 data/collection_32/verify_revenue.py --cache-root /workspace/ai-compute-collection
```
Offline research control-plane reproduction rebuilds the four analysis tables from frozen evidence and uses Decimal arithmetic checks. Optional raw-cache verification checks all eleven captured bodies and 25 source spans. Actual invoice prices and measured compute usage remain unresolved. No previous numerical outputs modified.
