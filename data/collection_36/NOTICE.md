# Coin Metrics attribution and data license

BTC data are **Coin Metrics Community Data**, obtained from the [Community API](https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=HashRate,PriceUSD&frequency=1d&start_time=2024-04-22&end_time=2026-11-29&page_size=10000) on 2026-12-07 at 20:08 JST (11:08 UTC).

The Community API data are provided under [Creative Commons Attribution–NonCommercial 4.0 International (CC BY-NC 4.0)](https://creativecommons.org/licenses/by-nc/4.0/), as linked in the provider's [Free Tier / Community API documentation](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md) and [Community data archive](https://github.com/coinmetrics/data/blob/master/README.md). The repository's software MIT license does not relicense these third-party data for commercial use. Retain Coin Metrics attribution and the applicable data license when reusing this collection's BTC data or adaptations.

`coinmetrics_btc_daily.json` is the original response, without content modification. `source_receipt.json` records its original download name, archived name, URL, capture interval, size and SHA-256. Transformations in this collection include extraction of the two metrics, TH/s to EH/s display conversion, seven-day arithmetic means, calendar-aligned changes, correlations, regressions, event-window context and plots. These are this project's transformations, not provider-endorsed estimates. No provider endorsement is implied.

Other AI input data retain their previously documented source-specific terms. No Blockchain.com API response or Coin Metrics documentation full text is redistributed in this collection.
