# 保存済み画像のテスト登録（#139）

#138 の表示仕様を維持するオフライン処理。本番登録や公開を行わない。Python 3.11以上と Pillow を使用。解析テストはリポジトリ直下で実行する。

```sh
python tools/register_posters.py "$SAVED" "$STAGE"
python tools/register_posters.py "$SAVED" "$STAGE"
python tools/test_register_posters.py "$SAVED"
cmp "$STAGE/cardradar-photo-pilot.js" assets/cardradar-photo-pilot.js
```

- SAVED は取得済み JPEG（メディアID.jpg）のローカルディレクトリ。STAGE は専用の非公開作業ディレクトリ。外部通信はしない。既存11投稿の全画像がある場合は cmp で一致を確認する。テストの一部はこの固定スナップショット用。
- 入力は assets/cardradar-photo-osaka-nihonbashi.js の data.media。別のテスト投稿を登録する場合は次の形式の JSON を `--manifest FILE` で渡す。投稿キーは店舗非依存。URLはファイル照合用でアクセスしない。

```json
{"media":{"sample":{"image_urls":["https://pbs.twimg.com/media/sample.jpg"]}}}
```

- 毎回、対象全件のスナップショットを渡す。差分だけ渡すと、含まれない画像は生成JSで元画像に戻る。同一IDは1件とし、異なるIDでも同じ内容の解析を共有する。保存画像と表示画像の対応は呼び出し元で保証する。URLだけから内容差し替えは検知できない。
- STAGE/analysis.json にID、SHA-256、結果、バージョン、失敗種別を保存する。原画像・本文・URLは保存しない。毎回読み直し、同一内容は再解析しない。画像差替え、キャッシュ破損、VERSION または Pillow の変更で再解析。検出条件を変える際は VERSION を上げる。不明は unknown として再利用し、必要時は `--retry` で全件再判定する。欠落・破損・境界不整合などは毎回再試行。
- JPEGのみ、16 MiB以下、1600万画素以下、短辺128px以上、回転指定なし。対象外は理由を記録し元画像。#135 の日付帯・フッター等の規則は他デザインでの正しさを保証しない。
- STAGE/cardradar-photo-pilot.js をテスト用の同名アセットとして読み込む。既存の判定表は全置換し、#137 の overview と各ビューをそのまま使用する。新しい投稿自体のHTMLや写真URLの生成は行わない。静的な対象投稿に一致するIDだけが表示に使われる。両パスでキャッシュを無効にして確認する。
- 単一ライターで各ファイルを同一ディレクトリ内の一時ファイルから置換する。2ファイル一括のトランザクションではない。生成エラー時は旧ファイルを新しい版として配信せず再実行する。analysis.json は非公開の再利用用で配信不要。

## 実登録への接続案（要承認）

現行の .github/workflows/process-manual-post.yml は登録内容と oEmbed のHTMLまたはエラーを manual_posts.json に追加し main に push する。assets/manual-posts-integration.js の埋め込み表示は、写真ごとの保存済みバイト列やエリア用 data.media を提供しない。現在の登録先に解析コマンドを足すだけでは利用できない。

1. 承認済みの画像保存経路がある場合のみ、投稿ID、画像順、メディアID、保存済みJPEGを受け取る。URLだけなら取得せず従来表示を維持する。画像取得の権限・費用・保存期限は別途判断する。
2. 既存登録の成功を条件に、独立した非必須の工程で、掲載対象の全件マニフェストと非公開キャッシュを解析コマンドに渡す。実行を直列化し、失敗しても投稿の登録結果を巻き戻さない。集計とエラー種別だけを通知する。
3. 写真表示対象だけをエリア用の店舗別・新着順・mediaへ同時に反映し、埋め込みとの二重表示を防ぐ。生成JS、エリアJS、読込参照の版を同期して検証後に一括で切り替える。キャッシュ・画像原本を公開Gitへ追加しない。登録用IssueやActions、本番公開の変更には個別承認が必要。
4. ローカル解析自体のAPI呼出は0。実運用ではPillow導入、画像読み出し、CPU時間、非公開キャッシュ保管が増える。利用枠・ランナー単価・保存先が未確定のため追加費用は未算定。
