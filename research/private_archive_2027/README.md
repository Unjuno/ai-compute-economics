# CP57 — 非公開原資料の実復元と週次保存手順

2026-12-09 JST。CP56の最終CI [48227557012](https://github.com/Unjuno/ai-compute-economics/actions/runs/48227557012) 全3ジョブPASS。研究ブランチをCP56のmainへ非強制fast-forwardした。今回の変更は保存・復元の補助であり、凍結台帳、価格系列、観測予定、本番予測停止を変更しない。

## 実証された復元

[実行状態](../execution_status.json)に記録された非公開ZIPをLibraryから取得。603,388 bytes、保存時SHA-256と一致。30 ZIP entries（28 payload + manifest + README）、9,174,525 payload bytes、28/28 file hashesとmanifest membership一致。CP45/50の12ファイルはハッシュ検査のみ。元の50文書fingerprintに対する本文は含まれていない。

CP46/49の16ファイル、7,099,542 bytesを新しいローカル領域に復元し、3収集コードと2設定のGit blobを既存公開履歴と照合。元の3コア受領書hashはCP46公開記録と一致、GPU受領書Git blobはCP49公開記録と一致した。元アーカイブを上書きしない。

| 検証器 | 受領書 | 原応答 | 結果 |
|---|---:|---:|---|
| CP46取得時の固定core | 3 | 5 | PASS |
| 現行core（CP49共有コードと同一Git blob） | 3 | 5 | PASS |
| CP49取得時の固定GPU＋共有core | 1 | 2 | PASS |

上のcore二行は同じ3受領書の二つの再生であり、6件の独立取得ではない。GPUの現行検証器の実アーカイブ再生は今回未実行（現地作業環境に現行ソースの全バイトを取得できなかった）。取得時コードは公開済みのblob pinに一致することを確かめてから隔離してオフライン実行した。

新しいtransportで16ファイルを一時ZIPに再梱包し、別の一時領域に復元、16/16 hashes一致。復元後にも同じ3検証を実行。元storeは変化なし。新しいZIPは試験用で永続保存していない。非公開原本文をGitに追加していない。実取得は全件ad-hoc。予定観測成功0件、production forecast 0件のまま。[詳細記録](baseline_result.json)。

## 今後の週次運用

既存の収集器・検証器を先に実行する。コア・GPUを別のprivate storeに置き、書き込みを停止した状態で梱包する。下のコマンドの例示パスは実際の環境へ置換する。既存の保存先に上書きしない。ZIPのSHAはZIP自体とは別に記録し、保存後に実際に再取得できることも確認する。

```sh
python -m src.prospective verify --store /private/core
python -m src.prospective_gpu verify --store /private/gpu
python -m research.private_archive_2027.archive pack --core /private/core --gpu /private/gpu --archive /private/new-week.zip
python -m research.private_archive_2027.archive verify /private/new-week.zip --sha256 SAVED_SHA256
python -m research.private_archive_2027.archive restore /private/new-week.zip --sha256 SAVED_SHA256 --destination /private/new-restore
python -m src.prospective verify --store /private/new-restore/cp46_capture_store
python -m src.prospective_gpu verify --store /private/new-restore/cp49_gpu_store
node research/prospective_support_2027/audit.mjs --stores /private/new-restore/cp46_capture_store /private/new-restore/cp49_gpu_store
```

ZIPは最大6000 entries、単一32 MiB、総展開量4 GiB、manifest 2 MiB。内容名hash、全payloadのsize/hash、manifest membership、重複、外部hashを検査。新規アーカイブを既存パスに置換しない。復元先は新規privateディレクトリだけ。元のCP45/50のZIP部分は検査するが週次storeとして展開しない。アーカイブ内コードをtransportが実行することはない。未検証のcollector版・config版は別途固定版で検証する。輸送byte検証と価格・受領書の意味検証は別。

容量上限、固定圧縮率やファイルメタデータ、実行時計、Library保管継続、並行更新・突然の電源断・実schedulerの全権限は未保証。容量が上限に達する場合は事前に分割設計を決め、失敗した保存を成功扱いしない。週ごとの新しい累積ZIPは旧版を置換しない。ソースごとの権利を維持し、原資料はprivateのまま（Coin Metrics CC BY-NC4.0等）。実アーカイブの外部hash一致は真正性署名や初回公表時点の証明ではない。

## 検査

H: 固定された原資料を、元と一致するバイトで新領域へ復元し意味検証できるか。
T: 実4受領書・7原応答、28 payload照合、16 storeファイルround-trip。Python3.13.5の標準ライブラリ、CPU、ネットワークなし。新規transportの8拒否ケースはローカルの合成fixtureで検証。追加CIはCP56の7週合成fixtureを梱包・復元して現行両collectorとCP54g reportの一致、同じ8拒否ケースを要求する。
D: 実復元PASS、取得時意味検証PASS。追加CIは当該commitの実際の結果で判定する。
C: 未取得原本、復元不能、版の不一致、破損、空/不完全storeを実観測と誤認する場合。
U: 市場測定誤差・外部時点保証は検証対象外。実取得済みad-hocが未来の運用成功を保証しない。

```sh
python -m research.private_archive_2027.selftest
```

次の実証は最初の予定週の保存と別実行での再取得。4週pilotと前向き最終設計が終わる前に本番予測を発行しない。
