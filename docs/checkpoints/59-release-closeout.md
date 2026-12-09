# CP59 — Public retrospective release closeout / 公開版の完了と引継ぎ

2026-12-10 JST | Version **CP59-publication-closeout**  
Scientific edition: CP55, 2026-12-09. No changes to the frozen research inputs, numerical outputs or source code are part of this closeout.

[日本語概要](../../README.ja.md) · [English overview](../../README.md) · [Public figures and exact data](../../publication/FIGURE_GUIDE.md) · [Reproduction](../REPRODUCING.md) · [Citation](../../CITATION.cff)

## 1. What is complete / 完成範囲

This is a bounded, reproducible exploratory research package, not a causal identification or a real-time trading forecast. The retrospective scientific questions are closed for the fixed evidence available. Do not continue re-selecting models, periods or event categories to obtain significance.

| Evidence | Fixed result | Interpretation limit |
|---|---|---|
| Historical market panel | 131 weekly slots, 2024-06-02–2026-11-29; 127 observed slots per GPU series | Catalogue and quote proxies, not paid prices |
| Catalogue measurement sensitivity | Raw endpoint 59.1606; adjusted sensitivity endpoint 84.1267 (initial 100) | Neither series is certified quality-adjusted expenditure |
| Release-window comparisons | A100 −0.56 → +3.66 pp; H100 −2.17 → +1.96 pp, same 20 open-only and 23 closed-only anchor weeks | All 112 post windows have subsequent registered events; no causal effect identified |
| Retrospective forecast comparison | 65 common weeks; zero-change M0 has the lowest MAE of M0/M1/M2 for all three series | Fixed later-captured vintage; no real-time forecast validation |
| Conditional simulations | Reproducible synthetic sensitivity and joint-claim diagnostics | Not certified real-market power or error-control guarantees |
| Public research presentation | Four figures with exact CSV inputs, source pins and independent arithmetic/export checks | Reproduction is not peer review |

根拠：[CP29](../../data/collection_29/README.md)、[統合報告](../../reports/final_historical_synthesis_ja.md)、[CP54f](../../research/event_mix_2027/README.md)、[予測評価](../../reports/forecast_retrospective_complete_ja.md)。上記は既存結果の要約であり、新しい推定ではない。

## 2. Reproduction and verification / 再現と検証

Use Python 3.12, Node.js 22, pinned dependencies, CPU binary64, full Git history. The quick offline figure checks after environment setup are:

```sh
python -m publication.build --check
python -m publication.verify
```

The full workflow additionally checks the frozen history, numerical outputs, separate legacy pipeline, and CP56–58 operational rehearsals. Base commit `d378801d3a60cacc6d33f5bbe5b2c5c295281a38` passed all three CI jobs, [run 48385179312](https://github.com/Unjuno/ai-compute-economics/actions/runs/48385179312). This closeout itself requires an all-green CI run on its own exact commit. Cite the actual immutable commit rather than a moving main branch. No DOI, formal peer review, external independent replication, GitHub Release object, or archival deposit is asserted.

CP56 synthetic nonempty-cache rehearsal, CP57 archive transport, and CP58 weekly coordinator are implemented and tested. The CP58 report records the four archived ad-hoc receipts replayed with current collectors. The private raw materials are not part of the public reproduction package, so an outside reader cannot independently reproduce that private-source check from Git alone. See [CP58](../../research/weekly_operations_2027/README.md) and [private archive scope](../../research/private_archive_2027/README.md).

## 3. Source rights / 権利と公開範囲

Original software: MIT. Upstream data and adaptations retain their documented rights. In particular, Coin Metrics Community Data: CC BY-NC 4.0; GPU Economy and BroadRouter compilations: respective CC BY 4.0 and attribution; LiteLLM snapshots: preserve the upstream MIT notice. The distinct 500.farm series is not covered by the GPU Economy compilation license. The historical BroadRouter raw JSON also retains upstream provider-page excerpts; compilation licensing does not itself clear those excerpts for reuse. Refer to [source notes](../sources.md), [CP36 notice](../../data/collection_36/NOTICE.md), collection-specific notices and the figure guide. Do not assume that a public Git repository supplies blanket permission for commercial reuse or unrestricted redistribution.

This closeout adds no original provider bodies, archive bytes, credentials or third-party datasets. It records existing documented rights; it is not a legal audit of every original source or historical Git object. Any additional redistribution beyond documented permissions must be assessed separately. Keep private acquisition archives out of public Git.

## 4. Handoff / 引継ぎ

The public retrospective package is the finished deliverable for this stage. Separate future observations remain pending: 52 planned weekly labels 2026-12-13–2027-12-05. The existing enabled weekly task was checked on 2026-12-10; first run scheduled 2026-12-15 around 08:00 JST, with no past runs at that check. Do not add a duplicate task or change its schedule. Follow [prospective operations](../prospective_operations_ja.md) and CP58 staging/verify-copy instructions, preserving immutable observations and checking actual private-storage persistence before publication of permitted summaries.

The four-week pilot, prospective definition freeze, pre-issued predictions and year-end assessment require future evidence. Neither a synthetic test nor a prior ad-hoc capture counts as a scheduled success. Production forecasts stay disabled until the specified gates are met. Causal identification, paid-price and quality-adjusted cost measurement are distinct unfinished research questions, not release blockers for the bounded retrospective package. No new collection, live request, or prediction is made in this closeout.

**終了条件:** 公開版の範囲を固定し、README・引用情報・実行状態・引継ぎを一致させ、対象コミットの全3 CIジョブ成功を実際に確認する。今後の観測は別計画であり、現時点の分析を追加する条件ではない。
