# Checkpoint 03 — bulk data collection

2026-12-06 JST. Parent checkpoint: 1139c9b.

The priority is acquisition, not fitting a model to an incomplete dataset. Collected 30/30 LiteLLM month-end snapshots (42,712 rows), Epoch AI all and notable-model exports (890 and 242 language-domain candidate records in the period), GetDeploying weekly GPU history (17,578 rows), GPU Economy hourly (2,179 rows) and monthly (4 rows). All sources remain distinct. Candidate records overlap prior release events and one another. Do not add these counts to the curated event count.

See [collection directory](../../data/collection_03/README.md), its manifest, and verification script. Exact original GPU CSVs are compressed unchanged; Epoch AI selected factual fields and normalized LiteLLM monthly rows retain provenance to raw sources. Full source files and pinned raw catalog bytes were downloaded to the collection workspace; only the listed selected/normalized data are in the repository.

The original 28 Python tests and canonical pipeline validation passed. The new frozen data integrity checks passed in the collection workspace. GPU history still lacks June–December 2024; source-specific model coverage, full event reconciliation and weekly LiteLLM history remain open.
