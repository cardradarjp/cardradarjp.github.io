# 初回の非公開Lookup（#192）

未登録。docs/lookup-once.yml.disabled の false、sign_lookup.ENABLED=False、lookup_once.APPROVED=None で停止する。現行の登録、公開画面、R2試験とは独立。#171〜177 の登録差分・取得・解析と現行 r2_probe.lookup_puts を使用。オフライン確認はリポジトリ直下で python3 -B tools/test_private_lookup.py を実行する。試験中の保存成功表示はメモリ上の模擬応答だけを示す。

## 別承認で準備するもの

- 本人が既存の登録書式から新規1〜3件を選ぶ。既知の著者数値IDを別途照合し、既出・表示保留分は対象外。追加の著者検索はしない。既存JSONを変更しない場合は appended=0。登録済み差分の場合は末尾の全対象件数を指定する。登録時に先頭挿入されたものや一致しないものは停止する。
- 非公開の承認票は registrations（url/account/statusId/store/category）、authors（投稿ID→著者ID、いずれも文字列）、appended、registered_snapshot（manual_posts.json 全体をJSONとして読み fingerprint）、r2_host（ホストのみ）、r2_bucket、expires（時差付きISO日時）、remaining_tenths_yen（今月の確認済み残予算、最大6500）、photos、photo_rights と確認済み真偽値 terms / cost_known / balance_checked / no_auto_charge / exclusive / retention_checked。対象、利用・保存権限、非公開設定、鍵期限、保持期限、削除担当、他の取得停止、残高、課金単価と自動チャージ無効を本人が確認してから確定する。テストの値は使用しない。
- 一括1回。従来単価 Post $0.005、User $0.010、各最大3件で $0.015 / $0.030 / $0.045。内部予約は1件2.7円。実費上限保証なし。画像は既定無効。別途許諾・転送費確認と承認がある場合だけ1投稿4枚まで、1枚8 MiB、計12枚96 MiBまで。R2はStandardの条件付きPUT 2回と保存、後の回収・削除等の使用量を別に確認する。
- 信頼済み環境で承認票を fingerprint（JSONをPython json.dumps(sort_keys=True)で直列化してUTF-8のSHA256）し、その値だけを APPROVED に固定する。鍵や原票をGitに置かない。署名入口とジョブのロック解除・workflow登録・main反映は別レビューと承認が必要。実行環境で Pillow 13.0.0 が使えることも必要。未導入なら停止し、固定wheelとハッシュの承認後に別途準備する。自動インストールなし。

## 本人操作（現在は行わない）

1. GitHubの設定で既存のmain限定環境 cardradar-r2 に非公開承認票を Environment Secret MEASUREMENT_TICKET として登録する。既存R2の4項目・リポジトリのBearerは再入力不要。Secretsはチャット・Issue・dispatch入力へ転記しない。
2. 登録後の確定main SHAをリポジトリ変数 LOOKUP_APPROVED_SHA に設定する。R2試験の承認変数は使わない。キュー時間を考慮し、取得開始時点で期限まで約10分（最大14分）に合わせる。本人がActionsのmainから approve-one-lookup を1回だけ選択する。写真は skip のまま。写真別承認時のみ承認票の両フラグと approve-12-96MiB を揃える。
3. 終了後は承認変数・一時承認票を解除。失敗・中断・結果不明でも再送しない。Consoleの実費と非公開R2を照合する。予約ありで結果なしは消費不明として扱う。

## 保存と終了

原鍵は署名ステップ限定。条件付きPUT専用署名2本（900秒）をrunner一時領域の0600ファイルで渡し、取得ステップで読み取り直後に削除。ステップ間は同一runnerで完全な隔離ではない。デバッグ・未審査コード・ログ転記・artifact・cache禁止。固定の cardradar/first-lookup/reservation.json が先着1回を保護する。412、通信異常、応答不整合は即停止。既存の result.zip が単独で残る場合も実行しない。事前に両キーの未使用を本人が確認する。

同プレフィックスの result.zip は本人のみ回収。receipt.json 内の records[].text_fields は regular と note_tweet の本文・URL位置・url・display_url を別々に保持する。後続表示は同じ本文の対応するラベルと元リンクを組み合わせ、欠落時は表示保留。自動公開なし。原応答は保存しない。写真承認時は画像と解析結果も入る。削除・非公開化・編集・期限到達時は公開利用を停止し、本人がR2と回収先・複製の該当結果を削除して確認する。予約にもIDがあるため、再実行経路の廃止・失効と費用照合を済ませ、保持期限内に予約も削除する。予約を消しての再利用は禁止。継続運用の共有台帳ではない。
