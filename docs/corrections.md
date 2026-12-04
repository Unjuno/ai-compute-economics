# Corrections and improvements since v0.2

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
