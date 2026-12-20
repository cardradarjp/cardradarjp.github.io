# CardRadar API版の無課金プレビュー

X APIを呼び出さずに、API形式の架空データを既存CardRadar表示へ渡す試作です。
既存サイト・定期更新・本番データは変更しません。

```sh
python3 -m unittest discover -s tools -p test_cardradar_api_view.py -v
python3 tools/build_cardradar_api_preview.py --output /tmp/cardradar-preview
```

確認対象は、初期の店舗別表示、新着順／店舗リスト、種別の絞り込み、複数画像、画像拡大、ドラスタの縦3・4・6分割、一般画像の2・4分割、画像を表示できない投稿から元投稿へのリンクです。価格、画像、投稿はすべて架空の見本です。

`cardradar_api_view.convert` はファイルから読み込んだX API v2応答の投稿・投稿者・添付画像を対応付けます。通常は画像URLを表示しません。実際の再表示には画像ごとの明示的な許可判定が必要です。許可がない場合はリンク表示用に残します。表示と画像の権利は本番化前に確認します。

`next_since_id` は全ページの保存が完了したときだけ進みます。テスト用であり、本番のAPI取得、保存、定期実行にはまだ接続していません。

公開前に残る項目: 実レスポンス1回の互換性確認と必要な表示要件の確認。課金を伴う試運転はここでは実行しません。
