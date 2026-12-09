# CP38 — facility-level mining-to-AI evidence gate

Bounded, selected primary-disclosure audit, researched 2026-12-08 JST; study event cutoff 2026-11-29. 14 issuer documents, 48 stage/capacity facts, 14 facility or facility-group readiness assessments, 0 causal-ready units. [Japanese report](../../reports/mining_ai_conversion_ja.md).

- sources.csv: official issuer or SEC-hosted document URLs, document date range, locators and access mode. Full source bodies and their hashes were not acquired. Some direct access failed; index excerpts are explicitly distinguished.
- milestones.csv: record IDs, company, site or aggregate, metric/units, stage status, event date range and precision, source ID, paraphrased notes. Snapshots are not start dates; planned capacity is not realized. Rows include overlapping stock and flow measurements; never sum them.
- identification_gates.csv: selected facility/control candidates, not a sample frame. No valid matching regional transaction-price, metered energy or unaffected control panel.
- summary.json: same-metric differences and interval duration only. No conversion-efficiency or causal effect calculation.

Run `python data/collection_38/verify_evidence.py` (stdlib) for exact hash, schema, source reference and independent arithmetic checks. CP38 is separate from the CP36 and CP37 market models. Preserve source terms; factual paraphrases and links only, no original document redistribution.
