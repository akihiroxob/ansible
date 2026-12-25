# このリポジトリでの作業ルール

## Inventory・実機適用

- inventory に登録された接続先・SSH ユーザー・鍵の指定を保持し、未指定の値を推測して登録しない。
- Playbook の編集・ローカル検証を実機適用として扱わない。実機適用を依頼された場合は、inventory と `--list-hosts`・必要な `--limit` で対象を確認する。
- 既定の development inventory は localhost 用として維持し、実機の接続先は用途別 inventory へ登録する。

## 設計・実装で守ること

- 用途ごとの playbook・inventory を分け、Orchestrator と Ralph を独立して導入・停止・更新できる状態を保つ。
- 共通処理は `compass_runtime`（ユーザー・CLI）、`compass_source`（ソース取得）、`compass_service`（設定・systemd）へ集約する。用途固有の処理は各アプリの role に置く。
- 対応環境をディストリビューション名だけで限定しない。APT・systemd・バイナリが対応する CPU・ユーザーランドなど、各 role に必要な条件を検証する。
- 組み込みモジュールは `ansible.builtin.*` を使う。変数には role の接頭辞を付け、既定値は `defaults/main.yml`、環境別の値は inventory 配下に置く。
- 既存の変数名・サービス名・配置先を変更する場合は、利用側と手順書への影響を確認する。依存を追加する場合は導入手順も更新する。
- 初期導入で実 Agent を起動しない。既存の外部 Compass Server を利用し、Server・DB の起動や初期化を追加しない。
- Orchestrator の起動記録と Ralph の作業リポジトリを本体ソースから分離する。再配置で作業リポジトリを pull・checkout・reset しない。

## 認証・データの保護

- token・パスワード・秘密鍵を平文でコミットしない。秘密情報の配置権限と `no_log` を維持する。
- 秘密鍵や他ユーザーの認証情報を接続先へ自動コピーしない。公開鍵配布では既存の `authorized_keys` を保持する。
- SSH パスワード認証を無効化する処理は明示的に有効化する。接続共有・パスワードへのフォールバックを禁止した新規接続を、変更前後に確認する。
- SSH 設定の構文・実効設定の検証、失敗時の復元処理、復旧用接続を保持する設計を維持する。

## 検証・ドキュメント

- 変更に関係する構文チェック・lint・テストを実行する。コマンドと依存は [README の検証手順](README.md#開発時の検証) を参照する。
- 共通サービスの設定生成は `tests/test_service_configuration.py`、SSH 接続確認・設定検査は `tests/test_ssh_hardening.py` で回帰テストを行う。
- check mode・skip・ローカル検証の通過を、実機の導入・認証・実 Agent の稼働確認として扱わない。
- 検証結果と実機適用の有無を区別して報告する。設定・挙動を変更した場合は対応する手順書も更新し、操作手順・対応環境の説明は README・docs に集約する。

## 参照先

- [README](README.md)：全体構成、Playbook 一覧、共通の準備・実行・検証方法
- [Orchestrator](docs/orchestrator.md)・[Ralph](docs/ralph.md)：用途固有の配置・認証・起動手順と製品仕様の参照先
- [公開鍵配布](docs/ssh-key.md)・[SSH 認証切り替え](docs/ssh-hardening.md)：接続確認・変更・復旧の詳細
- [脆弱性対応](docs/security-updates.md)：APT 更新・再起動判定と対応範囲
