# Dataset status

## Current research status (CP22, 2026-12-06 JST)

See [the final research report](../reports/final_research_ja.md) and [12 unresolved questions](../data/collection_22/unresolved_issues.csv). CP21 contains 289 event/lifecycle records and 16 GPU series. CP22 acquired external TPI history (50 snapshots, only 30 formal weekly), corrected GPU source interpretation and timing, and audited the latest quality-adjustment data bundle. Historical adoption, quality-estimation reproduction and causal identification remain incomplete.

## Earlier v0.3 snapshot

Generated from files in this repository. Dates are source observation/catalog dates, not necessarily price effective dates.

| Dataset | Rows/snapshots | Earliest | Latest |
|---|---:|---|---|
| [GPU observed_index](../data/gpu/observed_index.csv) | 13 | 2026-09-07 | 2026-11-30 |
| [GPU reconstructed_index](../data/gpu/reconstructed_index.csv) | 99 | 2025-01-06 | 2026-11-23 |
| [GPU model_history](../data/gpu/model_history.csv) | 2336 | 2025-01-06 | 2026-11-30 |
| [Current GPU quotes](../data/gpu/latest_quotes.csv) | 1390 | 2026-09-30 | 2026-12-05 |
| [Token catalog snapshots](../data/tokens/) | 2 | 2026-12-04 | 2026-12-05 |
| [BroadRouter archived observations](../data/broadrouter/observations.csv) | 3337 | 2023-01-03 | 2026-11-02 |
| [Curated announcements](../data/events/model_releases.csv) | 23 | 2024-04-18 | 2026-10-17 |

Zero means not collected, not a zero market price. The event list is a non-exhaustive seed. Historical and directly observed GPU series are separate.
