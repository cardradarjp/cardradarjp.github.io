# #161 Recent Counts 一回限りの手動測定

#157 の106アカウント（旧60、新46）を固定。main の店舗・自動収集設定に影響しない。登録・起動・API利用は別承認。前後のConsole確認は省略しない。

## ローカル検証

Python 3.11以上、テストのみPyYAML。リポジトリ直下で `env -i PATH="$PATH" python3 -IB tools/test_counts_dispatch.py -v`。テストは合成イベントと模擬認証、ソケット遮断、模擬HTTPを使用。YAMLのハッシュ照合と事前検査コマンド、同じPython入口の送信引数を検証する。GitHubでの登録、権限、課金、実応答は別確認。

## 登録前

1. 登録済み 8ee29bc6cfc89fce4b01997861fd56d083561cef と比較し、専用YAML・この手順書・counts_dispatch.py・test_counts_dispatch.py の4件だけを確認。既存のpush条件も再確認する。
2. Settings → Pages → Build and deployment で配信元を確認。mainルート公開なら自動ビルド・Python等の公開、docs配信なら手順書の公開、Actions配信なら対象トリガーを確認。影響未確認または未承認なら停止。公開リポジトリのログ・入力には非公開情報を書かない。別途承認後に専用ブランチpush、PRレビュー、既定mainへの登録。[workflow_dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) は専用ブランチだけでは登録できない。
3. 承認済みmainのSHA・workflow・固定ハッシュを再照合。起動者は既存登録の制約に合わせ cardradarjp のみ。公式checkoutをコミット固定し、権限contents read、認証保持なし。計画IDはイベントSHAとT0を含む。本人認証の代替にはならない。デバッグ無効、実行者の管理とレビューが前提。公開ログには計画、段階別試行数・見積、日別・群別集計と試算が残る。この範囲の公開承認が必要。生応答、残高、認証情報、検索式、台帳は出力・アップロードしない。

## スマホでの操作（各起動は事前承認後のみ）

1. Actions → Recent Counts once → Run workflow → main。既定の **dry-run** のまま、plan は空欄、billing は unchecked。実行時のUTC分をT0に固定する。Check fixed code and approval のログで、COPY_PLANの次の1行だけをコピーする。時刻や行番号の表示は含めない。計画の内容・対象SHA・期限を確認する。
2. **check-only** を選び、plan にその1行を貼る。billing は unchecked。CHECK_OK は形式・計画・時限の検査成功だけを示す。dry-run と check-only はX Secretなし、送信なし。どちらも実測承認を兼ねない。
3. 新しい計画での実測について明示承認を得る。本人が直前にConsoleで単価$0.005、残高、認証・権限、自動チャージなし、並行消費なしを確認する。待機中・重複・不明点があれば中止。**live-approve-29** を選び、同じ1行を貼り、**checked-reserve-USD-0.20** を明示選択して一度だけ起動。予算予約と請求条件の確認を兼ねる。見積$0.145、予約$0.20は実費上限の保証ではない。入力に認証値や非公開情報を書かない。
4. 停止時を含め再送禁止。実測後は本人が実費を照合。期限切れなら再計画の承認からやり直す。旧計画は無効。

計画行はUTC分12桁、登録SHA40桁、完全な計画ID64桁を半角ピリオドで結んだ118文字。短縮IDや計画の自動承認は採用しない。SHAと時刻を別々に手入力せず、SHA違いと再計算不一致を区別できる。公開計画の照合であり、電子署名や過去の実行履歴の証明ではない。[GitHub公式仕様](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onworkflow_dispatchinputs) ではchoiceは文字列。github.event.inputs の値を厳密に比較し、型変換・空白除去・全角補正はしない。

## STOPコード（入力を再掲しない）

|コード|確認箇所|
|---|---|
|EVENT / REPO / ACTOR / REF / RERUN / DEBUG / SHA|手動起動、対象リポジトリ、所有者、main、初回、デバッグ無効、実行SHAの形式。ジョブ条件で先にskipした場合はコードなし|
|HASH / ARGS / PAYLOAD / FIELDS|固定ファイル不一致、CLI引数、イベント読込・構造、旧形式や余分な項目|
|MODE / NO_LIVE / BILLING / BUDGET|実行種別、実測承認なし、課金確認・予約選択、計画上限不一致|
|MODE・PLAN・BILLING の末尾に _TYPE / _SPACE|指定欄が文字列以外、または前後に空白・改行あり|
|DRY_PLAN / PLAN_EMPTY / PLAN_CHARS / SEPARATOR|dry-runで計画入力あり、必要な計画なし、全角・内部空白等、ピリオド数違い|
|T0 / PLAN_SHA / ID_FORMAT / PLAN_ID|日時の形式・実在性、登録SHA違い、ID形式、時刻・計画とIDの不一致|
|EARLY / EXPIRED|T0より前、または残り20秒以下|
|PREFLIGHT_UNKNOWN / SEND_UNKNOWN|予期しない事前検査例外、送信処理中の停止。試行数を確認し再送せず報告|

旧版 #5/#6 は公表済み入力を合成すると両時刻とも通過した。実提出内容がないため、入力ミスや型差が原因とは断定できない。

- 窓はT0の1分前まで167時間、T0＋54分が期限。残り20秒以下は新規送信不可。逐次20秒timeout、ジョブ上限12分。A W、B F、C I 各7、D 主要W 8。段階ごとに日次と総数、試行累計7/14/21/29、見積累計$0.035/0.070/0.105/0.145を確認。非200、通信異常、ページング、残数不足、応答不整合等で停止。実費上限の保証なし。
- 終了後は異常時も本人がConsoleの引落差分を照合する。失敗試行も課金され得る。差異・反映遅延・試行数不明なら調査に留める。Usage APIを呼ばない。結果は全件成功時のみ。D2はDの内数。月額概算は542.8円＋0.9円×窓内総数×720/167。実際の検索課金や再現率は未確定。

## 再送禁止

初回run_attempt、固定concurrency、単一ジョブ、専用ディレクトリ排他作成、式の重複検査、送信前の試行番号・群記録とfsyncを併用。中断・失敗・タイムアウト時も再試行、再開、Re-run、別dispatchは禁止。予約記録はランナー限り。**別runは待機してから実行できるため、再dispatchを技術的に完全には防げない。** 外部DBは使わない。本人が一度だけ操作し、実行履歴を確認する。終了後のworkflow無効化・撤去も必要なら別承認。
