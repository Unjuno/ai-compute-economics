# CP51 — 固定課題の品質・使用量・成功当たり費用を測るための規約

## 1. 成果と境界

**成果は測定規約とオフライン評価器の準備完了である。品質改善、実際のトークン消費、実請求額の測定結果はまだない。**

| 区分 | この collection の結果 | 根拠 |
|---|---|---|
| 研究用実測、モデル呼出し、実請求記録 | いずれも **0** | [design.json](design.json)、[summary.json](summary.json) |
| 外部リクエスト・有料 API 呼出し | **0** | 評価・生成・検証スクリプトはローカルファイルのみを読む |
| 合成ケース | **16**、期待判定と一致 | [fixtures.json](fixtures.json)、[fixture_results.json](fixture_results.json) |
| 合成入力の構造判定 | PASS 4 / UNCERTAIN 5 / REJECT 7 | 同上。REJECT 予定の入力を拒否できた場合もテストは成功 |
| 合成比較の検査 | **2** | 同一規約の自己比較と、invoice 形式・見積形式の混合拒否 |
| 独立再計算 | 判定が REJECT 以外の **9 ケース**を `Fraction` で検算 | [verify_protocol.py](verify_protocol.py) |

`SYNTHETIC_TEST_ONLY` を fixture、bundle、材料ストア、各材料、各 JSON 証拠本文、評価結果に付けている。架空の時計、ハードウェア、トークン数、料金表、invoice 形式の記録もすべてこの分類に属する。材料の日時はテスト入力であり、実験実施日・実データ取得日ではない。合成値を実測値へ昇格させる処理はない。

**事実**は、このフォルダの固定入力に対するコードの結果と整合性検査である。**規約上の判断**は、未知の必須情報を比較から除外することなどの採用基準である。**未確定**なのは、実モデルの品質・費用・再現性、将来の課題群の代表性、統計的精度である。新しい original model benchmark、BTC ハッシュレートとの推定、モデル順位は作成していない。

## 2. 入力の契約と比較を止める条件

[schema.json](schema.json) は、標準ライブラリだけで使うフィールド契約である。外部 JSON Schema エンジンを必要とする形式ではない。[evaluate.py](evaluate.py) が型・必須項目・対応関係・計算を検査する。

| 必須情報 | 記録・検査内容 | 欠落・不一致の扱い |
|---|---|---|
| 課題群と課題 | 群 ID・版、固定課題 ID 一覧、各課題版、入力・正解の証拠参照と SHA-256、検証器名 | 群の混在、重複、入力 hash や版の不一致は REJECT |
| 試行と反復 | 予定された各課題の反復番号、trial ID、attempt ID と連番、全 attempt、再試行待機時間 | 予定 trial の欠落・重複、成功後の再試行、必要な再試行欠落は REJECT |
| モデル | provider、model ID、固定 revision の状態・値、その主張を支える証拠参照 | 別名だけでは固定 revision を証明しない。明示的な unknown は UNCERTAIN |
| 実行環境 | local / provider API、hardware、backend、hardware clock と Hz、batch size | 明示的 unknown は UNCERTAIN。非公開 API ハードウェアを N/A に置き換えると REJECT |
| 入力設定 | system prompt 本文の hash、temperature、top-p、最大出力 tokens、seed、reasoning effort | 必須項目欠落は REJECT。unknown は UNCERTAIN |
| 成否と出力 | `completed` / `timeout` / `api_error`、出力文字列、固定正解 | 完了出力は前後の空白除去後の完全一致で判定。timeout / error の出力は null |
| 使用量 | 各 attempt の入力・出力・cache read/write tokens、reasoning token の包含、他の請求単位 | 不明な実使用量、cache・音声・ツールなど未対応の請求成分は UNCERTAIN |
| 時間 | UTC 開始・終了、クライアント計測の経過秒、明示的な再試行待機秒 | 前後関係や待機の不一致は REJECT。開始・終了差と duration の差は 0.001 秒以内 |
| 価格の適用範囲 | region、service tier、processing mode、USD、費用範囲 | 不明は UNCERTAIN。異なる通貨・費用範囲は REJECT。FX 換算はしない |
| attempt 費用 | invoice allocation / provider-reported charge / posted-rate estimate / unknown、金額、証拠参照 | 未知を 0 に置換しない。異なる証拠種類の合計は作らない |
| 掲示料金の根拠 | provider/model/revision、地域・tier・処理方式、料金版、source locator、capture 時刻、有効開始・終了、通貨、単位、token block、入出力料金、明示的 fee | 必須欄欠落、未来・失効料金は REJECT。有効終了不明、モデル版・範囲適用未確定は UNCERTAIN |

状態値を区別する。`known` は値を必須とする。`unknown` は値を null とし、不明な理由を付ける。`not_applicable` はこの小さな評価器では、機能自体が存在しない reasoning effort のような明示的非該当にだけ許す。単に記録できない値は unknown である。例えば、プロバイダが GPU や動作周波数を開示しない API は、料金や出力を記録できてもこの規約では **構造 UNCERTAIN** となる。API 間比較のために後から基準を緩める場合は、別版の設計を事前に固定する。

記録された `fixed_revision` と一致する応答情報・証拠本文を確認しても、コードだけで配備モデルの不変性を証明できるわけではない。SHA-256 の一致が示すのは**供給された証拠本文と参照の整合性**であり、原提供者の真正性、請求主体の正当性、取得した情報の真実性、公式ページ原本の hash を自動的に証明しない。実測採用には独立した出所確認が残る。

## 3. 固定する実験手順

1. 結果を見る前に、科学的目的に対応する**単一課題群**、課題版・入力・正解、検証器、課題ごとの同じ反復回数を固定する。この fixture は整数加算 2 課題・各 2 反復だけであり、LLM 能力の代表的 benchmark ではない。
2. モデル固定版、prompt、decoding、環境、価格の範囲、観測期間、実行順序・同時実行方針を固定する。実研究の必要サンプル数・精度・停止規則は別途決める。fixture の 2 反復に検出力の保証はない。
3. 各 trial の初回 attempt を行ったという記録を入力する。初回が成功したら終了する。初回が不成功なら、誤答・timeout・API error のいずれも**ちょうど 1 回再試行**し、最大 2 attempts で終了する。再試行の入力・prompt・設定は固定課題と同じとする。この collection 自体はモデルを実行しない。
4. 失敗 attempt も含め、応答、実使用量、時刻、待機、費用・その証拠を保存する。クライアント timeout だけではサービス側の処理量や請求額は分からない。観測できなければ unknown とする。返金・割引・手数料を含む指定の net-of-tax 費用範囲を、attempt に一意に割り当てられなければ確定扱いしない。
5. 完全な予定 trial 集合を評価する。困難な課題、失敗、待機、再試行費用を削除してはならない。結果を見て retry を省く選択も、この固定手順では REJECT になる。
6. 両入力が構造 PASS であり、課題群・課題版・prompt・実行環境・decoding・価格範囲・通貨・費用範囲が同じで、費用証拠の種類も同じ場合にのみ比較の構造条件を満たす。モデル ID は比較対象として異なり得る。合成入力なら比較も永久に `SYNTHETIC_TEST_ONLY`、実入力でも独立レビュー前の因果結論は出さない。

この実装の `total_elapsed_seconds` は、**attempt duration と記録された retry 待機の総和**である。別 trial 間の任意の休止は含まない。並列ジョブの全体開始から全体終了までの wall-clock 総経過時間でも、GPU kernel 時間でも、throughput benchmark でもない。並列性や実行順序による因果の切り分けは、別途の実験設計が必要である。

## 4. 変数表

以下は規約の定義であり、fixture 以外の観測値を与えていない。token、trial、成功件数は個数を表す意味上の単位で、SI 次元は 1。USD は非 SI の通貨単位である。

| 記号 | 意味（日本語） | 単位・SI との関係 | 定義 | 定義域・前提 | 型 |
|---|---|---|---|---|---|
| \(K\) | 同一群内の固定課題数 | 課題（次元 1） | 事前固定した課題 ID の個数 | 正整数。fixture は 2 | スカラー整数 |
| \(R\) | 各課題の予定反復数 | 回（次元 1） | 全課題に等しい反復数 | 正整数。fixture は 2 | スカラー整数 |
| \(N\) | 予定 trial 数 | trial（次元 1） | \(N=KR\) | 欠落なし。fixture は 4 | スカラー整数 |
| \(i\) | trial の添字 | なし | 固定された課題・反復の組を指す | \(1\le i\le N\) | スカラー整数 |
| \(a_i\) | trial 内の実行 attempt 数 | attempt（次元 1） | 成功時停止、初回不成功なら再試行 | 1 または 2 | スカラー整数 |
| \(j\) | attempt の添字 | なし | trial 内の連番 | \(1\le j\le a_i\) | スカラー整数 |
| \(y_{ij}\) | 各 attempt の成否 | 次元 1 | 完了出力が固定正解と一致すれば 1、他は 0 | 0 または 1 | スカラー指示値 |
| \(s_i\) | trial の成功 | 次元 1 | \(s_i=\max_{1\le j\le a_i}y_{ij}\) | 0 または 1 | スカラー指示値 |
| \(S\) | 成功 trial 数 | 成功件（次元 1） | \(S=\sum_{i=1}^{N}s_i\) | 0 から N | スカラー整数 |
| \(q\) | 固定群の成功率 | 次元 1 | \(q=S/N\) | 0 から 1。課題群間で混合しない | スカラー比率 |
| \(n^{\mathrm{in}}_{ij},n^{\mathrm{out}}_{ij}\) | 報告された入力・出力使用量 | token（次元 1） | attempt の使用量証拠にある個数 | 非負整数。不明なら計算を保留 | スカラー整数 |
| \(B_{ij}\) | 料金表の token block サイズ | token（次元 1） | 料金の基準個数。fixture は 1,000,000 | 正整数、単位の対応が必要 | スカラー整数 |
| \(r^{\mathrm{in}}_{ij},r^{\mathrm{out}}_{ij}\) | それぞれ B tokens に対する掲示料金 | USD | 同じ版・範囲・適用区間の token block 料金 | 有限・非負 | スカラー実数 |
| \(f_{ij}\) | attempt に付随する明示的 fee | USD | 掲示料金形式で加える、範囲が既知の費用 | 有限・非負。不明を 0 としない | スカラー実数 |
| \(c_{ij}\) | attempt 費用またはその見積 | USD | 同一種類の請求証拠金額、または下記の掲示料金式 | 有限・非負。種類を保持 | スカラー実数 |
| \(C\) | 全予定 trial の合計費用 | USD | \(C=\sum_i\sum_j c_{ij}\) | 全 attempt が既知、同一通貨・証拠種類 | スカラー実数 |
| \(C_s\) | 成功 1 件当たり費用 | USD / 成功件 | \(C_s=C/S\) | S が正の場合だけ定義 | スカラー実数 |
| \(d_{ij}\) | attempt のクライアント経過時間 | s | 終了時刻と開始時刻に整合する duration | 有限・非負 | スカラー実数 |
| \(w_{ij}\) | 直前 attempt からの再試行待機 | s | 再試行の開始と前 attempt 終了の差 | j が 2 以上、有限・非負 | スカラー実数 |
| \(T\) | attempt 時間と retry 待機の総和 | s | 下記の時間集計式 | 全体 wall-clock 時間とは別 | スカラー実数 |
| \(T_s\) | 成功 1 件当たり集計時間 | s / 成功件 | \(T_s=T/S\) | S が正の場合だけ定義 | スカラー実数 |
| \(u_c\) | 実研究における合成標準不確かさ | 対象指標と同じ単位 | この準備段階では未推定 | 実測・誤差モデルが必要 | 非負スカラー、未算出 |
| \(k\) | 実研究における包含係数 | 次元 1 | この準備段階では未選定 | 分布・区間の設計が必要 | 正スカラー、未設定 |

## 5. 集計式の段階的導出と単位確認

### 5.1 成功と母数

固定された各課題を同じ回数だけ試すので、予定 trial 数は

\[
N=KR.
\]

各 attempt の出力を固定正解と比較する。1 回でも成功した trial だけを成功 1 件と数える。再試行で成功しても成功を 2 件に増やさない。

\[
s_i=\max_{1\le j\le a_i}y_{ij},\qquad
S=\sum_{i=1}^{N}s_i,\qquad q=\frac{S}{N}.
\]

予定 trial が欠落した入力は、分母を小さくして計算せず REJECT とする。別の課題群にこの比率を横断合算する指標は定義しない。

### 5.2 attempt 費用から成功当たり費用へ

invoice allocation または provider-reported charge なら、該当 attempt に一意に対応する記録金額を用いる。掲示料金からの見積だけは、まず入力 tokens と出力 tokens を、それぞれ料金表の block サイズで割る。その block 数に対応料金を掛け、明示的 fee を加える。

\[
c_{ij}
=\frac{n^{\mathrm{in}}_{ij}}{B_{ij}}r^{\mathrm{in}}_{ij}
+\frac{n^{\mathrm{out}}_{ij}}{B_{ij}}r^{\mathrm{out}}_{ij}
+f_{ij}.
\]

この式は `posted_rate_estimate` の定義であり、invoice 金額へ変換する式ではない。cache・他 modality・tool・未集計の reasoning 使用量が存在する場合に、残りの成分を黙って消さない。この小さな adapter が扱えなければ UNCERTAIN とする。

この adapter は attempt の開始時刻に対応する料金を使う。実プロバイダの適用規則が終了時刻・期間按分などで異なる場合、この式をそのまま採用せず、事前に adapter を改訂して適用根拠をレビューする。有効区間の未知の終端を便宜的に作って PASS にしてはならない。

同一費用証拠種類の**全 attempt** を加える。失敗・再試行でも課金された費用を取り除かない。

\[
C=\sum_{i=1}^{N}\sum_{j=1}^{a_i}c_{ij}.
\]

成功が存在する場合だけ、合計を成功件数で割る。

\[
C_s=\frac{C}{S}\quad(S>0).
\]

成功 0 件なら、合計費用は保持し、`cost_per_success` を **null / 未定義**にする。費用 0 とはしない。未知の attempt 費用や証拠種類の混在がある場合も、完全な総額・成功当たり費用は null とする。未知の入力が別項目にある UNCERTAIN ケースでは、既知の請求記録から診断用算術値が残ることはあるが、比較可・confirmed research cost を意味しない。

**次元確認：** 使用量と block サイズはともに token 個数なので、その比は無次元である。これに USD の block 料金を掛けると USD となり、USD の fee と加算できる。合計 C も USD、C を成功件数 S で割った値は USD / 成功件となる。入力 tokens を出力 tokens と同一料金にまとめることや、USD を EUR と無換算で加えることは、この定義から導けない。

### 5.3 時間

まず全 attempt の duration を足し、その後に各 trial 内の retry 待機を足す。

\[
T=\sum_{i=1}^{N}\left(\sum_{j=1}^{a_i}d_{ij}
+\sum_{j=2}^{a_i}w_{ij}\right),\qquad
T_s=\frac{T}{S}\quad(S>0).
\]

各加算項は s なので T も s。成功件数で割ると s / 成功件である。これを同時実行サービスの throughput や、並列ジョブ全体の wall-clock 時間と呼ぶのは誤りである。

### 5.4 合成の数値例 — 実測ではない

`invoice_retry` は 4 trials のうち 3 成功、6 attempts、うち retry 2 回という架空入力である。1 attempt 0.03 USD をすべて足した合計は 0.18 USD、成功当たり 0.06 USD。各 attempt 5 秒と retry 待機 1 秒ずつで、集計時間は 32 秒となる。失敗 attempt の費用もこの中に含まれる。

`all_failed_positive_cost` は 4 trials・8 attempts・4 retries、全失敗。1 attempt 0.01 USD なので合計 0.08 USD、集計時間 44 秒、成功当たり費用と時間は null である。

`quoted_cost_separate` は同じ 6 attempts の架空 token 使用量に、入力 100 万 tokens 当たり 1 USD、出力 100 万 tokens 当たり 2 USD、各 attempt fee 0.000001 USD を適用する。各 attempt の入力 10・出力 2 tokens から、合計見積 0.000090 USD、成功当たり見積 0.000030 USD となる。これを 0.18 USD の invoice 形式の例と混ぜて「実費削減」と解釈してはならない。両方とも人工的に設定した別種のテスト値である。

## 6. 合否・反証・不確かさ（H / T / D / C / U）

| 項目 | この準備作業で固定した内容 |
|---|---|
| H：反証可能な仮説 | Python 3.11+ 標準ライブラリのオフライン環境で、固定 16 fixtures が予定ゲートと算術値に一致し、研究用実測・実請求へ昇格する件数が 0 である。モデル品質改善の仮説はまだ検証していない |
| T：最小検証 | 全 16 ケースと比較 2 ケースを省略なく検査し、非 REJECT 9 ケースの算術を別実装の有理数で検算する。各 fixture を少なくとも 1 回実行し、最初の不整合で停止。実研究の必要標本数・逐次停止則は未設定 |
| D：合否 | build の再現チェックと独立 verifier がともに PASS なら準備の納品条件を満たす。入力構造は必要条件充足なら PASS、未知の必要情報なら UNCERTAIN、不整合なら REJECT。合成入力の研究用採用は常に禁止 |
| C：破れ方・対立仮説 | 失敗費用の落ち、retry の恣意的省略、全失敗を費用 0 にする誤り、見積と請求の混在、入力 hash 不一致の見逃し、未知のモデル版や hardware の既知扱い、課題群の混合で反証される |
| U：主要不確かさ | 実研究では課題の代表性、試行間変動、モデル配備変更、非公開実行環境、使用量・請求の欠測、料金適用・割引配賦、出所真正性が残る。現段階の u_c は未推定、k は未選定。合成データから信頼区間や有効桁を主張しない |

評価器の `Decimal` precision 50 は算術の実装条件であり、実測値の精度 50 桁を意味しない。独立 verifier は `Fraction` を使い、非終端小数の出力文字列だけ絶対差 10 のマイナス 47 乗以内を許す。これも丸めの検査許容差であり、観測誤差・統計的不確かさの推定ではない。

## 7. 実装・再現

Python 3.11 以上と標準ライブラリのみを使う。assertion を無効化する `python -O` は builder / verifier が拒否する。GPU、数値計算 backend、外部 model SDK、ABI、quantization zero-point への依存はない。これは**評価器**の実装条件であり、将来のモデル測定環境が不要という意味ではない。モデルの backend・hardware・clock・batch は入力契約として別に必須である。

リポジトリルートから実行する。

```bash
python data/collection_51/build_protocol.py --check
python data/collection_51/verify_protocol.py
```

入力またはコードを正当に修正し、期待結果を再レビューした場合だけ、決定的出力を再生成する。

```bash
python data/collection_51/build_protocol.py
python data/collection_51/build_protocol.py --check
python data/collection_51/verify_protocol.py
```

単一 bundle を評価する CLI は次の形式である。ここで `bundle.json` は抽出した単一入力、`materials.json` はそれに対応する材料ストアを指す。呼出し自体は推論や請求を発生させない。

```bash
python data/collection_51/evaluate.py --input bundle.json --materials materials.json
```

| ファイル | 役割 |
|---|---|
| design.json / schema.json | 規約・採用条件、必須フィールドと状態の契約 |
| fixtures.json / materials_synthetic.json | 16 合成ケースと 41 材料。provider 原文・実顧客請求を含まない |
| evaluate.py | 成否・使用量・時間・費用・比較の評価 |
| build_protocol.py | 合成期待結果を確認し、決定的な結果・summary・manifest を生成 |
| verify_protocol.py | 評価器・builder を import せず、file hash・材料参照・期待分類・算術を独立検査 |
| fixture_results.json / summary.json | 診断結果と、研究用実測 0 を明記した集計 |
| manifest.json | README を含む入力 8 ファイルと出力 2 ファイルの SHA-256。自己参照を除外 |

原材料参照は UTF-8 の `body` 文字列の hash である。manifest は各ファイル全体の bytes を hash する。この 2 つの範囲を混同しない。意図的に壊した hash は `tampered_receipt_hash` の 1 参照のみで、REJECT を検証する負例として保持する。

## 8. 応用・転用と実測前の問い

- **計算機システム測定：** 同じ課題でも backend・batch・clock・timeout が時間や使用量の解釈に影響するため、実行条件とクライアント待機を保存する。
- **原価計算：** 失敗・再試行・返金・割引・手数料を attempt に追跡し、見積、provider が報告した charge、invoice allocation を別の証拠種類として扱う。
- **計量経済・実験設計：** 課題構成を固定して品質と価格を別に測り、課題群の入れ替えを費用改善と誤認しない。実際の処置比較には事前の実行順序・反復・不確かさの設計を追加する。

次に考える問いは、**実利用の価値を代表し、合否を固定できる最小の課題群は何か。その課題群で必要な精度を満たす反復数と費用上限を、結果を見る前にどう決めるか。** その設計・出所確認・実測が揃うまでは、この evaluator の PASS を「モデルが優れている」という結論に読み替えない。

### ERROR CHECK

失敗と retry を費用から除外しない。全失敗では総費用を保持し、成功当たり指標は未定義。合成と実測、見積と請求、個別 latency の総和と全体 wall-clock、hash 整合性と出所真正性を区別した。課題群の横断混合は拒否し、unknown を N/A または 0 に変換しない。独立検算の成功は、実モデル品質の証明ではない。
