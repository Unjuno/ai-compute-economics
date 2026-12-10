# AI Compute Economics

**AI計算資源価格・モデル公開・Bitcoinネットワークの関係を、出典と再現コードから検証する研究。**

[English](README.md) · [図表ガイド](publication/FIGURE_GUIDE.md) · [再現手順](docs/REPRODUCING.md) · [研究索引](research/README.md) · [引用情報](CITATION.cff)

LLM APIの料金カタログとGPU貸出オファーは、モデル公開の前後でどう変わるか。BTC価格とハッシュレートを加えると、予測は改善するか。このリポジトリは、測定対象・欠測・取得時点・計算過程を保存し、その問いに答えられる範囲を明示します。

**公開版の完了：CP59、2026年12月10日。** 科学的な分析結果・図表は2026年12月9日のCP55固定版を維持し、CP56–58で運用の事前準備を整備しました。[公開範囲と引継ぎ](docs/checkpoints/59-release-closeout.md)。 限定した回顧研究と公開用の図表・説明を完成させた版です。成果は[PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1)を通じて既定の[`main`ブランチ](https://github.com/Unjuno/ai-compute-economics)へ統合済みです。検証に必要な過去のコミット履歴も保持しています。[完了記録](research/forecast_completion_2027.json)／[公開整備の記録](docs/checkpoints/55-publication.md)。


**最終統合版（CP69、2026年12月10日）：[成果・根拠・終了条件](docs/checkpoints/69-final-supplement-closeout.md)。** CP55の凍結研究と図表を維持し、CP60〜69で外部価格測定、推論費用、人工運用シナリオの検証を追加した版です。限定した回顧・探索研究はここで完結し、実測・前向き評価の未確定部分を別に残します。

## 1. 本論：分かったことと、未確定のこと

| 問い | 結果と限界 |
|---|---|
| 過去の価格指標はどう動いたか | カタログ感度指数・GPU提示価格代理値・BTC価格・ハッシュレートの履歴を再現できる。ただし測定対象が異なり、欠測と取得方式の境界がある。 |
| オープンモデルの公開は、クローズドモデルよりGPU価格を下げたか | 同一標本でも、直前期間を差し引くと群間平均差の符号が逆転する。イベントの重なりや構成変化があり、因果効果は識別できていない。 |
| ハッシュレート追加で予測は改善したか | 同じ65評価週では、追加モデルは3系列すべてで「変化ゼロ」予測に負けた。後から取得した履歴による回顧比較である。 |
| 将来の検証まで完成したか | 人工実験と再現・検証ソフトウェアは完成。前向き評価の最終仕様、事前発行した予測、将来結果の評価は未完了。 |

根拠：[歴史分析の統合報告](reports/final_historical_synthesis_ja.md)、[研究全体の報告](reports/final_research_v2_0_ja.md)、[予測評価の回顧研究完了報告](reports/forecast_retrospective_complete_ja.md)。以下では、保存値に基づく記述結果と人工実験を区別します。

### 1.1 価格とネットワーク指標の履歴

![tokenカタログ感度指数、H100・A100の貸出中オファー価格代理値、BTC価格、ハッシュレートを4面で表示。GPUの欠測と取得方式境界は線で接続しない。](docs/figures/market_history.svg)

対象は**2024年6月2日〜2026年11月29日の131週**です。token感度指数は100から84.13へ変化しました。GPU価格は1 GPU・1時間当たりUSDで表示し、各GPUの観測は127週、欠測は4週です。GPUの実線・破線は取得方式を区別します。BTCは日次終値の週平均、ハッシュレートはネットワーク推計値の週平均です。

このtoken系列は品質を固定した実支払価格指数ではありません。GPUも請求書価格や固定構成指数ではありません。token軸は80始点であることを明示し、他の水準軸はゼロ始点としました。時系列を並べただけでは、採掘設備がAI供給に転用されたとは判断できません。[CP36の定義](data/collection_36/README.md)／[Coin Metrics出典・条件](data/collection_36/NOTICE.md)。

[SVG](docs/figures/market_history.svg) · [PNG](docs/figures/market_history.png) · [CSV：欠測を含む655行](publication/tables/market_history.csv)

### 1.2 モデル公開前後の比較

![同一のopen_only 20週・closed_only 23週で、直前期間を差し引くとA100・H100とも総価格の群間平均差が負から正へ変わる。](docs/figures/release_windows.svg)

比較する標本は、前後の両期間がそろう**open_only 20アンカー週、closed_only 23アンカー週**で固定しました。事後はアンカー週の変化と続く4週の変化、事前は直前5週の変化です。「open_only群平均からclosed_only群平均を引いた差」は、事後のみから事前差引後へ、**A100で−0.56→+3.66ポイント、H100で−2.17→+1.96ポイント**に変わります。

これは記述統計であり、因果効果や独立したイベントの推定ではありません。比較全体で事後窓を持つ112アンカーのすべてに、別の登録イベント群が重なります。図の総変化は、貸出状態内の価格寄与と貸出状態の構成寄与に分けています。この合成代理値は図1の「貸出中オファー」系列とは定義が異なります。信頼区間は新たに推定していません。[CP54fの方法と限界](research/event_mix_2027/README.md)。

[SVG](docs/figures/release_windows.svg) · [PNG](docs/figures/release_windows.png) · [CSV：12比較値](publication/tables/release_windows.csv)

### 1.3 予測誤差：単純な基準を超えたか

![token、H100、A100のすべてで、平均絶対誤差は変化ゼロ予測M0が最小。ハッシュレート追加M2はM0を上回らない。](docs/figures/forecast_errors.svg)

**2025年7月6日〜2026年11月29日の共通65週**を比較しました。M0は週次変化ゼロ、M1は切片・目的系列の週次対数変化の2週ラグ・BTC価格の週次対数変化の2週ラグを使います。M2はハッシュレートの週次対数変化の2週ラグを追加します。訓練に使うのは対象週の2週前までで、適格な訓練行が最低52必要です。

| 系列 | M0：変化ゼロ | M1：BTC基準 | M2：ハッシュレート追加 |
|---|---:|---:|---:|
| tokenカタログ感度 | **0.0516** | 0.2346 | 0.2462 |
| H100貸出中オファー | **3.5793** | 3.6916 | 3.7277 |
| A100貸出中オファー | **3.6623** | 3.7460 | 3.7286 |

単位は**対数変化の百分率ポイント（log pp）**で、小さいほど良い値です。ドル建ての価格誤差ではありません。パネル間の縦軸尺度は異なります。A100ではM2がM1を僅かに上回りますが、M0には負けます。過去の各時点で入手可能だったデータを再現した検証ではなく、この棒グラフから統計的有意差も主張しません。[CP54h](research/forecast_power_2027/README.md)／[CP54k](research/forecast_claim_2027/README.md)。

[SVG](docs/figures/forecast_errors.svg) · [PNG](docs/figures/forecast_errors.png) · [CSV：9個のMAE](publication/tables/forecast_errors.csv)

### 1.4 人工実験：二条件を同時に検出できるか

![M1とM0の両方への改善を人工的に加えた実験。5・10・20%シフトで二条件を同時に通過する割合を示し、点ごとのWilson区間を付す。](docs/figures/claim_detection.svg)

「M2が有用」という市場ごとの主張には、**M1への改善とM0への改善の両方**が必要です。図はCP54kの事前に固定した主設定`pooled4`と、周辺閾値を使うintersection-union手順を表示します。各設定で**8,000個の採用済み人工標本**を用い、46暦週位置のうち最初の40適格週を選択します。二つの損失差に、各系列の歴史的M0誤差の5・10・20%に当たる値を等しく加えます。

10%設定で両比較を通過する割合は、**token 0.5625%、H100 61.6%、A100 21.7375%**です。誤差棒は点ごとの95% Wilsonモンテカルロ区間であり、全不確実性や同時被覆を表しません。元プールの平均をゼロにしても、適格週の選択後に条件付き期待損失差がゼロとは保証されません。そのため、シフト値を現実の真の改善量や実市場の検出力と同一視しません。[解釈の訂正記録](research/forecast_claim_2027/interpretation_addendum.json)／[詳細](research/forecast_claim_2027/README.md)。

[SVG](docs/figures/claim_detection.svg) · [PNG](docs/figures/claim_detection.png) · [CSV：同時通過数・割合・区間](publication/tables/claim_detection.csv)

### 追加研究CP60：外部データによる価格測定の再検証（2026年12月10日）

[外部データ測定ブリッジ](research/measurement_bridge_2027/README.md)を追加。公開Zhuデータ21,791料金行、85/85 payload hashを検証。2025年1月～2026年7月の共通月ラベルで、本研究感度指数−3.22%、外部対応モデル指数−10.30%、外部品質調整指数−52.80%。原データから独自対応キー連鎖・9品質回帰を計算し、共通品質範囲への限定で品質係数が逆転することも確認した。実効料金・タスク費用・モデル公開の因果効果は別の測定問題。CP55の凍結図表は変更しない。

### 追加分析CP61〜65（2026年12月10日）

- [CP61：価格構成・品質支持の分解](research/measurement_decomposition_2027/README.md)
- [CP62：公開付近の料金と観測開始の分離](research/release_observation_2027/README.md)
- [CP63：GPU市場への伝播・時間差](research/market_transmission_2027/README.md)
- [CP64：需給構造の条件付き識別](research/structural_identification_2027/README.md)
- [CP65：タスク費用の単位とレンタル閾値](research/inference_cost_bridge_2027/README.md)

CP65は外部費用代理値821行を単位監査。入力:出力3:1、キャッシュなしの仮定請求額への尺度換算は4倍（固定比率の相対指数は不変）。7月の選択82行で料金順位とタスク費用代理値順位は3,321組中551組逆転。open_weightsフラグ付き183キーのレンタル費のみの損益分岐処理量中央値は、空き提示価格でH100 346.73、A100 129.24 output token/支払GPU秒。実測速度・適合性・実請求・利益率ではない。CP55固定図表と前向き評価ゲートは不変。

### CP66：実測推論性能とレンタル費用（2026年12月10日）

[ベンチマーク費用ブリッジ](research/benchmark_cost_bridge_2027/README.md)：Lambda H100/A100の24対応構成、Winder.AIのH100各15セル×2回、SpheronのH100 9負荷測定。2024年のLambda処理量を固定し、2026年の空き提示価格を適用すると、H100は全24構成で高速だがレンタル費/出力tokenが低い構成は4月20/24、7月0/24。Winder vLLMでは報告時間単価$3.49/hで同時要求1→50によりレンタル費は$6.457→$0.263/百万出力token。高負荷でも7月の10名称対応API料金を満たすのは支払時間に対する稼働割合100%で7件、25%で2件。外部実測処理量と歴史価格のシナリオ比較であり、自前のGPU測定、実請求、固定品質での比較ではない。6出典ファイルの版・ハッシュを固定。

### CP67：遅延の同時制約とレンタル費用境界（2026年12月10日）

[遅延制約別費用分析](research/slo_cost_frontier_2027/README.md)：Winderの丸め済みnearest-rankパーセンタイルからTTFT・応答完了時間の同時適合件数を部分識別。両p99が制約内でも確定するのは観測200件中196件以上であり、99%の同時適合や将来保証ではない。比較可能14反復構成、4遅延条件、3価格、4稼働割合、4起動償却条件で1,488適格費用を計算。報告$3.49/h・稼働割合1・起動償却後のFP16最小worst-repeat上限費用/千適合要求は厳格(100ms/2秒)$1.646、対話(300ms/2.5秒)$0.205、緩和(1.5秒/4秒)$0.069。7月の10名称対応API料金への条件付き十分比較は0/5/7件。新規GPU実行、将来SLO・同等品質・実請求ではない。

### CP68：確率的到着・待ち行列と費用モデル（2026年12月10日）

[待ち行列費用モデル](research/queue_cost_model_2027/README.md)：CP67の閉ループ容量基準を用いた480合成シナリオ、3,840試行。平均10要求/s、仮想vLLM流体型・上限50・容量曲線では別検証seedの緩和遅延同時適合率がPoisson 100%対周期バースト44.60%。同期一括型は30.58%対15.10%。96選定条件中50選定、46が別検証全seedで適合、厳格条件は選定4件中0件。実際のスケジューラ・需要・GPU実測・将来SLO・請求ではなく仮想モデルの感度。全試行の圧縮結果、可読summary、独立明示キュー再計算を保存。

### CP69：最終GPU台数・API退避感度

[最終台数調整モデル](research/fleet_cost_closeout_2027/README.md)：CP68と同じ到着系列で15仮想運用方式、360シナリオ、2,880試行、1,440費用・遅延選定条件。API適合率95/99/100%の仮定によって選定が変わる。平均10要求/sの周期バーストでは1GPU+API退避が16.06%を外部に振り分け、外部95%仮定で別seed最低適合率99.13%。冷起動39.6秒は10秒の高需要期より長く、初期高需要期には容量追加できない。実API遅延・実運用・請求を測定した結果ではない。[最終統合報告](docs/checkpoints/69-final-supplement-closeout.md)。

## 2. 再現と利用

### 最短の図表再現

Python 3.12と固定した依存パッケージを使います。取得と環境構築の後は、保存済み入力だけで再現でき、GPUやAPIキーは不要です。

```sh
git clone https://github.com/Unjuno/ai-compute-economics.git
cd ai-compute-economics
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python -m publication.build --check
python -m publication.verify
```

最初の検査は一時ディレクトリに再生成し、画像・CSV・出典記録・manifestのバイト一致を要求します。次の検査は生成コードを読み込まず、入力と表示値の対応、ハッシュ、SVG・PNG構造、公開資料のリンクを独立に確認します。実装前提はPython 3.12、Matplotlib 3.10.8、Agg、同梱DejaVu Sans、CPU binary64です。[変換・単位・不確実性](publication/FIGURE_GUIDE.md)／[入力と成果物のハッシュ](publication/manifest.json)。

研究全体の再現にはNode.js 22と完全なGit履歴も必要です。[全手順](docs/REPRODUCING.md)を参照してください。CIは公開図表`publication`、凍結研究`frozen-research`、従来処理`reproduce`を分け、対象コミットで全ジョブの成功を要求します。計算の一致は、因果識別や将来の予測成功を証明するものではありません。

### 応用・転用例

| 分野 | この成果物を使える場面 | 追加で必要な情報 |
|---|---|---|
| 経済計測・産業組織 | カタログ価格・構成変化・イベント期間を区別して比較する | 取引実績、同一条件の価格、因果識別に使える設計 |
| 統計・予測評価 | 単純基準を含む共通期間比較、二条件の同時評価、欠測の影響を確認する | 事前発行した予測と実際の将来結果 |
| システム・研究ソフトウェア | 入力固定、図とCSVの対応、独立検証、CIによる再現を別研究へ移す | 新しいデータの定義・権利・検証条件 |

### 読む順序

| 目的 | 入口 |
|---|---|
| 図の数値と作り方を確認する | [図表ガイド](publication/FIGURE_GUIDE.md)、[4個のCSV](publication/tables) |
| 全研究の根拠を読む | [研究索引](research/README.md)、[データ台帳](research/datasets.csv)、[詳細報告](reports) |
| 元の統合成果を見る | [CP43とダッシュボード](data/collection_43) |
| 再現・検証する | [再現手順](docs/REPRODUCING.md)、[CI](.github/workflows/ci.yml) |
| 完了と未完了を区別する | [機械可読の完了記録](research/forecast_completion_2027.json) |

完了したのは、限定した回顧分析・人工実験による評価診断・公開図表と検証コードです。前向き評価の最終仕様、定期観測、事前発行した実予測、将来結果の評価、実支払価格の測定、公開イベントの因果効果は別の課題です。収集設定や人工実験の成功を、これらの完了に読み替えません。以前の更新履歴型READMEは[公開整備前のコミット](https://github.com/Unjuno/ai-compute-economics/blob/921323d420c3eec4e300b6a27ad139e8153295ef/README.md)に保存されています。

### 引用と権利

[CITATION.cff](CITATION.cff)と実際に使用したGitコミットを記録してください。DOIや査読済み論文の存在は主張していません。独自ソフトウェアは[MIT](LICENSE)ですが、外部データとその派生物は各出典の条件を引き継ぎます。Coin Metrics Communityデータと派生物は**CC BY-NC 4.0**です。GPU Economyの条件を、別の500.farm由来系列へ一括適用することもできません。[出典一覧](docs/sources.md)、各コレクションの通知、[図表ガイド](publication/FIGURE_GUIDE.md)を確認してください。

## 3. 次に考える問い

この研究を意思決定に使う前に、提示価格・実支払価格・固定品質価格のうち、どれを測定する必要があるでしょうか。
