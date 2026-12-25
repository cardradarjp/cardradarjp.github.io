# 初回実測の承認票と手順（#174）

## 結論

実行はロック中。#173 の永続運用とは分け、初回は既存公開リポジトリのGitHubホスト型runner、既存リポジトリSecret CARDRADAR_X_BEARER_TOKEN、管理者限定の既存非公開S3領域への署名付き条件PUTを推奨する。S3の存在・利用権限・課金条件は未確認。利用可能な領域がなければ新設と費用を別途承認するか実測を保留する。定期運用は [#172の共有台帳案](REGISTRATION_BRIDGE.md) の別判断。今回のキーを差し替えて繰り返さない。

- 過去の f5f2a2e はCMS暗号文をログへ分割出力した。ログは永続予約・単一書込・失効を保証しない。鍵の再利用・暗号文の公開・Artifacts・cache・公開Gitでの保管は行わない。
- GitHubホスト型runnerのSQLiteはジョブ終了時に消える。固定キーの予約を外部に先に確定する。GitHubの同時実行制限だけでは別dispatchを防げない。管理者権限と既存workflowのSecret名は確認できたが、値・有効性・実行環境ポリシーは未確認。

## 事前に一括で決定する項目

1. 選別した1〜3件のURL、投稿ID、アカウント、店舗、分類、確認済み著者ID、許諾記録、登録スナップショット、期限、実行責任者。初回は未登録の選別済み対象または承認した直近追記だけ。再取得済み・削除対象を手元の台帳でも除外する。著者IDが不明な場合に別APIを暗黙に追加しない。
2. [Lookup](https://docs.x.com/x-api/posts/get-posts-by-ids) は1回。最大Post 3×$0.005＋User 3×$0.010＝$0.045、180円/$なら8.1円。[料金](https://docs.x.com/x-api/getting-started/pricing)と契約・拡張課金・為替税・転送・S3 PUT/GET/保存・runner費用を事前確認。実費上限の保証なし。月1,000円中650円を新規取得枠とし、当月残枠を0.1円単位で確認、最大81単位を予約。自動チャージ停止、残高、同時利用なし、前後のConsole照合が条件。未知費用は停止。
3. 写真は別承認。最大4枚/件、12枚、8MiB/枚、合計96MiB、16MP/枚。公式添付JPEGのみ。承認なしはLookupのみで画像取得0。投稿単位で全添付の一時保存・分割検証が許される場合だけ有効化。写真以外や不整合は停止。公開表示許可と区別する。
4. 保存先管理者が非公開・パブリックアクセス全面遮断、TLS限定、SSE-S3、閲覧者を担当者のみ、runnerは2キーへの条件付き書込のみとする。既存バケットの他用途と混ぜない。バージョン・複製・バックアップ・アクセスログに署名や削除対象を残さない。結果は受領・照合後直ちに削除、遅くとも24時間以内を提案。予約は再送防止と当月照合に必要な最小期間のみ。削除要求時は先に実行経路を無効化し全コピーを消去する。保持期限と削除担当を承認する。
5. [X表示要件](https://docs.x.com/developer-terms/display-requirements)・[開発者ポリシー](https://docs.x.com/developer-terms/policy)、契約上の取得・解析許可を確認。公開は別判断。編集・削除・非公開は隔離し履歴IDの再掲を止める。旧Git履歴/配布物、非公開申請窓口、同意前の外部読込防止とプライバシー告知は未解決。写真・本文の公開、サイト反映は本手順に含めない。

## 管理者による準備（別承認後のみ）

- バケットのリージョン別ホストと固定プレフィックス cardradar/first-lookup/ を専用に確保。reservation.json と result.zip は存在しないことを確認。署名者は対象2キーのPutObject限定。バケットポリシーでも [If-None-Match: *](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) を必須化し、実行中の削除・上書きは禁止。担当者は別権限で読取・検証する。空の検証用キーで署名・拒否・読取・消去を確認後に進む。今回は実施していない。
- 非公開JSONの項目は tools/test_lookup_once.py の Entry.setUp 参照。registrations は既存フォームの5項目、authors はID対応表、registered_snapshot は manual_posts.json の fingerprint、appended は登録前なら0、追記済みなら末尾件数。terms / cost_known / balance_checked / no_auto_charge / exclusive / retention_checked を確認。photos と photo_rights は既定false。expires はタイムゾーン付き、実行から1時間以内。
- 追加レビューで tools/lookup_once.py の APPROVED に ticket の fingerprint、HOST に承認ホストを固定。既存Actionsは変更せず専用 workflow_dispatch を別承認で既定ブランチに登録する。main更新・Pages副作用も要承認。所有者、固定main SHA、初回attempt、明示確認、concurrency固定・cancel-in-progress無効、contents:read、checkout認証保持なし、依存固定、デバッグ無効、タイムアウト、第三者コードへのSecret引渡し禁止。公開ログに入力や例外を展開しない。
- 署名者は [署名付きURL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) を2本生成。PUT、SigV4、署名ヘッダー host;if-none-match、値 *、有効1時間以内でticket期限を覆う。臨時の保護されたSecrets RESERVE_PUT・RESULT_PUT・MEASUREMENT_TICKET に設定。URL・ticketをチャット、Issue、dispatch入力に貼らない。既存Bearerは再発行・複製せず、同名の環境変数に当該stepだけで渡す。APPROVED_SHA は独立に照合した登録SHA。明示承認時のみ MEASURE=approve-one-lookup、写真許可時のみ PHOTOS=approve-12-96MiB。
- runner専用の非公開作業ディレクトリで `python -B tools/lookup_once.py` を1回。現候補はSecret参照前にLOCKED終了する。予約PUT成功後のみLookup、写真にBearerは渡さない。転送・HTTP異常・不一致・期限切れでは即停止。自動リトライなし。
- 担当者は非公開で2オブジェクトを取得し、予約のticketハッシュ・SHA・run・件数と結果ZIP内receipt.jsonを突合。展開前にファイル名とサイズを制限し、JPEGのSHA-256・寸法・解析結果を照合。ZIP自体は平文なので受領先も暗号化・所有者限定とする。秘密・生応答は保存しない。結果欠落、応答不明、412/409時も再送禁止。予約は実送信の証明ではない。Console照合後に一時Secretsを除去し、署名失効・起動経路停止・削除確認を記録。継続利用には永続台帳へ精算・除外を反映する。

オフライン試験は `python -B tools/test_lookup_once.py SAVED`。模擬HTTPで入口・予約競合・429・写真分離・ZIP復元を確認する。S3実署名やIAM、実APIの応答、GitHub実行権限の動作試験は含まない。
