# ansible

Ansible の基本構成です。初期状態ではローカルホストへの接続確認のみを行います。

Ubuntu 向けの Compass Orchestrator は別の playbook・inventory で管理します。
導入・認証・起動手順は [Orchestrator のセットアップ](docs/orchestrator.md) を参照してください。
Mac・Ralph などの実行先も、用途別の playbook・inventory・role として追加する方針です。

Ubuntu のパッケージ更新には `playbooks/security-updates.yml` を使います。
対象指定・再起動の設定・対応範囲は [脆弱性対応の手順](docs/security-updates.md) を参照してください。

```text
.
├── ansible.cfg                 # Ansible の設定
├── inventories/
│   └── development/
│       ├── hosts.yml           # 開発環境のホスト一覧
│       ├── group_vars/
│       │   └── all.yml         # 全ホスト共通の変数
│       └── host_vars/          # ホストごとの変数
├── playbooks/
│   └── site.yml               # メインの playbook
└── roles/
    └── common/
        ├── defaults/main.yml  # ロールのデフォルト変数
        ├── tasks/main.yml     # 実行するタスク
        ├── handlers/main.yml  # 通知を受けて実行するタスク
        ├── files/             # 配布する静的ファイル
        └── templates/         # Jinja2 テンプレート
```

## 実行方法

Ansible をインストールした環境で、リポジトリのルートから実行します。

```sh
# インベントリの確認
ansible-inventory --list

# 構文チェック
ansible-playbook playbooks/site.yml --syntax-check

# 実行
ansible-playbook playbooks/site.yml
```

接続先を変更する場合は `inventories/development/hosts.yml` を編集してください。
リモートホストには `ansible_connection: local` を設定せず、必要に応じて
`ansible_host` や `ansible_user` を指定します。

環境を追加する場合は `inventories/<環境名>/` を作成し、
`-i inventories/<環境名>/hosts.yml` でインベントリを切り替えます。
秘密情報を追加する場合は平文でコミットせず、Ansible Vault などで管理してください。
