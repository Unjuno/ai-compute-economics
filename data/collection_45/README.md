# CP45 — bounded official tariff-source capability audit

Three provider families were audited on **2026-12-08 JST**: AWS Bedrock, Azure OpenAI, and Google Cloud/Gemini. This collection closes the bounded availability audit, not the long-term observation period or a historical-price identification gate.

## Observed results

|Source|Observed scope|What it permits|What remains unproved|
|---|---|---|---|
|AWS Bedrock|Public version index and current `us-east-1` file; 1,106 products/rates|Versioned current list-price capture; retain SKU, complete attributes, units and capture time|Fixed deployed revision, original historical vintage, exact market repricing day, invoice price|
|Azure OpenAI|`Azure OpenAI`: 433 rows; `Azure OpenAI GPT5`: 453 rows; `eastus`, USD, Consumption, no further page for these exact filters|Anonymous forward snapshots with exact meter/SKU/billing metadata|Complete historical archive, contemporaneous availability of old effective dates, fixed model revision|
|Google|Anonymous Catalog probe: JSON HTTP 403; official API docs and current pricing-page context read|Documented access and time semantics; public page context kept separate|No credentialed SKU catalogue or historical tariff acquired; API-key setup remains an access dependency|

The Azure `serviceName='Azure OpenAI'` control returned HTTP 200 and zero rows. Correct `productName` filters returned 886 rows whose observed service is `Foundry Models`. **An empty filter is not a zero price or absence of tariffs.** Units include `1K`, `1M`, `1`, `100`, and time-based units; no wholesale token conversion was performed. Labels and meter scopes must be audited before normalizing.

Google Catalog `startTime`/`endTime` are constrained to one America/Los_Angeles calendar month. Its documented `effectiveTime` lies inside the requested range, or within the last 12 hours when the range is omitted. This does not independently identify the original price-change time. The separate Pricing API documents latest consumption-model prices. Google cloud/Model Garden prices and Gemini Developer API prices remain different service contexts.

## Evidence and rights

`source_receipts.json` contains 16 formal, bounded direct HTTP receipts: URLs, timestamps, HTTP codes, response byte hashes, lengths and limited factual profiles. The final wrong-service filter control followed the initial 15-request run; receipts preserve actual times. Earlier exploratory availability probes are not included in the formal receipt count. Full source bodies are held only in the local acquisition cache and are not published here. No paid inference, paid contract, authentication or credential discovery was used.

Some direct documentation fetches returned an HTML `Site Unavailable` HTTP 403. Official pages were separately read through the web-search retrieval service. This distinction is recorded: direct-fetch failures do not imply that the API is globally unavailable, and web readings without raw bytes do not have a fabricated body hash. The Google Catalog API denial is separately identified by its JSON `PERMISSION_DENIED` response.

`source_evidence.json` classifies each claim as observed, documented, inference or uncertain, with supporting request IDs. Request IDs resolve to canonical source URLs in the receipt file. All three sources retain their terms; public visibility is not treated as a blanket redistribution license. Complete rate catalogues and documentation pages are not redistributed. AWS's informational tariff caveat and Azure's retail-price scope are retained.

## Reproduce and check

Python 3.11+ standard library. No GPU, floating-point rate conversion, network, credentials or external dependencies are needed for the frozen checks.

```bash
python data/collection_45/build_audit.py --check
python data/collection_45/verify_audit.py
# Optional exact raw capture verification:
python data/collection_45/verify_audit.py --cache /path/to/original/cache
```

`build_audit.py` regenerates `summary.json`, `source_capabilities.csv` and `manifest.json` from the frozen receipts and source-linked decisions. `verify_audit.py` does not import the collector or builder; it checks hashes, source links, failure/zero distinctions, units/counts and optional raw extraction. These checks certify recorded arithmetic and structure, not the truth of every document, legal permission or causal identification.

For a **new** availability capture, `acquire_audit.py --cache NEW_DIR --output NEW_RECEIPT.json` refuses existing targets. It makes at most 16 requests, follows no Azure pagination, uses no retries and caps each response at 8 MiB with a 25-second request timeout. A future page link is recorded as incomplete. Do not use it to overwrite this frozen collection. Existing CP01–44 and their conclusions remain unchanged.
