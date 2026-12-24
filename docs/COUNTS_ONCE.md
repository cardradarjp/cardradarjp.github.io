# #158 Recent Counts 一回限りの手動測定

#157 の106アカウント（旧60、新46）を固定。main の店舗・自動収集設定に影響しない。登録・起動・API利用は別承認。前後のConsole確認は省略しない。

## ローカル検証

Python 3.11以上、テストのみPyYAML。リポジトリ直下で `env -i PATH="$PATH" python3 -IB tools/test_counts_dispatch.py -v`。テストは合成イベントと模擬認証、ソケット遮断、模擬HTTPを使用。YAMLのハッシュ照合と事前検査コマンド、同じPython入口の送信引数を検証する。GitHubでの登録、権限、課金、実応答は別確認。

## 登録前

1. 最新mainとの差分が専用YAML、この文書、tools の recent_counts.py、counts_dispatch.py、counts_once.py、test_counts_dispatch.py の追加だけであることを確認。#157からの履歴を含める場合も最終ツリーを照合する。main fef44db166359f697e36cc5179e65effe29f8ccf の既存7定義にPR・Issueコメント起動なし。サムネイル、oEmbed、投稿統合のpush指定パスと重複なし。新規ブランチの比較範囲・他の定期処理も再確認。
2. Settings → Pages → Build and deployment で配信元を確認。mainルート公開なら自動ビルド・Python等の公開、docs配信なら手順書の公開、Actions配信なら対象トリガーを確認。影響未確認または未承認なら停止。公開リポジトリのログ・入力には非公開情報を書かない。別途承認後に専用ブランチpush、PRレビュー、既定mainへの登録。[workflow_dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) は専用ブランチだけでは登録できない。
3. 承認済みmainのSHA・workflow・固定ハッシュを再照合。起動者は既存登録の制約に合わせ cardradarjp のみ。公式checkoutをコミット固定し、権限contents read、認証保持なし。計画IDはイベントSHAとT0を含む。本人認証の代替にはならない。デバッグ無効、実行者の管理とレビューが前提。公開ログには計画、段階別試行数・見積、日別・群別集計と試算が残る。この範囲の公開承認が必要。生応答、残高、認証情報、検索式、台帳は出力・アップロードしない。

## 別承認後の操作

- 準備用dry-run。Actions → Recent Counts once → Run workflow で main、少し先のUTC分境界T0（YYYY-MM-DDTHH:MM:00Z）だけ指定し、他は既定。出力の完全なplan_idと対象SHAを控える。X Secretは渡さない。この事前計画はAPIを送信しない。
- 直前の本人確認。Consoleで認証・権限、Recent Counts単価$0.005、残高・請求条件、予約$0.20、オートチャージなし、他処理の並行消費なしを確認し、開始残高を私的に控える。不明点、既にliveが存在、待機中・他の実行者、計画変更があれば中止。
- **liveは一度だけ**。T0以降すぐに同じmain・T0、mode=live、plan_id全文、reserve=0.20、billing=checked、confirm=ONCE-ABCD-29 で手動起動。事前検査成功後に限り既存 CARDRADAR_X_BEARER_TOKEN を送信ステップだけに渡す。値の転記は不要。実測専用の手動run一つで全段階を処理。
- 窓はT0の1分前まで167時間、T0＋54分が期限。残り20秒以下は新規送信不可。逐次20秒timeout、ジョブ上限12分。A W、B F、C I 各7、D 主要W 8。段階ごとに日次と総数、試行累計7/14/21/29、見積累計$0.035/0.070/0.105/0.145を確認。非200、通信異常、ページング、残数不足、応答不整合等で停止。実費上限の保証なし。
- 終了後は異常時も本人がConsoleの引落差分を照合する。失敗試行も課金され得る。差異・反映遅延・試行数不明なら調査に留める。Usage APIを呼ばない。結果は全件成功時のみ。D2はDの内数。月額概算は542.8円＋0.9円×窓内総数×720/167。実際の検索課金や再現率は未確定。

## 再送禁止

初回run_attempt、固定concurrency、単一ジョブ、専用ディレクトリ排他作成、式の重複検査、送信前の試行番号・群記録とfsyncを併用。中断・失敗・タイムアウト時も再試行、再開、Re-run、別dispatchは禁止。予約記録はランナー限り。**別runは待機してから実行できるため、再dispatchを技術的に完全には防げない。** 外部DBは使わない。本人が一度だけ操作し、実行履歴を確認する。終了後のworkflow無効化・撤去も必要なら別承認。
