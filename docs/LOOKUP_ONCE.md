# 初回実測の承認票と手順（#174 → #176）

## 結論

実行はロック中。初回の永続先は非公開の Cloudflare R2 Standard に決定。既存リポジトリのGitHubホスト型runnerと既存Bearerを使う設計。AWS S3新設は保留。R2契約・作成・設定・実測は未実施。単発の固定予約と結果保管に限定し、定期運用の共有台帳とは分ける。複数同時更新や月間予算・除外IDの一括確定が必要になった時点でD1等を再検討する。今回のキーを差し替えて繰り返さない。

## 商用利用と料金（2026年12月確認）

[現行契約](https://www.cloudflare.com/terms/)・[2027年1月15日改定版](https://www.cloudflare.com/terms-update/)・[Developer Platform固有条件](https://www.cloudflare.com/service-specific-terms-developer-platform/)を参照。R2を自社サービスの保存基盤に使うことへの非商用限定は確認されない。Cloudflareへのアクセス自体の再販売は別で、利用上限回避は禁止。運営者がコンテンツの権利・法令・プライバシー・利用者対応に責任を持つ。無料枠も無条件の利用許諾ではない。購読時点の契約・改定版、Xと各権利者の許可を別々に確認する。

[公式料金](https://developers.cloudflare.com/r2/pricing/)は米ドル建て。Standardのみ月10 GB-month、Class A 100万回、B 1,000万回まで無料。R2からの直接転送は無料。Infrequent Accessは無料枠対象外。超過はA 100万回ごと$4.50、B 100万回ごと$0.36。保存は日別ピークの月平均で、超過分を単位ごと切上げ。現行$0.015/GB-month、2027年1月1日以降の新規・再購読は$0.0185、従来の従量契約も3月15日から同額。
- 単発で最大96MiBのJPEGと少量の記録、PUT 2回、受領GET 2回なら他の使用がなく無料枠内でR2 $0見込み。管理画面の一覧・検証用操作などは別途加算。Xや他サービスの費用を含まない。
- 月合計11.1 GB-month、A 1,000,001回、B 10,000,001回なら超過2 GB-month＋A/B各1単位。現行$4.89、改定後$4.897（税・為替等別）。従量課金で無料枠はハード上限ではない。使用量・請求通知を確認し、追加課金を許可しない場合は枠の余裕や他用途の競合が不明なら停止。

## iPhoneからの準備（承認後）

1. Safariで [Cloudflare管理画面](https://dash.cloudflare.com/) を開き対象アカウントの Storage & databases → R2 Object Storage と Billing で購読・使用量・支払条件を確認。未契約なら[checkoutによる購読](https://developers.cloudflare.com/r2/get-started/)は別途承認してから。未作成のアカウントも同様。
2. 承認後、専用Standardバケットを既定のグローバルエンドポイントで用意。公開用r2.devと独自ドメイン、外部連携は無効のまま。署名者は[対象バケットだけの Object Read & Write](https://developers.cloudflare.com/r2/api/tokens/)を使用。トークンは書込専用ではなく読取・一覧も可能。管理者の安全な環境で保持し、runnerには渡さない。
3. 以下の対象・費用・権利・保存期限を確認し、専用workflow登録、期限付きSecrets、実測を別々に承認。署名作成は管理者の信頼できる端末でSDKを使う。iPhoneの管理画面だけで完結すると仮定しない。GitHubの Settings → Secrets and variables → Actions で設定後、登録済みSHAと承認期間を照合して本人が手動で一度だけ起動。現段階で操作しない。

- 過去の f5f2a2e はCMS暗号文をログへ分割出力した。ログは永続予約・単一書込・失効を保証しない。鍵の再利用・暗号文の公開・Artifacts・cache・公開Gitでの保管は行わない。
- GitHubホスト型runnerのSQLiteはジョブ終了時に消える。固定キーの予約を外部に先に確定する。GitHubの同時実行制限だけでは別dispatchを防げない。管理者権限と既存workflowのSecret名は確認できたが、値・有効性・実行環境ポリシーは未確認。

## 事前に一括で決定する項目

1. 選別した1〜3件のURL、投稿ID、アカウント、店舗、分類、確認済み著者ID、許諾記録、登録スナップショット、期限、実行責任者。初回は未登録の選別済み対象または承認した直近追記だけ。再取得済み・削除対象を手元の台帳でも除外する。著者IDが不明な場合に別APIを暗黙に追加しない。
2. [Lookup](https://docs.x.com/x-api/posts/get-posts-by-ids) は1回。最大Post 3×$0.005＋User 3×$0.010＝$0.045、180円/$なら8.1円。[料金](https://docs.x.com/x-api/getting-started/pricing)と契約・拡張課金・為替税・転送・S3 PUT/GET/保存・runner費用を事前確認。実費上限の保証なし。月1,000円中650円を新規取得枠とし、当月残枠を0.1円単位で確認、最大81単位を予約。自動チャージ停止、残高、同時利用なし、前後のConsole照合が条件。未知費用は停止。
3. 写真は別承認。最大4枚/件、12枚、8MiB/枚、合計96MiB、16MP/枚。公式添付JPEGのみ。承認なしはLookupのみで画像取得0。投稿単位で全添付の一時保存・分割検証が許される場合だけ有効化。写真以外や不整合は停止。公開表示許可と区別する。
4. 保存先管理者が非公開・パブリックアクセス全面遮断、TLS限定、[標準の自動保存時暗号化](https://developers.cloudflare.com/r2/reference/data-security/)、閲覧者を担当者のみ、runnerは2キーへの条件付き書込のみとする。既存バケットの他用途と混ぜない。バージョン・複製・バックアップ・アクセスログに署名や削除対象を残さない。結果は受領・照合後直ちに削除、遅くとも24時間以内を提案。予約は再送防止と当月照合に必要な最小期間のみ。削除要求時は先に実行経路を無効化し全コピーを消去する。[ライフサイクル](https://developers.cloudflare.com/r2/buckets/object-lifecycles/)は期限後通常24時間以内のため補助に限定し、手動削除と確認を行う。予約の早期削除は禁止。保持期限と削除担当を承認する。
5. [X表示要件](https://docs.x.com/developer-terms/display-requirements)・[開発者ポリシー](https://docs.x.com/developer-terms/policy)、契約上の取得・解析許可を確認。公開は別判断。編集・削除・非公開は隔離し履歴IDの再掲を止める。旧Git履歴/配布物、非公開申請窓口、同意前の外部読込防止とプライバシー告知は未解決。写真・本文の公開、サイト反映は本手順に含めない。

## 管理者による準備（別承認後のみ）

- [R2 S3互換仕様](https://developers.cloudflare.com/r2/api/s3/api/)に従い、専用バケットの cardradar/first-lookup/reservation.json と result.zip を使用。If-None-Match: * は原子的で、既存キーなら412。異常時は追加送信しない。署名で条件を固定し、AWSのバケットポリシー・SSE-S3指定ヘッダー・ACL・S3 Object Lockを前提にしない。署名URLは期限内に再利用可能なので、予約を削除すると再作成できる。署名失効と起動停止まで両キーの削除・他経路での書込を禁止。実測前に別承認の無害な試験キーでPUT成功、再PUT 412、条件欠落拒否、非公開GET、匿名拒否、削除を確認し、不一致なら停止。
- 非公開JSONの項目は tools/test_lookup_once.py の Entry.setUp 参照。registrations は既存フォームの5項目、authors はID対応表、registered_snapshot は manual_posts.json の fingerprint、appended は登録前なら0、追記済みなら末尾件数。terms / cost_known / balance_checked / no_auto_charge / exclusive / retention_checked を確認。photos と photo_rights は既定false。expires はタイムゾーン付き、実行から1時間以内。
- 追加レビューで tools/lookup_once.py の APPROVED に ticket の fingerprint を固定。非公開ticketに r2_host（32桁の小文字16進アカウントID.r2.cloudflarestorage.com）と r2_bucket（専用バケット名）を含め、公開Gitには値を置かない。既存Actionsは変更せず専用 workflow_dispatch を別承認で既定ブランチに登録する。main更新・Pages副作用も要承認。所有者、固定main SHA、初回attempt、明示確認、concurrency固定・cancel-in-progress無効、contents:read、checkout認証保持なし、依存固定、デバッグ無効、タイムアウト、第三者コードへのSecret引渡し禁止。公開ログに入力や例外を展開しない。
- 署名者は [署名付きURL](https://developers.cloudflare.com/r2/api/s3/presigned-urls/) を2本生成。SDKのPutObject、region auto、SigV4、path style（ホスト直下にバケット名）、IfNoneMatch="*"、不要な自動checksumなし、署名ヘッダー host;if-none-match、値 *、有効1時間以内でticket期限を覆う。臨時の保護されたSecrets RESERVE_PUT・RESULT_PUT・MEASUREMENT_TICKET に設定。実際の署名検証はR2側。候補は認証スコープ、期限、キーと署名対象ヘッダーを事前照合する。URL・ticketをチャット、Issue、dispatch入力に貼らない。既存Bearerは再発行・複製せず、同名の環境変数に当該stepだけで渡す。APPROVED_SHA は独立に照合した登録SHA。明示承認時のみ MEASURE=approve-one-lookup、写真許可時のみ PHOTOS=approve-12-96MiB。
- runner専用の非公開作業ディレクトリで `python -B tools/lookup_once.py` を1回。現候補はSecret参照前にLOCKED終了する。予約PUT成功後のみLookup、写真にBearerは渡さない。転送・HTTP異常・不一致・期限切れでは即停止。自動リトライなし。
- 担当者は非公開で2オブジェクトを取得し、予約のticketハッシュ・SHA・run・件数と結果ZIP内receipt.jsonを突合。展開前にファイル名とサイズを制限し、JPEGのSHA-256・寸法・解析結果を照合。ZIP自体は平文なので受領先も暗号化・所有者限定とする。秘密・生応答は保存しない。結果欠落、応答不明、412/409時も再送禁止。予約は実送信の証明ではない。Console照合後に一時Secretsを除去し、署名失効・起動経路停止・削除確認を記録。継続利用には永続台帳へ精算・除外を反映する。

オフライン試験は `python -B tools/test_lookup_once.py SAVED`。模擬HTTPで入口・予約競合・429・写真分離・ZIP復元を確認する。R2実署名やバケット権限、実APIの応答、GitHub実行権限の動作試験は含まない。
