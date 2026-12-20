# CardRadar: Xの候補件数を測る

投稿本文・画像は取得せず、X公式 Recent Counts の集計だけを使用します。公開サイト・既存の自動更新には手を加えません。

1. [X Developer Console](https://console.x.com/) でアプリのBearerトークンと利用枠を確認する。トークンはチャットに貼らない。
2. GitHubリポジトリの Settings → Secrets and variables → Actions で、名前が CARDRADAR_X_BEARER_TOKEN のリポジトリシークレットに保存する。
3. Actions の Measure CardRadar X candidates を選び、Run workflow を開く。最初は scope=pilot、rule=wide。liveをオフにして実行すると、課金なしで検索条件とリクエスト数だけを確認できる。件数が必要になったら、料金を確認してliveをオンにして実行する。
4. 結果は Summary に表示。次に同条件で scope=all を測ると全店規模が分かる。wideとfocusedの差は候補件数の差であり、最終的な採用率は示さない。

公式公表の Recent Counts は1リクエストあたり $0.005 です。価格や課金条件は [Xの公式料金](https://docs.x.com/x-api/getting-started/pricing) で確認してください。日本時間ではなくUTCの直近約7日間で測ります。全店は既存の設定から重複を除いたアカウントを対象にします。自動実行、投稿取得、画像取得はしません。
