# BTC採掘指標の追加監査 — CP50短報

## 〈本論〉

**追加の難易度・採掘収入は未取得。アクセス監査と、既存ハッシュレート・価格の取得版比較を完了した。**
2026年12月1〜7日を対象に、匿名Coin Metrics Community APIへ3要求だけ実施した。
4指標カタログにはHashRateとPriceUSDのみが列挙され、4指標の時系列要求はDiffMeanを名指しする403となった。
RevUSDは個別要求していないため、同指標も独立に403確認済みとは扱わない。
確認済2指標への1回の縮小再要求から7日・14値を取得した。
[取得証跡](source_receipts.json)・[指標別判定](metric_availability.csv)

CP46取得との間隔は654.534514秒で、同期間14値はすべて一致し、原レスポンスも同一バイトだった。
同じ提供者の近接した取得版の一致であり、独立な測定確認や将来改訂がない証拠ではない。
過去の凍結値を上書きしていない。[比較表](capture_vintage_comparison.csv)

難易度・採掘収入・ハッシュ能力当たり粗売上は全日で欠測理由を残した。
採掘収入の定義は費用控除前なので、取得できても利益と同一視できない。
また、BTCのhash/sは電力のJ/sやAIの演算能力ではない。
[公式HashRate定義](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/mining/hashrate.md)・
[公式RevUSD定義](https://github.com/coinmetrics/docs-website/blob/master/asset-metrics/fees-and-revenue/revusd.md)

## 〈応用・転用例〉

計量経済学の取得時点管理、計算機工学の能力単位分離、エネルギー・会計の収入と費用の区別に応用できる。
限定監査の納品PASSと、追加指標取得のFAIL/UNCERTAINを分けることで、取得不能を研究成果の成功へ言い換えずに保存した。
数式・変数表・単位検算・独立再現は[README](README.md)を参照。

## 〈次に考える問い〉

必要な追加指標が取得できなかった場合、どの仮説を留保し、どの測定改善を次の優先事項とすべきか。
