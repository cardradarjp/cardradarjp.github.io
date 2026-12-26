# iPhoneからのR2先行試験（#179）

[単発実測](LOOKUP_ONCE.md) のPC署名手順を置き換える候補。現在は未登録・ENABLED=False。本人の準備報告はStandard非公開バケット、バケット限定のAccount API Token（1週間）、予算通知まで。設定値・期限・残量を実際に検査していない。接続も未実施。

## 承認後にiPhoneで行う設定

1. Safariで [Cloudflare](https://dash.cloudflare.com/) →「R2 オブジェクトストレージ」→「概要」→対象バケット→「設定」。Standard、r2.dev とカスタムドメインが無効、他の書込なしを確認。「API トークンの管理」で対象バケットのみの「オブジェクトの読み取りと書き込み」、実際の失効日時と残り時間を確認。鍵の期限は発行時から1週間。期限不明・失効・紛失なら停止し、再発行は別承認。アカウント全体の管理鍵を使わない。
2. [GitHub Environments](https://github.com/cardradarjp/cardradarjp.github.io/settings/environments) → New environment → **cardradar-r2**。Deployment branches and tags → Selected branches and tags → Branch の main のみ。タグなし。必要ならデスクトップ用Webサイト表示に切替。承認者が1名しかいない場合、自己承認禁止には別の承認者が必要。
3. Environment secrets → Add environment secret で次の4項目だけ登録。値をチャット、Issue、入力欄のスクリーンショット、dispatch、リポジトリ変数に出さない。

|GitHubの名前|Cloudflare側の内容|
|---|---|
|R2_ACCESS_KEY_ID|発行画面のアクセスキーID|
|R2_SECRET_ACCESS_KEY|発行時に一度だけ表示されたシークレットアクセスキー。APIトークン文字列は不可|
|R2_ENDPOINT|S3 APIのグローバルURL。https:// から .r2.cloudflarestorage.com まで。バケット名・パスなし|
|R2_BUCKET|専用バケット名のみ|

4. Billingの無料枠残量、[R2料金](https://developers.cloudflare.com/r2/pricing/)とGitHub利用条件を確認。Standard月10GB-month、Class A 100万回、B 1,000万回の残りに余裕があれば今回$0見込み。管理画面等も消費し、予算通知は停止上限ではない。追加費用不明なら起動しない。

## 登録・実行は個別に承認

- mainの他workflowも確認。Environment制限だけでは特定workflowに限定できない。既存UI・他の実装を含む依存PRを一括マージしない。初回は tools/r2_probe.py と docs/r2-probe.yml.disabled を .github/workflows/r2-probe.yml にしたものだけが実行に必要。登録時に別承認でENABLEDをTrueにし、コードハッシュを再計算してテンプレートの検証値を更新。main登録・Pages副作用を事前承認し、登録後のSHAとハッシュを再照合。
- Settings → Secrets and variables → Actions → Variables に **リポジトリ変数** R2_APPROVED_SHA を登録済みmainの40桁SHAで設定。Environment変数はジョブ開始前の判定に使えない。これは秘密情報4項目とは別。デバッグを無効にしmainと承認SHAが一致する間だけ起動可。checkoutはコミット固定、Ubuntu 24.04上のPython 3.12標準ライブラリのみ使用。ホストイメージのパッチ版自体は変動する。
- 本人が試験を別承認後、Actions → CardRadar R2 preflight only → Run workflow → main → approve-r2-only を一度だけ選択。再dispatchもRe-runも禁止。終了後に承認変数を解除。run_attempt制限は新規dispatch自体を防がない。
- 非機密の1KiB以下の本文と専用ランダムキーだけを使う。条件付きPUT 200 → 同一キーPUT 412 → 同じ署名から条件を外したPUT 403 → 署名GET 200・内容一致 → 匿名GET 403 → DELETE 204 → 署名GET 404。意図した拒否試験を含め最大7データ要求。違う応答、期限切れ、タイムアウトでは即停止。自動再送・自動清掃なし。中断時は本人が専用バケットの cardradar/probe/ 配下で時刻と内容を照合し、残存試験オブジェクトのみ別承認で削除。予約キーは触らない。
- 署名は[SigV4](https://developers.cloudflare.com/r2/api/s3/presigned-urls/)の限定形式。auto、path style、試験用300秒、PUTはhostとif-none-matchを固定。実鍵は署名処理だけに渡し、通信子プロセスには許可した起動条件と短期URLだけを渡す。URLにはアクセスキー識別子が入る。ログ・出力・artifact・cache禁止。同じrunnerでのステップ分離やプロセス置換は完全な隔離ではない。親鍵はバケット全体を読み書きできる。試験後の不要な鍵は無効化・Secrets除去を別承認で行う。

## X実測の別ゲート

試験workflowはXを呼ばない。lookup_puts は将来の別署名処理用で、固定2キーのURLをメモリ内で生成するだけ。既存 signed() との互換をオフライン確認済み。実測用launcherの登録・接続は未実施。実測時は原鍵を渡さず、承認ticketと実行SHA、1時間以内の期限を照合。短期URLを出力やファイルに残さない。予約の原子的作成が成功してからLookup一度のみ。対象URL・著者・登録差分・重複・契約・許諾・残高・自動チャージ停止・予算残・同時利用なし・結果受領と削除担当を確定。選別1〜3件、最大Post3＋User3で$0.045想定、追加料金は要確認。写真は別承認で最大12枚・96MiB。結果は受領後速やかに最長24時間で削除、予約は署名失効・実行停止まで維持。削除編集対応・公開可否は別判断。

オフライン検証は python -B tools/test_r2_probe.py 。実際のR2側の認証エラー種別、無料枠、GitHubの実行・保護設定の有効性は未確認。
