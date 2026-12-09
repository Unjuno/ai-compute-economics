# Research corrections through CP22

## CP22 — final source audit (2026-12-06 JST)

1. CP20 spans 14 developers, not 15. The 40 underlying event records are unchanged.
2. Withdraw the CP19 verified-transaction wording: pinned exporter code uses machine-level offer prices, and pooling is a weighted mean of stratum medians, followed by time averaging. Treat as a rented-machine offer-price proxy; rental occupancy is not processor utilization.
3. GetDeploying pre-transition weekly rows are Monday observations; later rows are within-week aggregates. CP21 Sunday labels cannot establish Sunday observation or a precise post-release lag. Retain numeric files with this explicit restriction.
4. External TPI history is now acquired. Current arithmetic passes, but early irregular backfills, historical composition and correction booking must be audited before event analysis.
5. Quality-adjustment research and latest data bundle exist and were acquired. Internal checksums pass; the retrieved ZIP lacks the full estimation code/build environment claimed for standalone reproduction. Separate public capability-estimation code is partial.

See [the final report](../reports/final_research_ja.md) and [audits](../data/collection_22/README.md). None of these checks identifies a causal effect.

## Earlier corrections since v0.2

1. Acquired the complete GPU and API archives. Original 112 GPU rows and 16 token
   examples all matched, including before/after archive URLs. A selected subset
   remains a selected subset even when its values are verified.
2. Expanded the five-event seed to 23 primary-source verified weight releases.
   One model-card date and two separate API-only events retain distinct meanings.
3. Fixed the collector stopping on rounding differences: 27 GPU rows have a minimum
   up to 0.005 USD above the cent-rounded median. Preserve and flag; do not alter.
4. Retained raw bytes, not only hashes, and repeat raw-to-normalized transformations.
5. Added complete timestamps, source/provider follow-up flags, right-censoring,
   input-share scenarios, date ±1 day, and 28/42/56-day window sensitivities.
6. Replaced a fixed open-week cutoff with the source's UTC week.
7. Separated endpoint comparisons from intervals definitely after a release.
   A matched official o3 price-effective date can resolve its interval uncertainty.
8. Kept the current 4,416-row LiteLLM snapshot separate from historical observations.
9. Flagged a potentially prelaunch Haiku tariff, preserved it, and tested exclusion.
   This is not a confirmed extraction error.

Source agreement and correct arithmetic do not prove every provider price was
available to purchase. Full original-page rereading and SkyPilot-commit verification
remain outside this checked scope.

Earlier claims about other data providers or advertised maximum histories are not
inputs to these results. In particular, this repository does not claim to have
obtained or verified Ornn paid histories.
