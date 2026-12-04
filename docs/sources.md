# Sources, provenance, and attribution

The [dataset status](status.md) is generated from the files currently checked in.
The [independent audit](../verification/SOURCE_AUDIT.md) refers to the frozen initial
publication snapshot. Collection timestamps, source timestamps and price-effective
dates are different concepts.

## GPU Economy — CC BY 4.0

[Public data](https://gpueconomy.com/data) ·
[Methodology](https://gpueconomy.com/methodology) ·
[Index receipts](https://gpueconomy.com/price-index/reproduce)

Credit **GPU Economy** for its compilation, normalization and index construction;
credit [SkyPilot Catalog](https://github.com/skypilot-org/skypilot-catalog) for the
historical source data and the original providers for individual listed quotes.
The publisher offers its compilation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

| Source | Repository output | Treatment |
|---|---|---|
| [price-index.csv](https://gpueconomy.com/price-index.csv) | data/gpu/observed_index.csv | Direct index, original CSV bytes |
| [price-index-history.csv](https://gpueconomy.com/price-index-history.csv) | data/gpu/reconstructed_index.csv | Separate SkyPilot reconstruction, original CSV bytes |
| [history.json](https://gpueconomy.com/history.json) | data/gpu/model_history.csv | Flattened model × source × week observations |
| [prices.csv](https://gpueconomy.com/prices.csv) | data/gpu/latest_quotes.csv | Current quote panel, original CSV bytes |

The initial snapshot has 99 reconstructed H100 weeks, 13 direct H100 weeks (12 final),
2,336 model-week rows, and 1,389 current quotes. Individual current quotes have
different last-checked dates. Current quotes are not a synchronous transaction tape.
The direct model-history panel can begin on 2026-08-31; the guarded direct H100 index
begins on 2026-09-07. Keep their populations and the two index bases separate.

Raw bytes are compressed without modification in data/gpu/raw and named by SHA-256.
The collector supplies the identifying User-Agent requested by the source's data page.
Manifests distinguish live HTTP collection from import of previously downloaded bytes.
The latter is the initial GPU/BroadRouter import; original URL retrieval receipts are
preserved in verification/source_manifest.json. Prices use USD per GPU-hour, subject
to the source's bundled-service scope; they are not resale prices or invoices.

## BroadRouter / BroadNet — CC BY 4.0 compilation

[Dataset and method](https://broadrouter.com/data/llm-api-price-history/) ·
[JSON](https://broadrouter.com/data/llm-api-price-history.json) ·
[CSV](https://broadrouter.com/data/llm-api-price-history.csv)

Credit **BroadRouter / BroadNet** for its archive extraction and compilation, the named
API providers for their factual tariffs, and **Internet Archive** for the captured pages.
The initial compilation (built 2026-11-15) contains 3,337 observations spanning
2023-01-03 to 2026-11-02, from 308 used archived snapshots and 11 providers.
A further 109 fetched snapshots were skipped; source records retain the reasons.

The normalized data/broadrouter/observations.csv preserves capture identity, provider,
API series, currency, prices, promotional/anomaly flags, units, and original/archive
URLs. It omits provider-page quote excerpts. The content-addressed raw JSON retains the
publisher's original fields, including those excerpts, for reproducibility.
**The compilation license does not relicense providers' page text, trademarks, or
model weights.** Source attribution must accompany reuse.

Rows are archived quotes, not known effective-date changes. The 580 raw
provider/API-name combinations are not 580 independently verified base models.
USD, EUR, promotions, flagged extraction anomalies and zero prices remain identifiable.
The independent audit checks all JSON/CSV rows and recomputes the published change
inventory; it does not independently reread every original Wayback page.

One Haiku 3.5 observation predates its official API availability. It remains flagged
for interpretation and has an explicit exclusion sensitivity; it is not labeled a
proven extraction error. See the audit for the precise record and primary references.

## LiteLLM catalog — retained upstream MIT notice

[Source catalog](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json)

Only the public catalog and its root license are fetched; LiteLLM code is not installed
or executed. Prices are normalized to USD per million input/output tokens.
The source commit, timestamp, exact license notice, raw bytes and normalized snapshot
are retained in data/tokens. Collection rejects an unexpected license rather than
silently assuming the same terms.

The initial snapshot has 4,416 chat/completion catalog entries. This count includes
aliases and hosts and is not a model count. A catalog commit timestamp is not a
tariff-effective timestamp. Optional Git-history backfill is a separate feature and
is not the source of this release's historical findings. Provider terms and trademarks
are not relicensed by the catalog's license.

## Announcements and independently verified price dates

[data/events/model_releases.csv](../data/events/model_releases.csv) records 23 selected
open-weight events with primary URLs, event type, date precision, license notes and
verification notes. Llama 3.3 uses an official model-card release date, distinct from
an independently timed announcement. The list is deliberately not described as complete.

[other_announcements.csv](../data/events/other_announcements.csv) keeps two announcements
with verified API availability but no corresponding weight release verified from those
announcements. Their exclusion does not establish that the weights are unavailable.

[price_changes_verified.csv](../data/events/price_changes_verified.csv) separately records
the o3 tariff change confirmed by an official provider announcement. Effective dates
are used only for matched provider/name and before/after price values. They do not
overwrite the observed capture timestamps.

Only factual metadata and original annotations are redistributed; no model weights or
full announcement text. Original project annotations may be reused under CC BY 4.0;
linked source materials retain their own terms.

## Original pilot and excluded sources

The v0.2 manual pilot remains frozen in data/pilot and analysis/results, including its
own five-event seed. All 112 GPU rows and 16 selected token examples were reconciled
against original data. Selected examples are not representative frequency estimates.

Paid or restricted datasets are not mirrored. An unavailable history is not estimated
or filled with synthetic values. No claim about a paid provider's historical coverage
is made without verifiable documentation. None of these data providers is affiliated
with this project.
