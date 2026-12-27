# 非公開User台帳と単発Post取得（#205 登録候補）

#193の承認票を分離。未登録テンプレートの false、sign_lookup.ENABLED=False、SCOPE=None、lookup_once.APPROVED=None がロック。現行サイトや登録処理への配信なし。`python3 -I -S -B -c 'import sys, runpy; sys.path.insert(0,"tools"); runpy.run_path("tools/test_private_lookup.py",run_name="__main__")'` は模擬保存のみ。

## 事前準備（別承認）

- 対象は既存店舗から本人指定のドラスタ以外の3店舗。shops は小文字公式handle→slug の辞書。テスト値は使わない。公開状態、公式アカウント、保存許諾、期限・削除担当、非公開バケットと鍵期限、他取得停止、残高、単価、自動チャージ無効を確認する。承認票は terms、cost_known、balance_checked、no_auto_charge、exclusive、retention_checked がすべて真。
- 共通項目は shops、stage、run（新規32桁小文字hex）、source、ttl_seconds（本人指定の有効秒数、1〜2592000。規約上の保証期間ではない）、registered_snapshot（manual_posts.json 全体の fingerprint）、r2_host（ホストのみ）、r2_bucket、photos、expires（時差付きISO日時）。月内の各残枠は0.1円単位の整数、各6500以下。本人が別枠の合計と過去消費を確認する。自動集計はしない。
- 投稿を伴わない初期化は stage=users、source=null、refresh は3店舗のhandle全件、photos=false、users_remaining_tenths_yen を指定。/2/users/by 1回。User $0.010×3=$0.030、180円/USD換算5.4円。公式応答でprotected=false必須、要求したwithheldが存在すれば停止。制限フィールド非返却は台帳にnullで記録。本人が非公開で結果のID・handle・店舗を照合する。表示用プロフィール画像はURLのみ保存。
- 更新は stage=users、refresh に必要な1〜3店舗だけを指定。source に承認済み直近User世代のrun、cache_hash にその users.json 全体の fingerprint を指定。新世代へ保存し、未更新店舗の照合日時と有効秒数は引き継ぐ。1店舗あたり$0.010。ID・handle変更時は自動再割当不可。名称・プロフィール変更兆候、制限・削除通知、取得失敗時は旧世代の利用を止め、本人が再照合。期限内でも現在の公開可否を保証しない。
- stage=posts も source と cache_hash 必須。対象の有効期間は台帳と承認票の短い方で実行期限まで有効なこと。registrations（url/account/statusId/store/category）、台帳から確認した authors（投稿ID→著者数値ID、両方文字列）、appended（未登録なら0、登録済み差分なら末尾一致全件数）、posts_remaining_tenths_yen を指定。既出IDは対象外。/2/tweets 1回、User展開なし、1〜3件で$0.005〜0.015、初回3User込みの想定$0.045（8.1円）。実費保証なし。この候補は全経路で photos=false 限定。画像本体の取得は別途承認後に依存・権利・転送上限を再確認する。画像、R2、runner、税・為替等は別途確認。

## 初回の同時取得（未登録・実行禁止）

本人選別の下記3店各1件を stage=combined、source=null、photos=false でまとめる。共通項目とPost用の registrations・appended、既知の投稿ID→著者IDのみを入れた authors（全件未知なら空辞書）、User・Post両方の残枠を固定。既存台帳がある場合はそちらを優先し、既知IDを省略しない。他店舗や混在バッチは今回の対象外。

一つの承認票と固定世代で予約し、/2/tweets に author_id と添付情報の展開を付けて1回だけ取得。3 Post + 3 User の想定は $0.045（予約81単位）。付随User・mediaの請求は未確認。無料や上限を仮定せず、実測前に予算と条件を確認できなければ停止。比較用の再取得はせず、本来の取得前後にConsoleを照合する。

users 世代の予約と同じキー規則を使用。結果は run、users、receipt を含む users.json の条件付きPUT一つで確定する。64 KiB超は保存前に停止。片方だけの結果を作らない。失敗時も予約は消費済みとして再送せず、応答不明時は本人が保存先を確認。成果全体を非公開で確認し、次回はその全体の指紋をcache_hashに指定。通常PostにはUser展開なし。更新は必要時のみ。投稿削除時には同じ世代の台帳を含むファイル全体を利用停止・削除する。

## 登録前の確認

台帳上の候補（本人確認前）は KURO @kuro_tcg → kuro、GOTCHA! @cardshop_gotcha → gotcha、アムタフ @AMTAF_SHOP → amtaf。承認票ではhandleを小文字にする。対象投稿や数値User IDを試験値から転用しない。3 Userの予約は54、Postは件数×9（単位0.1円）。残枠には実際の確認値を入れる。

将来の登録対象は tools/{lookup_once,selected_lookup,sign_lookup}.py と docs/lookup-once.yml.disabled を移した .github/workflows/lookup-once.yml。既存 tools/r2_probe.py、test.py、保存JSONと地域JSは読み取りのみ。試験・文書は実行に不要。公開GitとPagesにソースが露出し得る。main反映に伴うPages自動ビルド・配信を別承認し、対象と既存workflowの起動条件を再照合する。ロック解除や原票の公開をこのPRで行わない。

事前にR2の対象バケットの非公開設定、トークンの読書権限と失効日時（試験終了まで有効）、保持期限、両段階の固定キー未使用を確認。非公開で選んだ異なる32桁hexを U、P とし、承認対象は初回 (combined,U,None) または (users,U,None)、次回 (posts,P,U)。Userの照合と実費確認後にだけ次の承認票を作る。承認票には r2_host、r2_bucket 等があるためチャット・Git・入力欄・ログに載せない。

## 本人操作（現在は行わない）

1. 各段階で新しい承認票の fingerprint（JSONを Python json.dumps(sort_keys=True) で直列化、UTF-8のSHA256）を APPROVED に、(stage, run, source) を SCOPE に固定。実行ごとにロック解除と登録を別途レビュー・承認。mainの確定SHAのみ有効。Ubuntu 24.04 の /usr/bin/python3.12 を -I -S -B で使用し、外部依存は導入しない。写真を別途扱う場合だけPillowの対応版とwheelのSHA256を確認・固定するまで導入禁止。原票や鍵はGitに入れない。
2. 本人がGitHubのmain限定環境 cardradar-r2 に一時Secret MEASUREMENT_TICKET、リポジトリ変数 LOOKUP_APPROVED_SHA に確定SHAを登録。既存R2の4項目とBearerの再入力不要。取得開始時の期限残りは最大14分。Actionsのmainで承認段階と approve-one-lookup を選択し、写真選択はなく skip 固定。本人が1回だけ実行。
3. 終了時に承認変数・一時Secret解除。中断・不明でも再送や別runでの再申請を行わず、Consoleと予約・結果を照合。結果確認後に次段階を別承認。運用全体を自動化する台帳ではない。

## 保存・終了

原鍵は署名ステップのみ。署名は900秒、runnerの0600一時ファイルから読取直後に削除。同一runner内は完全隔離ではない。デバッグ、ログ転記、artifact、cache禁止。cardradar/verified-lookup/{stage}/{run}/ 以下に条件付きPUTで reservation.json を先に確保し、users.json または result.zip を保存。使用済みキーは再利用しない。承認世代だけ署名GET。予約済み・不一致・異常で停止。初回はR2 PUT 2回、更新・PostはGET 1回とPUT 2回が正常時の目安。

本人のみ回収。receipt.json の records[].verified_user と text_fields は照合済み情報と通常・Noteの本文、位置、url、display_url を保持。欠落時は表示保留。原応答の丸ごと保存なし。削除・非公開化・編集・期限時は利用を止め、本人が全世代・回収先・複製から該当結果を除去し確認する。実行経路の失効と費用照合後、期限内に予約も削除。削除後のキー再利用は禁止。
