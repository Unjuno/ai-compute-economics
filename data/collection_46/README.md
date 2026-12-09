# CP46 — prospective source-vintage capture infrastructure

The collector, fixed schedule specification, and a real **ad-hoc baseline** are implemented. The four-week pilot and 2027 forecast evaluation are **not complete**. No forecast is fitted or scored by this collection, and this module does not activate a scheduler.

The baseline contains three successful source attempts and five exact response bodies captured on 2026-12-08, from 05:20:49 to 05:21:22 UTC (14:20–14:21 JST). AWS contains 1,106 regional rates; Coin Metrics contains seven closed daily labels, 2026-12-01 through 2026-12-07; LiteLLM contains 7,345 catalog keys, including 5,102 dictionary entries with an input/output token-price key. These are source/schema counts, not a market census or a comparability-certified price panel. Exact acquisition intervals and hashes are in the [baseline receipts](source_receipts.json); root-produced normalized facts and independent checks retain the original code/configuration identity. A later collector hardening change never rewrites the earlier receipts.

## Purpose and scope

[Design](design.json), [source decisions](sources.json), and [52 planned week labels](planned_weeks.csv) implement the timing and evidence rules of the [long-term roadmap](../../docs/long_term_roadmap_ja.md). The three initial adapters are:

| Source | What is captured | Scientific limit |
|---|---|---|
| AWS Bedrock, us-east-1 | Current official index followed by its exact versioned regional JSON | The version window, term effective labels, publication date, and actual capture are distinct; no invoice or exact fixed-model identity inference |
| Coin Metrics Community BTC | HashRate and PriceUSD for seven complete UTC days | Daily labels begin the interval; values are interval estimates/daily closes and cannot be known at the labeled midnight. No difficulty, revenue, power, or ASIC-to-GPU estimate is added |
| LiteLLM | Latest file-change commit lookup and JSON at that exact commit | Catalog/alias and committer time, not provider-certified effective tariffs or proof of historical public availability |

Azure and Google capability findings remain in [CP45](../collection_45/README.md); they are not automatically imported as production adapters. GPU price/quantity adapters and normalization of the three primary forecast outcomes remain separate work. Therefore, success of these three collectors does not itself make the original prediction design ready.

## Operational use

Python 3.11+ and its standard library are sufficient. Each receipt records the actual interpreter and platform. No GPU, third-party numerical package, API key, or paid model inference is used. A full attempt is serial and contains at most five public GETs, with no automatic retries. Responses have 1 MiB (BTC) or 16 MiB (AWS/LiteLLM) size caps. The inactivity timeout is 15 seconds; the 45-second elapsed deadline is checked between single buffered reads. An in-progress read can consume up to its socket timeout beyond that threshold. Redirects, unexpected response URLs, and nonallowlisted hosts are rejected.

Run from the repository root; the raw store must be outside the repository:

```sh
python -m src.prospective plan
python -m src.prospective collect --store /absolute/private/capture-store
python -m src.prospective verify --store /absolute/private/capture-store
python -m src.prospective status --store /absolute/private/capture-store

# After the first scheduled week has actually closed:
python -m src.prospective collect --store /absolute/private/capture-store --week 2026-12-13

# After a capture window has actually expired, close missing source slots:
python -m src.prospective close-missing --store /absolute/private/capture-store --week 2026-12-13

python -m unittest tests.test_prospective -v
```

The first `collect` example has no week label and creates an ad-hoc capture; it cannot increase scheduled coverage. `collect` has no backdated-clock option. A requested future/unclosed scheduled week is rejected before any network access. The CLI returns nonzero for a failed or partial source capture, while already-written receipts remain available. An operator must preserve the cache and explicitly persist permitted metadata/data after a run; this module neither pushes GitHub changes nor guarantees execution of later runs.

## Calendar and leakage rules

The 52 scheduled Sunday labels run from 2026-12-13 to 2027-12-05. The first four are 2026-12-13, 2026-12-20, 2026-12-27, and 2027-01-03. Their UTC cutoff is Sunday 23:59:59; request start must be strictly later, and final validated capture must finish within 48 hours of the cutoff to count as on time. For BTC, the observation interval must additionally be fully closed, so the remaining fraction of that last UTC second is not sufficient to accept a daily close.

An input fetched on Monday or Tuesday is available to this research no earlier than its actual validation/capture finish. It cannot support a forecast purportedly issued at Sunday's cutoff. Forecast origins must later be fixed using real input availability, and predictions must be saved before targets become known. Source labels are never substituted for capture time.

HTTP 200 alone is insufficient. Exact AWS version/SKU/currency/region structure, exact LiteLLM commit identity, and BTC asset/date/metric coverage are validated. Missing/null/nonpositive BTC metrics and absent days remain explicit; incomplete coverage never becomes zero or a successful scheduled slot. Unexpected pagination is a failure requiring a separately reviewed acquisition change.

Each attempted request has its own receipt. Repeated identical payloads share one content-addressed blob but retain all request intervals. Coverage counts at most one successful slot per source-week, selecting the earliest complete on-time receipt (hash tie-break). Later successful retries cannot replace the earlier observation silently. Late attempts remain late. `close-missing` appends an explicit missing closure only after the 48-hour window, preserves failed attempts, and does not duplicate closures or mark an already-successful slot missing.

## Evidence schema and units

| Field/quantity | Meaning | Unit or representation | Definition / range / type |
|---|---|---|---|
| `week_label_utc` | Intended observation-week label | ISO calendar date, UTC | One of the 52 registered Sundays, or null for ad-hoc; scalar string |
| `started_utc`, `finished_utc` | Actual local request/attempt interval | UTC ISO timestamp; elapsed time has SI seconds | Timezone-aware clock reads; finish not before start; scalar strings |
| `available_to_analysis_utc` | Earliest validated local availability claimed by this collector | UTC ISO timestamp | Exactly successful attempt finish; null for failure/missing; scalar string or null |
| Source publication/effective/observation labels | Provider-reported fields with different meanings | Original UTC label/interval | Retained separately; absent fields remain null or an empty list; scalar/list |
| `HashRate` | BTC network estimated hash rate | TH/s, non-SI scaled hash attempts per SI second | Source decimal string; strictly positive finite value for complete coverage; scalar |
| `PriceUSD` | BTC daily closing reference price | USD/BTC, non-SI financial unit | Source decimal string; strictly positive finite value for complete coverage; scalar |
| Rate amount and billing unit | AWS or catalog source price basis | Original currency and native unit | Never sum heterogeneous token/image/hour/request amounts; scalar plus categorical unit |
| `bytes`, `body_sha256` | Exact body size and integrity fingerprint | Bytes; 256-bit SHA-256 hex | Nonnegative integer and 64-hex-character string |
| `collector_sha256`, `source_config_sha256` | Capture-time code and source-rule identities | 256-bit SHA-256 hex | Exact archived software/config bytes, not current replacement files |

**Unit check:** elapsed acquisition durations are differences of UTC instants measured in seconds. BTC rate and financial price remain separate quantities; no arithmetic combines TH/s with USD/BTC or native tariff units. These timestamps and units support provenance checks, not an economic conversion formula.

## Immutability, archive, and configuration changes

The private store contains `blobs/<SHA256>.json`, `receipts/<SHA256>.json`, `software/<SHA256>.py`, and `configs/<SHA256>.json`. Complete files are atomically linked into place; an existing path with different bytes raises an error. Raw stores inside this repository, or symlinked store subdirectories, are rejected to protect frozen data and preserve source redistribution boundaries.

`verify` checks receipt and body hashes/sizes, request URL identity and clock order, archived code/config hashes, source rights metadata, and metadata recomputed from captured JSON. The current implementation deliberately refuses a different source configuration rather than silently applying new rules to old captures. Verify such an archive with its pinned configuration in an isolated checkout, and document the version transition. Adding an adapter or modifying units/eligibility does not retroactively change original receipts or source-week definitions.

Integrity hashes do not independently attest the operating-system clock or prove the first time a source became publicly available. A hash-preserving cache plus a later independently observed Git commit offers stronger auditability, but it still does not certify economic truth, historical list-price effectiveness, or causal identification. Raw AWS and source-page bodies are not publicly redistributed by the collector. Coin Metrics CC BY-NC 4.0 and LiteLLM attribution requirements remain in force; see [NOTICE](NOTICE.md).

## H / T / D / C / U

- **H:** After activation, each selected source will provide at least 50 complete on-time snapshots in its 52 scheduled weeks. This is an operational hypothesis, not a prediction-accuracy claim.
- **T:** Four genuinely elapsed pilot weeks, every attempt/failure/missing closure retained, followed by the fixed year of observation. Offline tests exercise tampering, duplicate attempts, future labels, late finishes, null/missing data, interval-close leakage, malformed shapes, size bounds, and version identity.
- **D:** Implementation can pass while pilot/annual evidence is pending. Annual operational PASS requires at least 50 successful slots per source; below-target final coverage is FAIL; before completion it is UNCERTAIN. No CP46 causal or forecast PASS is defined.
- **C:** Access/schema changes, publication delay, catalog alias substitution, partial/paginated replies, timestamp error, or source-rights change can invalidate eligibility.
- **U:** Byte integrity and local acquisition time are measured; first public availability, true tariff dates, market coverage, revision effects, and clock attestation are not independently established. No unsupported combined uncertainty is computed.

Relevant applications span time-series econometrics (past-only information sets), data engineering (immutable evidence and retries), and compute/energy economics (separate financial prices, network work rate, and facility measurements). More data in one layer does not automatically validate the others.

## ERROR CHECK

All 26 initial offline boundary tests pass, and the three actual baseline attempts replay successfully against their five original bodies. The baseline has **zero** completed scheduled weeks and **zero** prospective forecast scores. Independent root-level baseline verification and cumulative repository CI are separate gates; their observed results must be recorded before declaring the checkpoint promoted.

Primary definition references: [AWS price-list files](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api-fetching-price-list-files-manually.html), [Coin Metrics daily PriceUSD definition](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/market/priceusd.md), [Coin Metrics timestamp convention](https://github.com/coinmetrics/docs-website/blob/master/market-data/market-data-faqs.md), and [LiteLLM source catalog](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json). The source-specific URLs and actual versions are preserved in receipts rather than inferred from these moving documentation pages.
