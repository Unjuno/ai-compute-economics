# CP65 — タスク費用代理値の単位監査とGPUレンタル損益分岐

2026-12-10 JST。CP60–64を受けた探索的分析。Zhu v1.0.1の固定外部データとCP30の月次GPU価格を使用。実際のGPUベンチマーク・推論実行・API請求・因果推定は行っていない。CP55の固定研究・図表は不変。

## 1. タスク費用の単位

外部データのcodebookではtokens_per_taskは出力token数。実測フラグは外部データ作成者の記録であって、本研究が測った値ではない。[Artificial Analysis v4.1 (2026-06)](https://artificialanalysis.ai/articles/artificial-analysis-intelligence-index-v4-1) は出力token数/taskを指標として導入した。[現在の方法論](https://artificialanalysis.ai/methodology/)では、実際の評価コストの計算に入力・キャッシュ・出力の使用量と価格を区別する。現在の方法論を過去のタスク・ベンチマーク版へ同一視しない。

| 記号 | 意味 | 単位・型 | 定義域・定義 |
|---|---|---|---|
| i,o | 入力・出力提示料金 | USD/百万native token (非SI通貨)、実数 | 非負 |
| r | 入力/出力token数比 | 1、実数 | 本分析は1,3,10 |
| n | 外部task当たり出力token代理値 | 個数、実数 | 正 |
| b | 総token当たり混合単価 | USD/百万token、実数 | (r i+o)/(r+1) |
| T | 100万出力token相当の料金 | USD/百万出力token、実数 | r i+o>0 |
| U | 保存済みタスク費用代理値 | USD換算代理値、実数 | b n/10^6 |
| C | キャッシュなし仮定請求額 | USD/task、実数 | T n/10^6 |
| g | GPU時間提示価格 | USD/GPU-hour、実数 | 正、1h=3600s |
| v | 支払GPU秒当たり出力token | token/GPU-s、実数 | 正、全GPU・idle・prefillを含む |
| v_* | レンタル費だけの均衡閾値 | token/GPU-s、実数 | 10^6 g/(3600 T) |

固定parquetの正の費用代理値821行を各比率で照合。測定フラグtrueは246行（独立タスク数ではない）。保存値U=b n/10^6、および混合単価の恒等式は浮動小数誤差内で全行一致。nを出力token数と読む場合、仮定入力数はr n、総token数は(r+1)n。従って C=n(r i+o)/10^6=(r+1)U。比率1:1,3:1,10:1で係数2,4,11。金額を同じ固定比率で定数倍しても、同一標本・同一比率の価格相対や対数価格の時点係数は変わらない。よって外部の相対指数が誤りだとは結論しない。実費用への解釈には実際の入出力/キャッシュtoken数と適用価格が必要。

## 2. 2026年7月の測定フラグ付き出力token数

CP60フィルタ（Wayback、first-party、primary、正の入出力料金、一意キー）で82行、全てartificial_analysisラベル。2026年8月は収集方式・支持が変化するのでここでは扱わない。外部の後取得メタデータに完全一致するIDだけでopen_weights分類：True 41、False 39、不明2。出典フラグでありライセンス・実アクセスの独立検証ではない。

| 指標（幾何平均） | True 41 | False 39 |
|---|---:|---:|
| 3:1料金 T (USD/百万出力token相当) | 2.23720 | 11.86584 |
| 出力token/task n | 17342.06 | 15136.64 |
| 条件付き費用 C (USD/task) | 0.038798 | 0.179609 |

同一行について ln C=ln T+ln n-ln(10^6)。各群の平均を引き、群間差をとれば定数は相殺される。True−Falseの対数差：料金 -1.668437、出力長 +0.136017、合計 -1.532421。普通変化換算 -81.1459%, +14.5701%, -78.3988%。タスク出力長によって料金差が一部相殺されるが、品質・成功率・ベンチマーク構成・運用条件が揃った比較ではない。測定フラグのない過去月へ同じ出力長を移用しない。

82行の全3,321組中、料金順位と費用代理値順位の逆転551組、いずれか同値57組（絶対差1e-12）。厳格な品質crosswalk42行の861組では逆転145組、同値15組。品質thetaと料金の観測Pareto集合12ID、thetaとタスク費用代理値の集合12ID、共通5ID。品質尺度・価格定義・標本依存の記述的フロンティアであり、性能の真値、最良モデルや固定品質費用を認定しない。全行・集合・感度はresult.json。

## 3. GPU時間価格からの条件付き閾値

GPUレンタルのみの仮想費用 g n/(3600 v) とAPI仮定請求額 T n/10^6 を比較。n>0なので両辺から相殺でき、レンタル費が小さくなる条件は v>v_*=10^6 g/(3600 T)。等号ではレンタル費のみ同額。単位確認：USD/GPU-hour を3600で割ると USD/GPU-s。USD/百万出力token を10^6で割ると USD/token。比が token/GPU-s になる。出力tokenは同じモデル・同じtokenizer・同じ要求品質・ワークロードを仮定し、他費用を含まない。複数GPUなら全GPUの支払秒を合算し、ユーザー体感の単一リクエスト速度とは区別する。

2026-04〜07の4完全月、H100 SXM/A100 SXM4の同一exporter取得方式。空き状態の提示単価を主条件、貸出中提示単価を感度に使用。厳格料金フィルタ・外部の後取得open_weights=True・報告公開月以前を除外。対象キーは139/165/176/183、4月〜7月共通138キー。公開ウェイトのみで実際に任意のGPU上にロードできるとは限らない。メモリ容量、精度/量子化、TP/PP、runtime、バッチ、prefill/decode、KV cache、遅延要件、成功率が未確認なので、実現可能なvも優劣も推定しない。

7月の3:1、空き状態提示価格による分位（output token / paid GPU-s）:

| GPU | 提示USD/GPU-h | P10 | 中央値 | P90 |
|---|---:|---:|---:|---:|
| H100 | 2.621256 | 95.51 | 346.73 | 1678.27 |
| A100 | 0.977081 | 35.60 | 129.24 | 625.58 |

仮に全モデルで一律100/500/1000 output token/paid GPU-sを達成できると置いた場合、レンタル費のみがAPI費用以下となる183キーの数はH100 20/108/143、A100 79/160/177。これらの速度はベンチマーク結果ではない。モデルサイズや実装に依存する実現可能性・利用率を無視した閾値集計であり、採算性や実運用費の推奨ではない。純レンタル費は総費用の一部。その他費用を加えれば必要閾値は一般に上がる。

4月〜7月の共通138キーで、閾値の幾何平均対数変化はGPU価格の対数変化から同一料金Tの平均対数変化を差し引いた値。3:1条件の実計算：

| GPU | 空き提示価格変化 | 共通モデル料金変化 | 必要処理量変化 |
|---|---:|---:|---:|
| H100 | +23.4648% | +0.3511% | +23.0328% |
| A100 | -19.3127% | +0.3511% | -19.5950% |

この期間、料金の変化よりGPU提示価格の変化の方が閾値を左右した。異なるGPUの性能比較は未実施。H100/A100の実速度差・モデル収容可能性を観測しない限り、低い閾値だけでA100の実費用が低いとは判断できない。

## 4. ERROR CHECK

H: 出力token量、価格定義、GPU時間単価の違いが、費用代理値の順位と条件付き閾値を変える。T: 固定ZIP85 payload、821行×3比率、82測定フラグ行、同一取得方式4か月、共通138キー、3比率と2価格状態。D: 算術・単位・固定標本再現PASS、実際の費用・性能・利益率・因果UNCERTAIN。C: tokenizer、実入力/キャッシュ、品質、ベンチマーク構成、公開時点、量子化、稼働率・バッチ・ハードウェア適合性、取引価格。U: 統計区間や総測定不確かさ未推定、感度は信頼区間ではない。これらの期間・比率・仮定は今回分析時に選定し、独立した事前登録とはしない。

Python 3.12.3/Linux x86_64/DuckDB1.4.4、一thread、CPU binary64。raw replay 2回一致、result SHA-256 9d3a5f70b9ed83e0385d8974dd3e24217370e89eee003c9a65298f677f2738d1、analyzer 339bd80417cfc9b9b2e883d58625c14e0c701c2f2adfe0fc018188ee3188e9d7、独立保存値verifier d0e29ee811312ccc6b7c9a5e6bafa1a0f74e1cd9d14144727096dd1f1d900efb、1669算術・支持グループ合格。外部アーカイブの取得・照合と再計算は別実施。CIは保存値・GPUピンの検査であり、外部raw取得や実GPUベンチマークを行わない。

```sh
python -m research.inference_cost_bridge_2027.verify --gpu data/collection_30/market_periods.csv.gz
# Optional full raw replay, with CP60 pinned upstream archive and duckdb==1.4.4:
python -m research.inference_cost_bridge_2027.analyze --archive /path/to/price-of-intelligence-v1.0.1.zip --gpu data/collection_30/market_periods.csv.gz --output /tmp/cp65.json
cmp /tmp/cp65.json research/inference_cost_bridge_2027/result.json
```

Sources: Zhu, Yiven (Louis), The Price of Intelligence (2026), https://doi.org/10.5281/zenodo.22177190, CC BY 4.0 compilation; upstream rights retained. [CP60](../measurement_bridge_2027/README.md), [CP30](../../data/collection_30/README.md) (500.farm/Vast.ai derived aggregates; no raw source response redistribution). No real hardware benchmark or extra live market observation. Raw archive stays outside Git. No blanket legal clearance.
