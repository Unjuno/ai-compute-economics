# CP69 — Integrated supplement closeout / 最終統合報告

2026-12-10 JST | **CP69-supplemental-closeout**. Original retrospective scientific edition CP55 and publication closeout CP59 are preserved; CP60–69 are separate supplemental exploratory analyses. No revision to frozen CP55 values or figures. This is the stopping point for the present research package, not a claim of completed future evidence.

[日本語README](../../README.ja.md) · [English README](../../README.md) · [Research index](../../research/README.md) · [Exact public figures and data](../../publication/FIGURE_GUIDE.md) · [Reproduction](../REPRODUCING.md) · [Citation](../../CITATION.cff)

## 1. 研究の問いと到達点

当初の問いは、モデル公開・計算資源市場・BTCネットワークの関係であり、AIが安価になることを前提とするものではない。追加研究では、価格の測定からサービス費用へ接続する際に必要な条件を順次分解した。結論の符号が変わる仕様も全て保存した。

| 研究段階 | 確認した結果 | 証拠の範囲 |
|---|---|---|
| [CP55・59](59-release-closeout.md) | 2024-06-02〜2026-11-29、131暦週。token raw 59.16、修正感度84.13（基準100）。GPU各127観測週 | カタログ・オファー代理値。支払価格・固定品質ではない |
| [CP54f](../../research/event_mix_2027/README.md) | open-only 20対closed-only 23週、A100群間差−0.56→+3.66 pp、H100−2.17→+1.96 pp（公開前差引の有無） | 重複イベント・構成変化があり因果未識別 |
| [CP54k](../../research/forecast_claim_2027/README.md) | 共通65週、全3系列で変化ゼロM0のMAEが最小 | 後取得の固定ヴィンテージ。M2はA100でM1を僅かに改善、M0には劣る。前向き予測ではない |
| [CP60](../../research/measurement_bridge_2027/README.md) | 外部21,791料金行、85/85 payload確認。2025-01〜2026-07の自研究感度−3.22%、外部対応モデル−10.30%、外部品質調整−52.80% | 異なる母集団・重み・品質定義。同一時点の真値比較ではない |
| [CP61](../../research/measurement_decomposition_2027/README.md) | 同一外部パネルの全観測幾何平均+38.97%、両端共通+2.82%、全月共通+4.78%、隣接月対応−4.03%。品質回帰の終了月147行中119行が開始品質範囲外 | 観測対象の入替・外挿に依存。観測開始/脱落は公開/廃止を証明しない |
| [CP62](../../research/release_observation_2027/README.md) | 初観測1,878 IDのうち224が報告公開月/翌月。1,574は公開日情報なし。共通15月のopen/not-open提示料金差−86.00%、月内品質範囲限定−54.33%（10対10） | 224全件Artificial Analysisラベル、後取得メタデータ。選択標本、品質同等・因果を保証しない |
| [CP63](../../research/market_transmission_2027/README.md) | 共通16月、公開付近観測数とH100価格変化の相関0.628→特定1月除外0.063。A100 0.558→0.507 | 台帳別指標・観測件数・取得方式に依存。安定した先行関係未確認 |
| [CP64](../../research/structural_identification_2027/README.md) | 248機種週・4価格定義。弾力性0.25〜2の仮定で需要シフト符号が一定の週H100 85/124、A100 74/124。正の弾力性全域では29/124、47/124 | 構造モデル内の代数条件。真の弾力性・需要/供給ショック未識別 |
| [CP65](../../research/inference_cost_bridge_2027/README.md) | 出力数フラグ付き82行の3,321組中551組でtoken料金と費用代理値の順位逆転。183 open_weightsキーのレンタル単独閾値中央値H100 346.73、A100 129.24 output token/支払GPU秒 | 入出力3:1仮定、固定品質・実測GPU速度・請求なし |
| [CP66](../../research/benchmark_cost_bridge_2027/README.md) | 外部24対応構成全てH100が高速、固定処理量に2026年空き提示価格適用時H100費用優位は4月20/24、7月0/24 | 2024年ベンチマークの処理量と2026年価格を組み合わせた反実仮想的な費用シナリオ。80GB/契約構成は未整合 |
| [CP67](../../research/slo_cost_frontier_2027/README.md) | 観測200要求で両周辺p99が制約内なら同時適合の保守的下限196。1,488適格費用シナリオ | 周辺分位点からの有限標本の境界。将来SLOや品質保証ではない |
| [CP68](../../research/queue_cost_model_2027/README.md) | 合成3,840試行、選定50/96、別seed合格46/50、厳格0/4。平均10要求/sの仮想流体型で緩和適合100%対バースト44.60% | 実測容量基準に依存する人工需要・処理方式。実運用の検証ではない |
| [CP69](../../research/fleet_cost_closeout_2027/README.md) | 合成2,880試行・1,440選定条件。平均10要求/sの例で単独GPU42.78%、常時2GPU100%、1GPU+API99.13%（API側95%仮定） | 選択した条件・別seed最小値。実API/SLO/請求/オートスケーラの計測ではない |

予測比較の正確な保存値：[forecast_errors.csv](../../publication/tables/forecast_errors.csv)。M0/M1/M2 MAE（log pp）はtoken 0.0516/0.2346/0.2462、H100 3.5793/3.6916/3.7277、A100 3.6623/3.7460/3.7286。M1は自己lag2とBTC価格、M2はそれにhashrate追加。これらの誤差は同じ65評価週、固定ヴィンテージでの値。個別予測の有用性を一般に否定しない。

## 2. 研究全体の論理

モデル公開 → 観測・料金の変化 → GPUの価格・数量 → 処理性能と費用 → 遅延・需要分布 → 運用選択、という経済的経路を検査した。ただしこの矢印は因果的に識別された関係ではない。

**観測事実:** 公開価格と品質尺度、観測対象の入替、異なる市場の価格・数量、外部実測スループット、報告遅延分位点には比較上の制約がある。原資料や公開集計の定義を越えない。

**代数的な結果:** 価格の構成分解、需給の非識別、トークンとタスク料金の尺度、レンタル費用閾値、同時遅延適合の有限標本境界は、各報告の条件の下で成立する。

**条件付き仮説・人工実験:** 弾力性、入出力比率、支払時稼働割合、サービス時間曲線、合成到着、API適合率は実測値と同一視しない。条件を変えれば費用優位が変わることを示す感度分析である。シミュレーション数・検算数は独立実証件数ではない。

**未確定:** 個別モデル公開の因果効果、実請求の市場指数、固定品質タスクの成功・全費用、真の弾力性、実運用の需要とSLO、前向き予測優位、包括的法的監査。未確定をゼロ効果・無価値・完成した実証と読み替えない。

## 3. Publication boundary (English)

The finished deliverable is an auditable exploratory package. Its strongest contributions are the explicit measurement bridge, support and composition diagnostics, negative benchmark comparison, and conditional operating-cost sensitivity, rather than a new causal economic law. The 131-week historical panel and the original four figures remain frozen. CP60–69 distinguish observed catalogue/benchmark records, exact arithmetic identities, descriptive associations and hypothetical operating scenarios. No claim of actual fixed-quality paid prices, identified release effects, live market prediction, deployment recommendation or independent peer review is made.

## 4. 再現・権利・今後の停止条件

CP68 commit `f8057b8da2bef573a003f86a72a95fb69f3db77d` は [CI run 48481699383](https://github.com/Unjuno/ai-compute-economics/actions/runs/48481699383) 全成功を確認。CP69では2回の完全再計算一致、4,320 run/selection検算、96 trace hash、384 CP68一致、32別実装参照計算を実施。最終コミットのCIはそのコミットに対応する実行結果で確認する。元の4図は変更しない。CP62〜69の追加CIは公開保存値・再現検査・限定参照再計算を扱い、外部原資料取得・GPU実行・法的監査・将来の予測を行わない。

公開コードのMITライセンスと第三者データの権利を区別する。[CP59の権利整理](59-release-closeout.md)を継承。Coin Metrics CC BY-NC 4.0、Zhu 2026 [DOI 10.5281/zenodo.22177190](https://doi.org/10.5281/zenodo.22177190) CC BY 4.0 compilation、外部ベンチマークの出典と条件はCP66–67参照。原資料の包括的な再配布許可を主張しない。私的取得アーカイブ、外部生データ、認証情報は今回追加しない。

今後は同じ過去標本の分析を増やすことを完成条件としない。既存の週次観測計画（2026-12-15 JST初回、52回）と4週pilot、前向き定義凍結・事前発行・年間評価は別の研究段階。予定設定は観測実績ではない。CP69で観測計画・発行ゲートを変更していない。本番予測0件、予定週次観測成功0件は保存状態における値。以後の実測評価は新規証拠で行う。公開時には [CITATION.cff](../../CITATION.cff) と利用した正確なGitコミットを併記。独立のGitHub Releaseオブジェクト、DOI登録、査読完了は主張しない。

**完成判定:** 回顧・探索パッケージの対象を固定し、報告・再現手順・引用・実行状態を一致させる。最終版のCI成功を確認できるまでは「最終CI未確認」と区別する。実証上の未解決問題は次の独立研究であり、この版の追加開発条件ではない。
