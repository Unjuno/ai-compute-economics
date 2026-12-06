# Collection 07 — pinned model card date evidence

Retrieved 102/102 developer-linked model cards at their exact Collection 06 revision hashes on 2026-12-06 JST. The raw cards are cached in /workspace/ai-compute-collection/model_card_cache, not redistributed. Source URLs, byte counts, revision and SHA-256 receipts are frozen here.

The date detector identifies explicit dates on lines with release-related terms. It is a narrow candidate detector, not a guarantee of complete extraction, and does not establish when weights became public. Seven mentions were manually reviewed: four IBM Granite model cards explicitly label release dates (Granite 3.1 2B and 8B: 2024-12-18; Granite 3.2 2B and 8B: 2025-02-26), consistent with Epoch AI source dates; the other three concern evaluation data, tutorial publication or benchmark context. Grouping the four models by family/date yields two source-reported release events. Do not silently treat the 95 other cards as evidence of missing release dates.

Run `python3 data/collection_07/collect_model_card_dates.py CACHE_DIR` to retrieve pinned raw cards and regenerate candidate date records; the reviewed evidence CSV is a separate human-reviewed layer. This is a release-date evidence supplement, not historical public-access verification; no change to the canonical 55-event ledger yet.
