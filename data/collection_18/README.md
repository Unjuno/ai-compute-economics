# Collection 18 — broaden model-event scope to closed and open models

User-directed scope correction: **open-weight and closed/proprietary models are both core research populations.** An API service is not synonymous with a closed model. Model family/revision, weights at time of event, and availability stage are distinct dimensions; same-day records are not independent market shocks.

## Acquisition

Retrieved official developer changelog/lifecycle pages from OpenAI, Anthropic, xAI/Grok, Google Cloud, Mistral, DeepSeek and Cohere, plus additional official source attempts. 16 retrieval receipts include redirects, failures and an HTML application shell. Raw source pages and normalized text are retained on the collection computer at `/workspace/ai-compute-collection/api_release_cache`. Only metadata, original factual summaries, hashes, URLs and line-span receipts are published. 97 new records cite locally captured source bytes; 15 cite direct official web reviews without a new raw-body archive. For Google API history, the migrated AI Studio page returned an application shell, so historical entries reviewed through the official indexed changelog are marked web-only; Google Cloud lifecycle/release pages were captured. No source access block was bypassed.

112 new lifecycle records: 111 service/model release or access-stage records and one announcement-only record (Qwen4-Max, no API availability claim). With 30 prior service records: 141 records, not 141 independent model launches. 106 pre-existing open-weight records remain unchanged. New records cover nine organizations. Stage labels distinguish actual API releases, GA, preview, snapshot/alias changes, access expansion, and model-release notes without explicit API-stage evidence. OpenAI's o1, o3, GPT-4.1, GPT-5.1-Codex-Max and subsequent GPT API dates are distinct from earlier hosted release dates. Claude 3.5 Haiku October 22 announcement and November 4 API launch are distinct. Gemini preview/GA, Grok API GA, and enterprise-only models are explicit.

## Weight status and use

- `closed_candidate`: no public weights identified for the relevant revision at the event in this review; operational category, not a comprehensive proof of absence.
- `proprietary_explicit`: source explicitly describes model as proprietary (Qwen3.7-Max, Amazon Nova Premier).
- `open_weight_family`: known open-weight family served by API; exact snapshot correspondence may still need verification.
- `later_open_revision_reported`: initial service before later announced weight availability; same revision equivalence is not assumed (Mistral Large 4, Qwen3.8-Max, Inkling 2 Small).
- `weight_status_uncertain`: no defensible assignment from the current evidence.

The 141 service/model release records comprise 118 closed candidates or explicitly proprietary records (110 organization/date clusters), 15 open-family API records, three later-open-revision records and five uncertain records. The 118 are NOT all independently verified closed weights or new unique architectures. Some events are dated access expansions or updates, and nine Mistral developer release-note records need exact API-stage review. Do not sum the 106 open-weight and 141 service records as independent releases. The original price alignment and CP17 results are unchanged pending cohort-aware rebuild. A separate queue preserves all 284 Epoch API/hosted/limited-access candidates; 85 are linked to new reviewed family contexts, which is not exact variant-level verification.

Reproduce from frozen source cache: `python3 data/collection_18/review_service_events.py CACHE_DIR`. Validate committed files: `python3 data/collection_18/verify_service_events.py` (optional cache directory independently checks full source and span hashes). Source URLs are in the register. Epoch AI data attribution: https://epoch.ai/data/ai-models . No causal findings asserted.
