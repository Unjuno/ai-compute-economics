# CP58 — 現行検証器による実原本再生と週次実行手順

2026-12-10 JST。基準main `e45e3509ec1ca3022d3162427c157c2ba0d5a7f6`。CP57 CI [48244340173](https://github.com/Unjuno/ai-compute-economics/actions/runs/48244340173) の全3ジョブ成功を確認。直近mainのlegacy price refreshは別処理。凍結研究・予測停止を変更しない。

## 実原本の検証結果

[結果JSON](current_baseline_replay.json)。保存済み603,388 bytesのZIPの外部SHA256、28内部payload hashesを照合し、16 store files（7,099,542 bytes）を新規一時領域へ復元。現在のコアコードとGPUコード・各設定のGit blobを確認して、Python3.13.5で実行。コア3受領書5応答、GPU1受領書2応答とも現行verify PASS。GPUコードは取得時固定版から現行版への差分を適用し、復元後の全bytesのGit blob一致を確認して実行した。固定as-of 2026-12-09T19:17:00Zで208 planned slots、4 ad-hoc、0 scheduled success、forecast_ready=false。全store file hash前後一致。CP57の過去のNOT_RUNは当時の正しい記録として保持する。今回新たに得たのは再生結果であり新規市場観測ではない。

## 週次運用

[run.py](run.py) は既存CP46/49 collectorとCP57 transportを組み合わせる。入力は前回の**実際に保存された**累積ZIPと独立記録したSHA256。最初だけCP57の固定legacy archive。二回目以降は前回のstage.jsonを要求し、復元された受領書一覧の完全一致を検査する。実行前に最新の公開観測記録とprivate保存記録から正しい前回版を選ぶ必要がある。古いZIPを意図的に選ぶことを防ぐ外部の台帳や異なるホスト間のロックではない。未保存の実取得を含む作業領域を廃棄して取得し直さない。

```sh
python -m research.weekly_operations_2027.run stage --prior /private/prior.zip --sha256 SAVED_SHA256 --week 2026-12-13 --workdir /private/new-run
# 2回目以降は上の引数に --previous /private/prior-stage.json を追加する。
# cumulative.zip と stage.json を非公開保存し、実際の別取得コピーを検証する。
python -m research.weekly_operations_2027.run verify-copy --archive /private/retrieved.zip --report /private/new-run/stage.json --destination /private/verify-restored
```

stageは実時計で最新の完全に閉じた予定UTC日曜のみ受け付ける。期限を過ぎた週は取得し直さず、missing closureを追加。既にattemptがあるsource/weekは失敗・部分成功も含め自動再試行しない。各source開始直前に期限を再検査し、期限を超えた場合はネットワークを呼ばない。既存受領書は保持する。取得済み原本のverify→累積ZIP作成→CP54g診断の順に実行し、診断失敗でもZIPを残す。失敗時はworkdirを保持する。stage.jsonはreceipt index、208枠、archive hash、比較支持要約を保存するが、remote persistenceをfalseのままにする。

verify-copyは保存後に取得したZIPを新領域へ復元し、現行両collectorで全受領書と記録時点の208枠を照合する。コードはremoteから取得した事実を自分で証明できない。運用者は実際のprivate Library保存と別取得の成功証跡を確認してから、元の受領書・許諾範囲の派生集計・hash・結果のみappend-onlyで公開する。private pathや原bodyを公開しない。保存失敗・取得先不明・別取得不能は未完了として記録する。stage.json自体も非公開保管する。

## ERROR CHECK

```sh
python -m research.weekly_operations_2027.selftest
```

合成fixtureで週閉鎖直前、4source一回だけの取得、部分欠測再試行抑止、期限後5 missing closure、古い週・未来受領書・前回版不一致・保存後の受領書一覧/時点集計不一致を検査する。CIのPython3.12/Node22。実際の4週pilot成功、本番予測、外部保存の永続性は主張しない。既存の自動実行は2026-12-15朝初回予定の52回、設定変更なし。

H: 既存の取得/復元/検証を結合しても実受領書とas-of状態が保持される。
T: 固定実原本1 archiveとoffline合成境界テスト。実時計・実HTTPを使う予定週はまだ始まっていない。
D: 実原本の検証はPASS。コードの合否は対象commit CIで判定。初回の実stage→非公開保存→別取得→verify-copyは未実施。
C: 前回archiveの選択間違い、保存環境障害、途中中断、並行実行、供給元変更。過去版の削除や再取得による置換は禁止。
U: 原データの真実性、外部時刻、市場代表性、長期ストレージ継続は未保証。
