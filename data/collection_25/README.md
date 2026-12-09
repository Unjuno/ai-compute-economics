# Collection 25 — pinned upstream main ancestry and source-fix sensitivity

Parent CP24 b0729d1. This checkpoint addresses a concrete acquisition defect in the path-filtered GitHub commit reconstruction. It adds a parallel first-parent catalogue reconstruction and revised diagnostic analysis, not a provider-effective price history. Prior CP05–24 data and results are preserved.

## Acquisition and definition

Fetched LiteLLM's upstream main HEAD `1b47d9144bc67f860599ef06f625506da8039ed3` into an isolated bare Git repository using a tree-filtered shallow fetch, then extended the fetch back to April 2024. The resulting first-parent graph has 20,546 rows, descending committer timestamps without adjacent inversions, and reaches May 4, 2024, before the first study cutoff. The graph hash, head and exact weekly cutoff boundary pairs are frozen. Select the first commit on this graph whose committer time is at or before each original Sunday UTC 23:59:59 cutoff. Download the catalogue and LICENSE at that exact SHA, reusing previously cached raw bytes only when the SHA matches. Normalize by the same CP05 rules (positive/zero tariffs preserved, invalid negative/nonfinite tariffs quarantined, chat/completion only). Record raw and normalized hashes and license receipts. All 131 normalized hashes verify from 6,276 lossless runs, expanding to 177,457 rows.

The first-parent reconstruction is more appropriate for the state on the *currently pinned main ancestry* than selecting an arbitrary latest file-affecting ancestor by its own committer timestamp. It is NOT historical ref/push observation or a release/deployment/price-effective timestamp. History rewrites, non-monotonic real-world integration/push times and commit clocks can break that interpretation. No source code executed. Full graph and raw source files remain in the collection cache; selected cutoff boundaries and hashes are public. Source MIT licenses retained in CP05.

131 Sunday cutoffs, June 2, 2024–November 29, 2026. Of CP05's selected commits, 85 are on the pinned first-parent chain, 46 are not; only 6 selected SHAs equal the new selected SHA. 117 normalized payloads are nevertheless equal, 14 differ (all 14 old selections off first-parent). Exact 535 key-week differences: 428 legacy-only, 80 first-parent-only, 27 differing tariffs, zero provider/mode/status changes among common keys. Total row-count difference is -348. This is a material version-selection defect; a different SHA by itself does not imply different prices.

## Novita source issue discovered by the reconstruction

Jan 11–18 2026 is the largest matched-index history difference. The first-parent Jan 11 catalogue contains Novita rows not in the CP05 Jan 11 selected state. Review the pinned upstream addition [0575bd2](https://github.com/BerriAI/litellm/commit/0575bd2d1cebb6b829b7103376924bdeb8c7ff61) (committer Jan 9 19:18:06 UTC) and fix [b7c5662](https://github.com/BerriAI/litellm/commit/b7c5662273975708a497de15c375d97b0ab5c8d3) (Jan 13 22:00:19 UTC). Downloaded all four exact parent/child JSON files; 77 positive chat/completion key changes in the fix match both January 11 and 18 weekly endpoint price pairs, provider, and mode, and all 77 were newly added at the same prior pair in the addition commit. Of these, 16 have exact factor 10,000 reductions on both input and output. Others have different large ratios. Example L3-8B-Stheno-v3.2 input/output per million tokens 500 -> 0.05 in source. This is a maintainer-labelled source fix with strong evidence of a scale problem, not verified market price movement. The fix committer date is not the official tariff date. Source records preserved, no backdating.

CP24's 53 exact matched source-fix review rows all remain transferable (both endpoint price pairs match on the new series). 24 explicit incorrect-pricing and 43 broad fix/audit labels retained, plus 77 new Novita fix matches, disjoint from 43. Sensitivity neutralizes selected within-link log price changes at the original matched-key/provider weights, no change to actual raw prices, no reweighting or imputation. The 120-key combined sensitivity does not certify a true corrected market index.

## Analysis and results

Four input mix values 0/50/75/100%, same eligibility and same key/provider/mode match as CP23. 1,048 index rows for two histories, four mixes and 131 dates, including dynamic-basket and matched-key/provider indices, exact provider-composition accounting, and four first-parent fix-neutralization variants at mix75. CP23 matched and dynamic index results reproduced from the legacy inputs. Endpoints (2024-06-02=100, 2026-11-29):

| Index at input75 | CP05 path-selected | Pinned main first-parent |
|---|---:|---:|
| matched equal key | 70.5728 | 46.7064 |
| matched equal provider label | 67.7836 | 59.1606 |
| dynamic equal key | 56.8023 | 56.8023 |
| dynamic equal provider label | 73.1992 | 73.1992 |
| matched provider, inherited explicit fixes neutralized | 76.6944 | 66.9378 |
| matched provider, inherited broad fix labels neutralized | 84.1092 | 73.4093 |
| matched provider, Novita fixes only neutralized | not applicable | 67.8324 |
| matched provider, inherited broad + Novita fixes neutralized | not applicable | 84.1697 |

Dynamic endpoint identity follows from the same first/last basket levels; intermediate paths do differ. Matched links are path-dependent and sensitive to transient source errors. Neutralization changes the accumulation, not historical unit/effective date. The same first-parent January 18 change is -13.5685 log points (provider-balanced) vs -0.8470 legacy; Novita contributes -13.6784 log points. CP24's 67.78 vs 84.11 contrast therefore cannot be taken as a direct estimate of genuine market tariff change.

Re-estimate exactly CP24's ten specified designs, two calendar samples (92 common H100/token weeks and 124 token-only weeks; 76/108 where known tariff windows excluded), four token outcomes, 80 paired history comparisons; 40 additional first-parent fits for Novita-only and combined neutralization. All CP24 legacy results reconcile to tolerance. Each design uses the corresponding lagged outcome for AR1. 0–4-week coefficient sums describe one additional registered org-day count, not identified shocks. Conditional HAC4/HAC8 actual calendar-distance covariance; no p-values or causal confidence intervals. H100 input and events unchanged. Baseline common sample results:

| Outcome | Legacy open−closed | First-parent open−closed |
|---|---:|---:|
| matched provider | -0.206913 | -0.533604 |
| dynamic provider | +0.166788 | +0.327820 |
| inherited explicit neutralization | -0.029335 | -0.356026 |
| inherited broad neutralization | +0.137429 | -0.189262 |
| Novita-only neutralization | not applicable | -0.194439 |
| combined neutralization | not applicable | +0.149902 |

Units log percentage points per additional unique organization/day, under broad count definition and baseline linear time control. The sign is sensitive both to history and source-fix treatment. No causal direction or response lag identified. Month-end and Friday series, TPI comparison and quality analysis still use CP23 frozen history; not silently replaced by CP25. Use explicit provenance when comparing them.

## Reproduction

With already captured local cache:
```sh
python3 data/collection_25/collect_first_parent.py /workspace/ai-compute-collection/upstream_first_parent_cache
python3 data/collection_25/review_novita_fix.py /workspace/ai-compute-collection/upstream_first_parent_cache
OPENBLAS_NUM_THREADS=1 python3 data/collection_25/compare_history.py
OPENBLAS_NUM_THREADS=1 python3 data/collection_25/verify_history.py --cache /workspace/ai-compute-collection/upstream_first_parent_cache
```

The acquisition cache contains `graph.git`, `first_parent_graph.txt`, `raw/`, and `commit_review/`. Graph acquired by `git fetch --filter=tree:0 --shallow-since=2024-05-15T00:00:00Z --no-tags origin HEAD_SHA`, then fetch same SHA with `--shallow-since=2024-04-01T00:00:00Z`; `git log --first-parent --format='%H %ct %P' HEAD_SHA`. Verify exact frozen graph hash before use; a different shallow boundary or rewritten head is not a matching cache. Collect missing raw snapshots with optional LO HI indexes in chunks, then finalize. Captured cache is the reference. Public committed files suffice for `compare_history.py` and `verify_history.py` without cache; cache option checks full original graph and raw receipts. Tested Python 3.12.3 / NumPy 2.2.6, CPU float64, one BLAS thread; source normalization uses existing CP05/Python stdlib code. Use research control plane to run current and earlier numerical validation together. Independent verifier checks both histories' normalized hashes, cutoff inequalities, all 535 key differences, 53 transferred and 77 newly reviewed pairs, 1,048 index rows, 80 paired and 40 additional lag fits with QR/calendar-distance HAC4/8. Full graph/raw receipts optional. Analysis code not a provider-invoice or historical-push verification.
