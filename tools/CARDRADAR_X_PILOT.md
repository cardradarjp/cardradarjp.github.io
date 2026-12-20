# CardRadar 自動収集の試作

これは公開ページを書き換えない試作です。旧 Playwright 巡回と GitHub Actions の定期実行は再開しません。Python 3.11 以降、追加パッケージ不要です。

- 対象はドラゴンスター日本橋本店・2号店・3号店。
- X公式の Recent Search から画像付き買取投稿を候補にします。返信・リポストは検索で除外し、BOX・他TCGの一部は取得後に除外します。完全な分類器ではありません。
- 出力は店舗名・投稿日時・Xへのリンクだけです。画像や本文は公開ファイルに保存しません。
- 通常利用では勝手に通信しません。手動で --live を指定すると公式APIに最大1回、最大10件の検索を行います。APIの料金が発生し得ます。トークンは環境変数 CARDRADAR_X_BEARER_TOKEN に設定し、チャットやリポジトリに貼り付けないでください。
- 定期実行と公開を有効にする前に、X Developer Console の実際の価格・利用枠・上限と、結果件数・誤検出を確認します。ライブ検索、購入、定期実行、公開設定の変更は試作段階では未実施です。

## オフラインで確認

    python -m unittest discover -s tools -p 'test_cardradar_x_pilot.py' -v
    python tools/cardradar_x_pilot.py --show-query

## 課金確認後の初回実測

    python tools/cardradar_x_pilot.py --live --hours 3

2ページ目がある場合は、データを取りこぼした状態で成功扱いせずに終了します。料金は取得した投稿等によって変わります。公開時は元投稿リンクを優先し、本文・画像の再掲はXの表示要件と権利を確認してから追加します。
