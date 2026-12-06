# Collection 10 — reviewed source-reported model availability events

Reviewed official developer-page body text and explicit model-card release dates from Collections 07 and 09. New evidence ledger: 42 event records, including 20 source-reported weight releases, two family/day groups based on explicit model-card release dates, and 20 separate API or hosted availability records. The previous 55 curated open-weight events plus these 22 additions produce 77 records (75 distinct organization/date groups after exact alias normalization); these are a non-exhaustive, purposively reviewed sample, not 77 independent shocks. Existing canonical ledger remains unchanged. Review status and source hashes refer to retrieved primary source statements, not independently observed first availability.

Important date distinctions:
- Mistral Large 4 was initially announced Oct 6, 2026; the Oct 29 announcement reports open weights for an improved revision.
- Inkling 2 Small's Nov 5, 2026 hosted release initially had closed weights. The Nov 12 dated update reports downloadable weights; both events are retained separately.
- Aya Vision visible post date Mar 4, 2025 differs from published metadata Mar 3. Use both in sensitivity analysis.
- Qwen2.5-Math is a distinct family announced on the same day as the existing Qwen2.5 event; same-day shocks cannot be independently identified.
- Gemini previews, limited access, and interrupted API availability are explicitly differentiated. Do not treat early access as public GA.

Run `python3 data/collection_10/verify_reviewed_events.py` to check frozen ledger integrity. Build script reproduces the reviewed decisions from prior frozen receipts, not fresh text review; original bodies remain in the collection computer cache. Evidence notes are original factual summaries, not reproductions of source text. Reuse with source attribution. Remaining task: expand systematic review of all 890 candidates and align event windows with the historical price series; no causal estimate asserted.
