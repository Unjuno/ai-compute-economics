"""Build human-readable reports from the reviewed result tables, offline."""
import csv
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "analysis/full_results"


def rows(name):
    with (RESULTS / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def csv_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def percent(value):
    return "—" if value in (None, "") else f"{float(value):+.2f}%"


def table(headers, values):
    escape = lambda x: str(x).replace("|", r"\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(map(escape, headers)) + " |",
        "| " + " | ".join("---" for _ in headers) + " |"] +
        ["| " + " | ".join(map(escape, row)) + " |" for row in values])


def main():
    summary = json.loads((RESULTS / "summary.json").read_text())
    token = summary["token"]
    gpu = summary["gpu"]
    events = csv_rows(ROOT / "data/events/model_releases.csv")
    providers = rows("token_providers.csv")
    ge = [r for r in rows("gpu_event_windows.csv") if r["day_shift"] == "0" and r["horizon_weeks"] == "4"]
    te = [r for r in rows("token_event_sensitivity.csv") if r["day_shift"] == "0" and
          r["window_days"] == "42" and r["input_share"] == "0.75" and r["cohort"] == "other_providers"]
    gpu_by_event = {(r["event_id"], r["source"]): r for r in ge}
    token_by_event = {r["event_id"]: r for r in te}
    major = ["deepseek-r1-20250120", "qwen3-20250429", "gpt-oss-20250805"]
    event_table = []
    for eid in major:
        g, t = gpu_by_event[eid, "reconstructed"], token_by_event[eid]
        event_table.append([t["model"], t["announcement_date"], percent(g["index_change_pct"]),
            percent(t["equal_provider_change_pct"]), f'{t["matched_series"]} / {t["matched_providers"]}',
            f'{t["unchanged_series"]} / {t["matched_series"]}'])
    all_events = []
    for e in events:
        g = gpu_by_event[e["event_id"], "reconstructed"]
        o = gpu_by_event[e["event_id"], "observed"]
        t = token_by_event[e["event_id"]]
        value = percent(t["equal_provider_change_pct"]) if t["source_window_complete"] == "True" else "追跡期間不足"
        all_events.append([e["announcement_date"], e["model"], percent(g["index_change_pct"]),
            percent(o["index_change_pct"]), value, f'{t["matched_series"]} / {t["matched_providers"]}',
            f'{t["provider_full_window_count"]} / {t["matched_providers"]}'])
    links = [r for r in rows("token_monthly_links.csv") if r["input_share"] == "0.75" and
             r["eligible_for_chain"] == "True" and r["latest_source_month_incomplete"] == "False"]
    # In case a future coverage gap starts a new segment, report only that segment.
    segment = links[-1]["segment"]
    current = [r for r in links if r["segment"] == segment]
    index_start, index_end = current[0]["previous_month"], current[-1]["month"]
    end_index = float(current[-1]["provider_balanced_index"])
    concentration = next(r for r in providers if r["provider"] == "deepinfra")
    deepinfra_changes = sum(int(concentration[k]) for k in ("cuts", "rises", "mixed"))
    scenarios = [r for r in rows("token_index_sensitivity.csv") if r["input_share"] == "0.75"]
    spec_names = {"all_eligible": "基本仕様", "exclude_haiku_prelaunch_row": "Haiku公開前の要確認1行を除外",
        "exclude_deepinfra": "DeepInfraを除外", "exclude_deepseek_named_aliases": "DeepSeekのモデル差し替えAPI名2種を除外"}
    scenario_table = [[spec_names[r["specification"]], percent(r["cumulative_change_pct"]),
        r["minimum_matched_series"], r["minimum_matched_providers"]] for r in scenarios]
    latest_lite = ROOT / "data/tokens/latest.csv"
    lite_rows = csv_rows(latest_lite) if latest_lite.exists() else []
    lite_count = len(lite_rows)
    lite_date = max((r["catalog_commit_at"][:10] for r in lite_rows), default="未取得")
    lite_snapshots = len(list((ROOT / "data/tokens/manifests").glob("*.json")))
    quality = json.loads((ROOT / "data/broadrouter/manifest.json").read_text())["quality"]
    quote_count = len(csv_rows(ROOT / "data/gpu/latest_quotes.csv"))
    h100 = rows("gpu_h100_series.csv")
    last_observed = max(r["week_start"] for r in h100 if r["source"] == "observed")
    partial_months = sorted({r["month"] for r in rows("token_monthly_links.csv")
                            if r["latest_source_month_incomplete"] == "True"})
    partial_note = (f'最新の不完全取得月（{", ".join(partial_months)}）は図の末尾から外した。'
                    if partial_months else "不完全取得月はない。")
    censored = [t for t in te if t["source_window_complete"] != "True"]
    censor_note = ("公開後42日の追跡期間が足りないため主表の数値を抑制したイベント：" +
        "、".join(f'{t["model"]}（{t["announcement_date"]}、履歴末尾まで'
                  f'{(dt.date.fromisoformat(token["last_date"])-dt.date.fromisoformat(t["announcement_date"])).days}日）'
                  for t in censored) + "。" if censored else "全登録イベントで取得元の履歴末尾は公開後42日以上に達している。")
    censor_note_en = ("Events without 42 days of source follow-up: " +
                      "; ".join(t["model"] + " (" + t["announcement_date"] + ")" for t in censored) + "."
                      if censored else "The source reaches at least 42 days after every selected event.")
    reconstructed, observed = gpu["reconstructed"], gpu["observed"]
    gpu_rows = []
    for name, key in [("復元系列", "reconstructed"), ("直接観測系列", "observed")]:
        r = gpu[key]
        gpu_rows.append([name, f'{r["first_week"]}〜{r["last_completed_week"]}', r["completed_rows"],
            percent(r["index_change_pct"]), percent(r["median_change_pct"]),
            f'{r["index_change_intervals"]}/{r["adjacent_intervals"]}'])
    japanese = f"""# AI計算資源価格とオープンウェイトモデル公開：全取得データの分析

公開版 v0.3。初回検証日：2026-12-05（日本時間）。
この文書の数値は保存済み入力から再生成する。更新履歴はGitコミット、取得日時は各manifestを参照。

## 1. 結論

**このデータでは、モデル公開と価格下落を結び付ける一方向の関係は確認できない。**
初回公開スナップショットではH100の復元指数は長期で下落したが、直接観測系列では中央値が下がる期間にも同じ提供元・地域を追う指数は上昇した。
トークン価格は既存APIの多くで据え置きであり、価格変更は少数の提供元に集中する。
価格の構成変化、観測間隔、モデルの中身の変更を分けることが、このデータの主な利用条件になる。

これは取得できた公開データ集合の記述分析であり、市場全体の推定や因果効果の推定ではない。
GPUはレンタル公示価格、APIはアーカイブされた公示価格である。GPU現物売買価格、取引価格、実際の請求額は含まない。

## 2. 使用したデータ

{table(["データ", "収録量", "期間・役割"], [
    ["H100復元指数", f'{reconstructed["rows"]}週', f'{reconstructed["first_week"]}〜{reconstructed["last_completed_week"]}、SkyPilotからの二次復元'],
    ["H100直接観測指数", f'{observed["rows"]}週（うち{observed["completed_rows"]}週確定）', f'{observed["first_week"]}〜{last_observed}、確定比較は{observed["last_completed_week"]}週まで'],
    ["GPU機種別週次履歴", f'{gpu["model_week_rows"]:,}点、{gpu["model_count"]}機種、{gpu["model_source_series"]}機種×出典系列', f'復元{gpu["per_source_model_rows"]["skypilot-catalog"]:,}点＋直接{gpu["per_source_model_rows"]["gpueconomy"]:,}点。開始日は機種ごとに異なる'],
    ["現在のGPU公示価格", f"{quote_count:,}行", "同時点の価格・地域・条件。長期変化とは別"],
    ["トークン価格履歴", f'{token["raw_rows"]:,}行、{token["provider_count"]}提供元', f'{token["first_date"]}〜{token["last_date"]}'],
    ["LiteLLM現況", f"最新{lite_count:,}カタログ行、保存{lite_snapshots}スナップショット", f"最新コミット{lite_date}時点。今回の長期分析には混ぜない"],
    ["公開重みイベント", str(len(events))+"件", "一次資料で確認した選択リスト。網羅的母集団ではない"]])}

GPU EconomyとBroadRouterの公開データを原バイトで取得し、取得元URL・SHA-256・取得時刻を保存した。
原データの再変換と公開CSVの一致を検査している。BroadRouterの「580」は提供元と系列名の組合せであり、
独立した基盤モデルが580種類あることを示さない。分析対象のUSD・非異常系列は{token["eligible_series"]}。
LiteLLMの行数も別名やホスト違いを含む。

出典：[GPU Economy公開データ](https://gpueconomy.com/data)、
[算出方法](https://gpueconomy.com/methodology)、
[BroadRouter履歴](https://broadrouter.com/data/llm-api-price-history/)。
データの定義は[方法書](../docs/methodology.md)、実ファイルは[データ一覧](../docs/status.md)にある。

## 3. GPU：中央値と価格指数は異なる

{table(["系列", "確定週の範囲", "週数", "同提供元の価格指数", "価格中央値", "指数が変わった区間"], gpu_rows)}

![H100の中央値と同一提供元指数](figures/h100_price_history.png)

復元系列では指数{reconstructed["first_index"]:.1f}→{reconstructed["last_index"]:.1f}、中央値{reconstructed["first_median_usd"]:.2f}→{reconstructed["last_median_usd"]:.2f} USD/GPU-hourとなった。
直接観測系列では指数{observed["first_index"]:.1f}→{observed["last_index"]:.1f}、中央値{observed["first_median_usd"]:.2f}→{observed["last_median_usd"]:.2f} USD/GPU-hourである。
安い提供元が追加されると中央値は下がり得る。同一提供元・同一地域の比率をつなぐ指数とは、問いが違う。
この符号の違いを「市場の値下げ」と一括して説明するのは誤りである。

復元指数の最小値は{reconstructed["min_index"]:.1f}で、最初の該当週は{reconstructed["min_index_first_week"]}である。
2系列は期間・提供元集合・作成方法が違うため接続していない。
機種別の全{gpu["model_source_series"]}系列は[機種別カバレッジ](../analysis/full_results/gpu_model_coverage.csv)に整理した。
一部機種は当初1提供元しかなく、機種別中央値の開始点と終点の比較には特に構成変化の影響がある。

初回の凍結監査では直接観測H100の13週について、各週の構成価格表から中央値・見積件数・提供元数を独立再計算した。
連鎖指数も公開小数1桁の丸め許容内で一致した。
これは算術・出典との整合性の確認であり、全提供元の請求額を確認したことを意味しない。

## 4. トークン価格：値下げはあるが、多くは据え置き

- 標準価格変更は{token["standard_changes"]}件：値下げ{token["standard_change_kinds"]["cut"]}件、
  値上げ{token["standard_change_kinds"]["rise"]}件、入力と出力が逆方向の変更{token["standard_change_kinds"]["mixed"]}件。
- 販促価格を跨ぐ変更{token["promo_changes"]}件は別枠にした。
- 複数回観測された{token["repeated_series"]}系列のうち{token["unchanged_repeated_series"]}系列、
  **{token["unchanged_repeated_pct"]:.0f}%は全観測で入力・出力価格が不変**。
- 標準価格変更{token["standard_changes"]}件のうち{deepinfra_changes}件（{100*deepinfra_changes/token["standard_changes"]:.1f}%）がDeepInfraに集中する。
  市場全体の値下げ頻度として一般化できない。
- 値下げ事例の変化率中央値は{percent(token["cut_change_median_pct"])}、値上げ事例は{percent(token["rise_change_median_pct"])}。
  入力75%・出力25%の固定シナリオであり、実際の利用量による加重ではない。

![提供元別の価格変更](figures/token_provider_changes.png)

{table(["提供元", "適格観測行", "系列", "複数観測系列", "値下げ", "値上げ", "逆方向"],
    [[r["provider"],r["eligible_rows"],r["series"],r["repeated_series"],r["cuts"],r["rises"],r["mixed"]] for r in providers])}

EUR{token["eur_rows"]}行はUSD統計に混ぜない。異常フラグ{token["anomaly_rows"]}行は除外する。
販促{token["promo_rows"]}行、両側ゼロ{token["zero_both_rows"]}行は保存した上で価格比率の主分析から分離した。
標準USD観測は{quality["eligible_standard_usd_rows"]:,}行、入力・出力とも正価格なら{quality["eligible_paid_standard_usd_rows"]:,}行。
「ゼロ」を欠損の代用にしていない。

## 5. 同じAPI名を追跡する試作指数

月ごとに同じ提供元・同じAPI系列が両月にある場合だけ価格比率を取り、まず提供元内で幾何平均、
次に提供元間を均等に幾何平均した。1社が多数のモデルを列挙することによる重みの偏りを抑える目的である。
月内は最後に取得された価格を使い、欠測月を埋めない。

入力75%・出力25%仕様の指数は、**{index_start}=100から{index_end}={end_index:.1f}（{end_index-100:+.1f}%）**となる。
{partial_note}

![同API名の試作価格指数](figures/token_monthly_index.png)

重要な制限：同じAPI名でもモデルの中身が変わる。新モデルへの乗り換え、品質改善、トークン化の違い、
利用量、キャッシュ・バッチ割引を調整していない。**この指数を「知能の価格」や全市場の支出デフレーターとは呼ばない。**
帯は入力比率を0/50/75/100%に変えたシナリオ範囲であり、統計的な信頼区間ではない。

共通期間2024-06〜2026-10を用いた感度分析：

{table(["仕様", "累積変化（入力75%）", "月間マッチ系列数の最小", "提供元数の最小"], scenario_table)}

Haikuの2024-11-02観測は、[公式API提供開始11月4日](https://platform.claude.com/docs/en/release-notes/overview)より前であり、事前表示価格を含む可能性がある。
確定した抽出誤りとはせず、原値保持と当該1行除外の双方を計算した。
DeepSeekのAPI別名にはモデル差し替えがあるため、その2系列を外す仕様も用意した。
仕様間の差は統計的誤差幅ではなく、測定対象と定義の違いである。

## 6. モデル公開の前後

GPUは公開前の確定週を基準とし、公開週から4週後の週末までの指数変化を示す。
APIは公開前42日以内の最終取得と、公開後42日以内の最終取得を同名系列で比較する。
同日に起きた順序は不明なので公開日当日の取得は除く。公開した企業自身のAPI提供価格も主表から除く。
APIの集計は提供元均等、入力75%の仕様である。

{table(["モデル", "公開日", "H100指数＋4週", "他社同名API価格", "系列 / 提供元", "価格不変系列"], event_table)}

![主要3イベントの比較](figures/release_comparison.png)

これは公開を挟む2取得時点の比較であり、変更が公開後に起きたことさえ区間だけでは決まらない場合がある。
公開後42日窓の中に価格変更区間全体が収まる場合と、窓に重なる可能性があるだけの場合を
[区間分類表](../analysis/full_results/token_interval_summary.csv)で分けた。

OpenAI o3の80%値下げ日は公式公告で2025-06-10と確認でき、Qwen3の42日後に相当する。
o3は主表の前後取得条件を満たさず、Qwen3行の集計には含まれない。公式公告で補完した区間分析の別事例である。
同じ窓にDeepSeek-R1-0528の公開もあり、OpenAIは推論基盤の最適化を値下げ理由として説明している。
時間的な近接だけで競合への対抗措置とは判定しない。
出典：[OpenAI公式公告](https://community.openai.com/t/o3-is-80-cheaper-and-introducing-o3-pro/1284925)。

R1の10日後にはMistral Small 3が公開されている。gpt-ossの16日後にはDeepSeek-V3.1が公開された。
さらにV3.1はモデル公開日8月21日と価格改定日9月5日16:00 UTCを分けて公告している。
[Mistral公式公告](https://mistral.ai/news/mistral-small-3/)、
[DeepSeek公式公告](https://api-docs.deepseek.com/news/news250821/)。
重なりは登録済みリスト内で検出しており、未登録の競合発表や供給要因がない保証ではない。

### 全登録イベントの主仕様

「—」は前後の確定観測不足。「追跡期間不足」は取得元の末尾が公開後42日に届かない。
各行の系列集合は異なる。行同士を独立な実験として平均・検定していない。
Llama 3.3は公式モデルカードの公開日であり、別の発表時刻は未確認。
「追跡完了提供元」は、その提供元の最終取得が公開後42日以上に達した数であり、窓内の日次観測を保証しない。

{table(["日付", "モデル", "復元GPU＋4週", "直接GPU＋4週", "他社API前後42日", "系列 / 提供元", "追跡完了提供元 / 全提供元"], all_events)}

{censor_note}
期間不足の比較で同じ変化率が複数仕様に現れても、頑健性を示さない。
全28/42/56日・日付±1日・入力比率4種・提供元群3種の結果は[感度表](../analysis/full_results/token_event_sensitivity.csv)にある。
窓幅を変えると対象系列も変わるため、時間幅だけの比較ではない。

## 7. 判定と不確かさ

{table(["分類", "内容"], [
    ["事実", "保存データにおける行数・変化数・価格比率・公開日の一次資料との対応"],
    ["推論", "中央値と同提供元指数の差には観測対象の構成が関係する。提供元集中は市場一般化を弱める"],
    ["仮説", "モデル公開が競争・効率化・推論需要を通じ価格を変える可能性"],
    ["不確実", "因果効果、実支払額、品質一定の価格、未観測の取引・変更、公開と価格改定の正確なラグ"]])}

観測間隔は中央値{token["gap_days_median"]}日、90パーセンタイル{token["gap_days_p90"]:.0f}日、
最大{token["gap_days_max"]}日。90日超が{token["gap_over_90_days"]}区間ある。
約1か月の間隔はモデル公開日の前後を精密に識別するには粗い。
非無作為の提供元選択、系列の生存、同名モデル差し替え、発表の重複があり、
独立標本を仮定したp値や合成標準不確かさを付ける根拠はない。
u_c・包含係数kは未推定。図のシナリオ幅や表示丸め幅をその代用にしない。

| H/T/D/C/U | 今回の扱い |
|---|---|
| H：反証可能な主張 | 選択した公開イベントの前後で、GPU指数と他社同名API価格が一律に低下する |
| T：最小検証 | 取得済み全履歴、正価格USD、確定週、欠測補間なし。期間不足を除き前後の対応がある系列のみ比較 |
| D：判定 | 一律低下という記述は支持されない。因果的な平均効果はUNCERTAIN |
| C：対立説明 | 推論基盤改善、供給・在庫・電力費、提供元追加、別モデル公開、API別名の差し替え |
| U：主要誤差源 | 取得ラグ、表示丸め、対象選択、価格と能力・実支払いの不一致。因果効果の誤差幅は未推定 |

## 8. ERROR CHECK

以下の具体的な監査件数は初回公開の凍結スナップショット（2026-12-05 JST）に対応する。
日次更新では保存データを別途検証し、凍結監査の再現も継続する。更新分の全構成価格表を再監査したという意味ではない。

- 全原データのハッシュ・正規化再生成：PASS。
- BroadRouter JSONとCSVの3,337行対応、161価格変更の独立再計算：PASS。
- H100直接系列13週の構成価格からの算術再計算：PASS。
- v0.2転記GPU112行・token16事例の原データ照合：PASS。
- 暫定週除外、右側打切り、販促・ゼロ・EURの分離、同日異時刻維持：実装し境界テスト済み。
- GPU最低価格と中央値の保存桁差：27行、最大0.005 USD/GPU-hour。値を変えず注記して許容。
- 原Waybackページ全件の人手再読、復元元SkyPilot全コミットとの個別再照合：未実施。
- モデル公開の因果効果：推定していない。

詳しい独立監査は[検証記録](../verification/SOURCE_AUDIT.md)。
一時領域消失後の再取得でも原21ファイルのSHA-256は一致し、同じ計算結果を再現した。

## 9. 応用・転用

- **産業組織論**：API価格改定の頻度、提供元集中、競合公開と自社価格改定のラグを区別する材料。
- **計量経済学**：観測区間しか分からない変更、重複イベント、欠測・標本選択を扱う教材と検証基盤。
- **機械学習システム**：同名モデルの改定・推論実装・キャッシュ・トークン化を価格に結び付ける追加調査の土台。
- **データ工学**：原データのハッシュ、再変換、取得日時、更新履歴、出典を持つ公開データパイプライン。

GPU利用率、tokens/s、品質ベンチマーク、実際の請求データを加えない限り、モデル企業の利益率は推定できない。
次に問うべきなのは、同じAPI名の価格変更と、より安い新モデルへの乗り換えのどちらを測りたいか、である。

## 10. 再現

~~~bash
python -m unittest discover -s tests -v
python -m src.pipeline validate
python -m verification.reproduce
python -m analysis.full
python -m analysis.report
# 図の再生成だけ追加依存が必要
python -m pip install -r requirements-analysis.txt
python -m analysis.render
~~~

Python 3.11以上。集計・検証は標準ライブラリのみ。図はMatplotlib 3.10.8・Agg backend・CPUで描く。
GPU性能測定は実施していない。原データ・正規化CSV・図と図の入力ファイルのSHA-256と算出元を保存し、乱数や外部モデル呼出しに依存しない。
ここで「全データ」とは取得済みの上記ソースの全行を意味し、全世界の提供元や全モデル発表の網羅を意味しない。
"""
    english = f"""# AI Compute Economics — full archive analysis

Version 0.3. Initial verification: December 5, 2026 (Japan time).
See the [complete Japanese report](analysis_ja.md), [methodology](../docs/methodology.md), and [source audit](../verification/SOURCE_AUDIT.md).

## Findings

The retrieved archives do not establish a uniform fall in GPU and API prices following open-weight releases.
These are descriptive comparisons of listed prices, not transaction prices, realized bills, or causal estimates.

- {token["raw_rows"]:,} token-price observations from {token["provider_count"]} providers; {token["standard_changes"]} non-promotional changes:
  {token["standard_change_kinds"]["cut"]} cuts, {token["standard_change_kinds"]["rise"]} increases, {token["standard_change_kinds"]["mixed"]} mixed moves.
- {token["unchanged_repeated_series"]}/{token["repeated_series"]} repeatedly observed provider/API-name series showed identical input/output prices in all archived observations.
- DeepInfra accounts for {deepinfra_changes}/{token["standard_changes"]} changes ({100*deepinfra_changes/token["standard_changes"]:.1f}%).
- H100 reconstruction: matched index {percent(reconstructed["index_change_pct"])} versus panel median {percent(reconstructed["median_change_pct"])} over {reconstructed["completed_rows"]} final weeks.
- Direct H100 observations: matched index {percent(observed["index_change_pct"])} versus panel median {percent(observed["median_change_pct"])} over {observed["completed_rows"]} final weeks.
- Prototype same-API-name provider-balanced index: {index_start}=100 to {index_end}={end_index:.1f}.
  This does not hold model quality or usage fixed. New names are not linked on entry.

![GPU prices](figures/h100_price_history.png)
![Price changes by provider](figures/token_provider_changes.png)
![Prototype token index](figures/token_monthly_index.png)
![Release comparisons](figures/release_comparison.png)

## Event comparison

{table(["Release", "Date", "H100 +4 weeks", "Other-provider tariffs", "Names/providers", "Unchanged"], event_table)}

GPU: previous complete week to the complete week beginning four weeks after the release week.
API: last capture strictly before and last capture strictly after, each within 42 days; releasing provider excluded;
input/output mix 75/25; equal geometric weights across providers.
An endpoint comparison may include a pre-release price change. The interval classification is a separate output.
The full event list has {len(events)} selected releases; windows overlap and the list is not exhaustive.

## Limits that matter

Median adjacent capture gap: {token["gap_days_median"]} days; p90: {token["gap_days_p90"]:.0f}; maximum: {token["gap_days_max"]}.
{censor_note_en}
Promotions, EUR observations, flagged anomalies, free/zero quotes, partial weeks, and same-day ordering are handled explicitly.
Identical API names can refer to different model revisions. Provider claims about optimization are context, not identified causes.
No p-values, quality adjustment, marketwide usage weights, or profit estimates are produced.
Source arithmetic for the initial frozen publication snapshot was independently checked; every underlying archived provider page was not independently reread.

## Reproduce

~~~bash
python -m unittest discover -s tests -v
python -m src.pipeline validate
python -m verification.reproduce
python -m analysis.full
python -m analysis.report
python -m pip install -r requirements-analysis.txt
python -m analysis.render
~~~

Python 3.11+; statistics and validation use the standard library. Plotting uses pinned Matplotlib and Agg on CPU.
Raw source bytes, source URLs, hashes, normalized data, all event comparisons, and selected sensitivity specifications are included.
"""
    report_dir = ROOT / "reports"
    report_dir.mkdir(exist_ok=True)
    (report_dir / "analysis_ja.md").write_text(japanese, encoding="utf-8")
    (report_dir / "analysis_en.md").write_text(english, encoding="utf-8")
    print("Built reports/analysis_ja.md and reports/analysis_en.md")


if __name__ == "__main__":
    main()
