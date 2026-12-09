# CP60 — 外部データによる価格測定の再検証 / External measurement bridge

2026-12-10 JST。CP59の公開済み回顧研究・図表を上書きせず、新しい外部データによる限定的な追試を追加した。研究の中心はモデル公開と計算資源市場の関係であり、価格下落を事前に仮定しない。ここでは、その研究に必要な価格の測定を改善する。探索的な事前設計コミット `abd7f60d6a1a8fbaa243afe439423c6afe8a0ac8` はアーカイブ・schema・支持数の確認後、下記の独立集計・回帰実行前に固定した。未見データに対する外部事前登録ではない。

## 1. 実取得・出典と同一期間比較

Zhu, Louis Yiven (2026), *The Price of Intelligence: A Quality-Adjusted Price Index for AI Services*, [arXiv:2608.29843](https://arxiv.org/abs/2608.29843), dataset [DOI:10.5281/zenodo.22177190](https://doi.org/10.5281/zenodo.22177190), CC BY 4.0 compilation. [HF固定revision](https://huggingface.co/datasets/louisyzhu/price-of-intelligence/tree/75dc755933fd77059d4b0c7b5b939d46e1629dc0) のv1.0.1 ZIP 4,226,504 bytes、外部LFS SHA-256一致、manifest 85/85 payloadを実際に照合した。21,791料金行・1,350 crosswalk行・5,067 benchmark score行。後日改訂された論文とこの固定データ版の数値が一致する保証はない。元研究のIRT/rolling hedonic推定を再実行したとは主張しない。元アーカイブ、原ページ、ベンチマーク個票はGitへ追加しない。

期間を2025-01～2026-07（18か月差、19月ラベル）へ合わせ、プロジェクト週次値は各月最後の日曜日、外部研究は月次保存値を使用。8月はWaybackの収集方式・標本が変化し、元研究のE2対応数が233→9なので主比較から除外し、感度を別保存。暦ラベルは同じでも取得時点、母集団、重みは等しくない。

| 価格系列 | 2025-01→2026-07 変化率 | 2026-08まで延長した感度 |
|---|---:|---:|
| プロジェクトraw token | -25.19% | -29.54% |
| プロジェクト修正・時点・範囲感度 | -3.22% | -3.70% |
| プロジェクトdynamic token | +1.82% | -4.03% |
| Zhu E2 matched chain (保存値) | -10.30% | -14.25% |
| Zhu E3b 13か月 rolling hedonic (保存値) | -52.80% | -68.40% |
| Zhu別の汚染アンカー感度ペア baseline | -73.74% | -82.80% |
| 同 excluded | -43.75% | -62.80% |

汚染感度のbaselineはE3bの値と同一ではない。同じ固定版内の別仕様として扱う。どの値も実支払単価や固定タスク費用ではない。異なる系列を真値と誤差の対として解釈しない。

## 2. 独自の原データ再集計（新しい結果）

外部parquetをDuckDB 1.4.4で読み、Wayback/first-party/primary/observed、非deprecated・非free・正の入出力料金、月内で一意なモデルID×effort×provider×channel×sourceに限定した。欠測補間なし。同一キーは固定品質や実際にアクセス可能な同一revisionの保証ではない。2025-01の適格356行、2026-07の1487行、2026-08は22行。18隣接リンクの各対応数342～1350、提供元ラベル13～20。価格を固定入力比率で合成し、対応キーの対数比を平均する。provider均等は各提供元ラベル内の平均を等重みとする。

| 入力:出力の固定比 | endpoint均等・連鎖変化 | provider均等・連鎖変化 |
|---|---:|---:|
| 1:1 | -2.80% | -4.13% |
| 3:1 | -4.03% | -4.24% |
| 10:1 | -5.26% | -4.36% |

これはZhu E2と異なる適格集合・集計方法による独自再集計。E2の厳密再現ではない。プロジェクトの調整後-3.22%と近いという事実は同一母集団・品質調整の証明ではない。Wayback収集の選択、サバイバル、別名、実効時点の誤差が残る。

## 3. 同一標本上での品質調整感度（新しい結果）

外部crosswalkのtier1/2候補560キーのうち160曖昧キーを除外し、tier1 exact_normalisedの一意対応390キーに限定。両端月の価格と外部推定thetaを結合し、両月に存在するproviderラベルに限定。品質変数なし・ありを同じ行に推定した。provider内demeaningによりprovider固定効果を除く。artificial_analysis等は源データの提供元ラベルであって必ずしも実際の販売会社ではない。

| 仕様 | 開始/終了 endpoint数 | 品質なし | 品質あり |
|---|---:|---:|---:|
| 主仕様 theta、3:1、endpoint均等 | 33/147 | -21.17% | -58.68% |
| provider×月均等 | 33/147 | -33.07% | -41.00% |
| 1:1 | 33/147 | -10.05% | -55.55% |
| 10:1 | 33/147 | -31.93% | -61.53% |
| 両月の品質範囲共通部分 | 30/28 | -43.29% | -29.59% |
| 汚染比較の同一支持・theta_z | 29/145 | -22.79% | -61.20% |
| 同・除外theta_alt_z | 29/145 | -22.79% | -58.73% |
| ECI利用可能な同一支持・theta | 20/102 | -26.31% | -60.23% |
| 同・ECI | 20/102 | -26.31% | -67.51% |

重要な反証：主仕様の品質係数は+0.4813だが、共通範囲のみでは-0.8607に逆転する。2025-01のtheta範囲は[-1.0097,0.3657]、2026-07は[-1.0097,2.8191]。高品質領域が開始時点に存在しないため、全範囲の時間係数は品質の線形外挿、変化した構成、共通範囲外のモデルに依存する。主仕様は33対147行、うちartificial_analysisラベル19対110行と集中。共通範囲の比較も30対28行、4提供元ラベルであり、異なる市場標本を選択している。-29.59%を真値に昇格させない。9仕様の差は信頼区間ではない。thetaの計測誤差、価格の測定誤差、未観測モデル選択、依存標本の不確かさを統合していない。

## 4. 実効料金とタスク費用は別測定

OpenRouter [State of AI 2026](https://openrouter.ai/state-of-ai/2026) Fig V.1/V.11: 同社の有料トークン平均単価 0.88→0.14 USD/百万token（2026-01-05開始週→11-23開始週）、表示値から-84.09%。対応するプロジェクト日曜2026-01-11→11-29のraw -20.51%、dynamic -20.47%、感度 -1.81%。**期間を揃えても価格の対象と重みが違う。** GPUはこの期間でbackfillからexporterへ跨ぐため、連続した変化として比較を留保。OpenRouterの報告では同期間有料token量約52倍、総支出約8.4倍。表示単価比と表示量比の積は8.2727倍で、丸められた値から厳密な会計再現を主張しない。

同社Fig V.2の構成分解はmethodology記載のJan5→Nov9週を区別し、Nov23 endpoint差に寄与率を流用しない。[Requesty (2026-12-06)](https://www.requesty.ai/blog/falling-price-of-tokens-2026) は2025-12→2026-11の自社有料チャット請求単価1.89→0.35 USD/百万token、別の標本・月ラベル。cache、モデル選択、入出力構成、料金差はゲートウェイ側の報告に基づく。両社の匿名個票・同一revision同一利用条件での支払パネルは未取得。OECD [Artificial Intelligence markets](https://www.oecd.org/en/publications/artificial-intelligence-markets_d531d73f-en/full-report.html) は2024-01～2026-04の品質調整text-to-text指標約80%低下を報告。[Economic Outlook 2026 Issue 2](https://www.oecd.org/en/publications/oecd-economic-outlook-volume-2026-issue-2_7d1b78b8-en/full-report/adopting-artificial-intelligence-from-technological-promise-to-economic-gains_0eaa0e7c.html) Box 2.1 は品質調整task費用の全tier集計と最上位tierで異なる動きを報告。測定定義を分けて参照し、これらを独自の世界市場推定に合成しない。

固定版Zhuのtask proxy: E2/E3b共通2026-03～07の5月ラベルでは-7.29%/-14.67%。主品質結合標本（共通providerに制限する前）で、開始34行中token/task代理値あり1、当該行実測0。終了164行中代理値あり49、当該行実測42。外部資料のtoken/taskはモデル属性として過去月に移用されることがあり、実請求・同一課題での成功回数ではない。従来の2025年以降の品質固定実タスク費用を埋めるデータとしては**不足**。

## 5. 数式・変数・検査

| 記号 | 意味 | 単位(SIとの関係) | 定義・前提 | 型 |
|---|---|---|---|---|
| p_i,p_o | 入出力提示価格 | USD/10^6 token（通貨非SI） | 正の有限値 | 実スカラー |
| w | 入力比率 | 1 | 1/2,3/4,10/11 | 実スカラー |
| p | 合成提示価格 | USD/10^6 token | w p_i+(1-w)p_o | 実スカラー |
| t | 比較月 | 月ラベル | 2025-01…2026-07 | カテゴリ |
| g | 対応キーの対数価格変化 | 1 | ln(p_t/p_(t-1)) | 実スカラー |
| d | 終了月ダミー | 1 | 0=start,1=end | 整数 |
| q | 外部品質尺度 | 1（尺度固有） | theta/ECI/感度尺度、実測品質の完全保証なし | 実スカラー |
| y | 価格対数 | 1 | ln(p/(1 USD/10^6 token)) | 実スカラー |
| a,b | 時点・品質係数 | 1、1/品質尺度単位 | provider内の加重最小二乗 | 実スカラー |
| v | 観測重み | 1 | 1 または 1/provider-month行数 | 正の実スカラー |

連鎖指数は exp(Σ月平均g)。両月の価格比の単位は相殺する。回帰 y = provider FE + a d + b q + error。各providerで重み付き平均を引いた後、dd=Σv d², dq=Σv dq, qq=Σv q², dy=Σv dy, qy=Σv qy（各変数はdemeaned）。正規方程式 dd a+dq b=dy, dq a+qq b=qy の第2式を b=(qy-dq a)/qq と解き、第1式へ代入すると a=(dy-dq qy/qq)/(dd-dq²/qq)。Gramが非特異の場合のみ。品質なし a0=dy/dd。普通変化率=100(expm1(a))。品質係数を除去する別のFrisch-Waugh-Lovell残差計算とも一致させた。価格対数・時間係数・価格比は無次元。固定provider FEを因果効果とは解釈しない。

H: 同一暦期間で価格定義・品質支持の違いが測定結果を変えるか。T: 固定ZIP、全manifest、18リンク、同一標本9回帰、複数の尺度と品質範囲。D: 限定再集計・算術PASS、単一の品質調整市場価格推定UNCERTAIN、実支払固定タスク費用・公開の因果効果未識別。C: 共通支持外外挿、取得元構成、検証されていない品質尺度、集計期間のずれ。U: ここでは標本選択・測定誤差を定量化できないため合成不確かさと被覆係数は出さない。

## 6. 再現

```sh
python -m research.measurement_bridge_2027.verify
# 完全再計算：design.jsonに固定した公開ZIPを別領域に取得しSHAを確認。
python -m pip install duckdb==1.4.4
python -m research.measurement_bridge_2027.analyze --archive /private/price-of-intelligence-v1.0.1.zip --output /tmp/cp60-result.json
cmp /tmp/cp60-result.json research/measurement_bridge_2027/result.json
```

実行環境Python3.12.3/Linux x86_64、DuckDB1.4.4（wheel hash記録）、single thread、CPU binary64。完全再計算2回で出力バイト一致。199個の保存数値・支持・ピン検査、9回帰のGram再計算を別実装で確認。これは他研究者による独立再現ではない。CIのoffline verifierは公開済み集計・プロジェクトピン・算術を検査し、外部ZIPをネットワークから再取得しない。別途full replayが必要。[実行証跡](replay_receipt.json)・[全結果](result.json)・[設計と出典](design.json)。外部ZIPは実際の調査環境 /workspace/cp60_external に保存済み（このパスの将来永続性は未保証）。元データ再配布に関する包括的法律監査は未実施。第三者の作成物・上流の利用条件を尊重する。

## 7. 次の研究ゲート

本研究は価格の比較可能性を強化するが、モデル公開の効果そのものを識別しない。次に必要なのは、公開日時/アクセス開始日時と価格適用時点を区別した固定endpoint、同一GPU・地域・契約条件の価格/数量、比較可能な品質支持を備えた実観測、固定タスクの成功と請求の同時測定。既存2027年週次観測・本番予測停止を変更しない。過去標本の有意性探索は増やさない。
