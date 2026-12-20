# CardRadarの差分更新（公開前の検証）

旧ページのレンダラーはそのまま。作業ブランチの検証では、本番の Pages 設定・公開データ・定期実行には手を加えません。

```sh
python3 -m unittest discover -s tools -p 'test_cardradar*.py' -v
python3 tools/smoke_cardradar_replay.py
python3 tools/run_cardradar_x_refresh.py --fixture /path/to/responses.json --out /tmp/cardradar-bundle
```

出力先は毎回新しいディレクトリを指定します。snapshot.json に投稿と検索ごとのカーソル、site/ に既存レンダラーで生成したサイトを保存します。データの途中失敗、画像の不足、ページ上限超過では古い出力を更新しません。画像のない新着は元投稿へのリンクに分け、既存投稿と新着画像の表示方式を変えません。

実APIモードは `--live-preview`、`CARDRADAR_ENABLE_PAID_X=1`、前回状態、既存のBearerトークンが明示されたときだけ使えます。それでもサイトは公開しません。ドラスタ3アカウントを対象に、初回は設定した開始時刻から、2回目以降はアカウントごとの since_id 以降を取得します。既定は各店最大1リクエスト、1回10件です。途中までの結果は保存しません。実APIモードの呼び出しや実データでの試運転は未実施です。

定期運転を始める前に、費用上限・失敗時の停止条件を決める。前回成功の状態を再利用し、完成出力だけをPagesへ明示的にデプロイするジョブを設定する。現行のブランチ公開設定では、GITHUB_TOKEN からの push だけでPages公開されるとは限らないため、そこも試運転で別途確認する。
