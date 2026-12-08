# AI Compute Economics v2.0 — bounded research report (CP43)

## 結論

固定した研究範囲（価格期間 2024-06-02〜2026-11-29）におけるモデル公開とAI計算価格、BTC、設備転用の記述的分析を統合した。価格変動はモデル種別・期間・価格定義で異なる。個別モデルへの因果帰属、世界市場の実支払価格、品質調整済みタスク費用、BTC指標による実時間予測力は識別していない。負の結果・欠測も成果として保存する。

## 1. モデル公開台帳

890候補は元の行IDを維持し、CP06/16/33の根拠を追跡可能にした。候補を市場全体の完全母集団と扱わない。正規化組織・モデル名・日付の一致、またはCP33の明示リンクは登録文脈の照合であり、モデル改訂版の実際のアクセス時点の認証ではない。共有URLだけで同一モデルとしない。

| 判定 | 行数 |
|---|---:|
| DUPLICATE_KEY_REVIEW | 1 |
| HOLD_CONTEXT_ONLY | 691 |
| HOLD_DATE_MISMATCH | 13 |
| HOLD_NO_TRACKED_CONTEXT | 100 |
| OUTSIDE_PRICE_PERIOD | 1 |
| REGISTRY_CONTEXT_LINKED | 84 |

登録済みイベント292件の全てに価格反応（または欠測理由）、BTCのH1/H4、重複・帰属ゲートを付与した。主要 broad-role でH4共通支持があるのは208記録・94暦週。H4の全112共通窓に後続登録イベントが存在する。個別の因果ランキングは禁止。

## 2. 価格反応（記述）

主要窓H4は公開週を含む5週リンク。単位は普通%（価格変化）、群間の中央値差はpp。IQRは標本内のばらつきであり信頼区間ではない。0は観測上変化なし。時点ラベルは完全な同期価格を保証しない。open-only/closed-onlyは反対の主要分類がないという意味で、他イベントや交絡のない処置群ではない。

| 群 | 暦週 | 系列 | 中央値% | Q1–Q3% | 正/負/ゼロ |
|---|---:|---|---:|---:|---:|
| closed_only | 27 | トークン感度指数 | -0.027 | -0.136 ～ +0.010 | 8/16/3 |
| closed_only | 27 | H100 SXM提示価格 | -1.048 | -4.870 ～ +3.871 | 10/17/0 |
| closed_only | 27 | A100 SXM4提示価格 | +3.575 | -7.361 ～ +8.293 | 17/10/0 |
| mixed | 43 | トークン感度指数 | -0.037 | -0.254 ～ +0.000 | 10/27/6 |
| mixed | 43 | H100 SXM提示価格 | -1.964 | -5.460 ～ +1.027 | 14/29/0 |
| mixed | 43 | A100 SXM4提示価格 | -0.562 | -9.691 ～ +7.597 | 20/23/0 |
| none_registered | 15 | トークン感度指数 | -0.037 | -0.280 ～ +0.003 | 5/9/1 |
| none_registered | 15 | H100 SXM提示価格 | -3.119 | -6.214 ～ +0.657 | 5/10/0 |
| none_registered | 15 | A100 SXM4提示価格 | -0.372 | -3.071 ～ +2.035 | 7/8/0 |
| open_only | 24 | トークン感度指数 | -0.054 | -0.184 ～ -0.010 | 4/18/2 |
| open_only | 24 | H100 SXM提示価格 | -2.700 | -8.123 ～ +0.300 | 7/17/0 |
| open_only | 24 | A100 SXM4提示価格 | +1.034 | -5.615 ～ +9.170 | 14/10/0 |
| other_registered | 3 | トークン感度指数 | -0.696 | -5.964 ～ -0.347 | 1/2/0 |
| other_registered | 3 | H100 SXM提示価格 | +2.721 | -0.617 ～ +24.972 | 2/1/0 |
| other_registered | 3 | A100 SXM4提示価格 | +4.002 | -8.184 ～ +27.353 | 2/1/0 |

| 系列 | open/closed週 | 中央値差pp | 等長前期間差の中央値差 log pp | 有効位相数 | 非重複位相別中央値差pp範囲 |
|---|---:|---:|---:|---:|---:|
| A100 SXM4提示価格 | 24/27 | -2.541 | -0.430 | 2 | -2.268 ～ +7.908 |
| H100 SXM提示価格 | 24/27 | -1.651 | -6.287 | 2 | -3.757 ～ +1.442 |
| トークン感度指数 | 24/27 | -0.027 | -0.094 | 2 | -0.010 ～ +0.059 |

5つの位相はアンカー週番号 mod 5 により固定。各位相の窓はリンクを共有しないが、位相間は重複し、独立した実験ではない。各群5件以上の位相のみ差を表示。比較に使える件数、取得区間、日付±1日・core/broad、H0/1/2/4の全条件は反応・コントラスト表で監査できる。等長前後の差は単なる時系列対比で、DiDではない。効果推定の符号・精度・遅延を因果として保証しない。

## 3. BTC・電力・地域

CP36の121週条件付き関連とCP37の69週擬似外標本検証を維持。頑健な追加予測改善0/3、再探索なし。BTCハッシュレートをAI FLOPS、設備の電力、GPU台数に換算しない。CP38の14施設・施設群にEIA-861Mの州別商業・工業電力価格（392行、7州、28か月、2026年9月まで）を追加。州平均の小売価格は施設の実際の契約単価ではない。施設事象27行に同州同月の文脈を付与した（処置アウトカムではない）。

Mittalのピン済み生データを再取得し、元SHA-256一致を確認。2024-06〜2026-09のH100 SXM、A100 40/80GB SXMの正のindex対象観測7550行から、提供者・地域ラベル・GPU・市場区分の363系列を調べ、28か月すべてあるのは85系列。地域ラベルが施設所在地に対応するとは限らず、quote countは供給量ではない。元提供者別価格はライセンスの不確かさから再配布せず、集約カバレッジのみ保存。Vast公式APIのホストキー要件を確認し、認証回避せず未取得。短期間の公開新規データ候補はアクセスゲートに記録。対応する市場別GPU取引・数量と適格対照がないため、施設因果推定可能は0/14。

## 4. 研究モデルと変数定義

公開・アクセス変更、性能、需要、供給、採掘採算、電力・資本制約を機構仮説として分離する。価格変化、数量変化、相関、予測、因果は別の測定対象。

|変数|意味|単位・型|定義・条件|
|---|---|---|---|
|P_t|時点tの同一定義価格または指数|USD/GPU-hour、指数点、実スカラー|正値、同一系列・取得区間|
|R|普通価格変化|無次元、百分率表示、実スカラー|100*(P_end/P_start−1)|
|L|加法的価格変化|無次元、log pp、実スカラー|100*ln(P_end/P_start)|
|N|等長前後の加法変化差|log pp、実スカラー|L_post−L_pre、完全共通支持|
|E|電力販売量|MWh、実スカラー|州・月・部門別EIA販売量、正値|
|V|電力販売収入|千USD、実スカラー|同じ州・月・部門|
|p_e|平均電力価格|cent/kWh、実スカラー|100*V/E、出典の丸め・集計方式に依存|

価格比の単位は相殺される。千USD/MWhはUSD/kWhと同じ換算値なので100倍でcent/kWh。EIA公表価格と収入/販売量からの算術値の最大絶対差は0.00503014 cent/kWh（原資料の丸め・集計差を含み、施設単価の検証ではない）。ASIC hashrate EH/s とGPU価格、MW/MWhの直接換算は行わない。

## 5. 終了ゲート

|項目|結果|未解決条件|
|---|---|---|
| candidate_dispositions | PASS_BOUNDED | new primary availability evidence for held rows |
| price_reaction | PASS_DESCRIPTIVE | precise reaction timing and individual causal attribution not identified |
| regional_electricity_and_facilities | PASS_CONTEXT_ONLY | actual facility meter, treatment quantity, same market GPU quantity and valid comparison |
| btc_forecast | FAIL_LOCKED_INCREMENTAL_GATE | real-time vintages or unused evaluation sample |
| causal_model_effect | UNCERTAIN | credible exposure variation and effective price timestamps |
| facility_causal_effect | UNCERTAIN | matched regional outcome and controls |
| actual_payment_quality_task_cost | UNCERTAIN | itemized settlements, usage, task success, effective prices |
| reproducible_delivery | PASS_GENERATED_ARTIFACTS | external raw workbook/panel bytes held in acquisition cache, optional raw check |

H: 公開・設備・BTCが計算資源価格に関連する方向は固定しない。T: 事前固定の標本、時点、ベースライン、位相・取得区間感度、独立検算。D: 記述研究完了と因果・予測の達成を分離。C: 共通需要ショック、価格カタログ改訂、供給構成、設備新設、採掘効率と移設。U: 観測の選択、価格定義、日付ずれ、改訂、母集団不足を残す。全測定誤差の合成値や因果区間は識別されていない。

## 6. 再現と成果物

- [候補台帳・イベントDB](../data/collection_39/README.md)
- [価格反応・位相感度](../data/collection_40/README.md)
- [地域電力・施設ゲート](../data/collection_41/README.md)
- [統合結果・未解決ゲート](../data/collection_42/README.md)
- [指標パネル・ダッシュボード](../data/collection_43/README.md)
- [CP35基礎研究](final_research_v1_0_ja.md) / [CP36関連](btc_hashrate_ja.md) / [CP37予測](btc_forecast_ja.md) / [CP38施設](mining_ai_conversion_ja.md)

Python 3.12標準ライブラリ、CPU float64; 既存CP36/37再現には既存依存関係とNode 22+。速度ベンチマークではない。凍結ファイルの再生成: python data/collection_43/build_v2.py --check。別実装: python data/collection_43/verify_v2.py。CP41の元workbook及びproviderパネルは取得キャッシュを必要とする（URLとSHA-256保存、凍結subsetとカバレッジはリポジトリ内）。Coin Metrics CommunityデータはCC BY-NC 4.0。商用利用を許諾するものではない。Mittal由来集約カバレッジはCC BY 4.0のコンパイルに由来。既存出典条件を継承する。

研究をこの固定範囲で終了する。新規因果設計は識別に足るデータが得られた時のみ開始する。研究ゴールの強い因果・真の実効価格・実時間予測部分は未達である。
