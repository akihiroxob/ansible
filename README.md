# Ansible

使いたい用途を [Playbook 一覧](#playbook-一覧) から選び、対応する手順書を開いてください。

Ansible による実行環境の構築と、SSH・OS 更新を管理するリポジトリです。
用途ごとに inventory と playbook を分けています。

## Playbook 一覧

| 用途 | Playbook | 対象 | 手順書 |
| --- | --- | --- | --- |
| Orchestrator の導入・配置 | `playbooks/orchestrator.yml` | `orchestrators` グループ | [Orchestrator](docs/orchestrator.md) |
| Ralph の導入・配置 | `playbooks/ralph.yml` | `ralphs` グループ | [Ralph](docs/ralph.md) |
| SSH 公開鍵の配布 | `playbooks/ssh-key.yml` | 指定 inventory の全ホスト | [公開鍵の配布](docs/ssh-key.md) |
| 公開鍵配布とパスワード認証の無効化 | `playbooks/ssh-hardening.yml` | 指定 inventory の全ホスト | [SSH 認証の切り替え](docs/ssh-hardening.md) |
| セキュリティ修正を含む APT 更新 | `playbooks/security-updates.yml` | 指定 inventory の全ホスト | [脆弱性対応](docs/security-updates.md) |
| Ansible 接続確認 | `playbooks/site.yml` | 指定 inventory の全ホスト | 下記の実行例 |

対応環境・認証・配置先・起動設定は、各手順書を参照してください。

## 操作端末の準備

Ansible を導入済みならその環境を使えます。新しく用意する場合は、次の順で Python の仮想環境を作り、Ansible を導入します。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ansible-core ansible-lint
```

接続先には SSH・Python 3 が必要です。管理処理には sudo 権限も必要です。
現在の構成に追加の Ansible collection は不要です。
SSH パスワード認証で `sshpass` が必要と表示された場合は、操作端末に導入してください。

## Inventory と実行方法

接続先は用途ごとの `inventories/<用途>/hosts.yml` に登録し、
環境別の設定は同じ inventory の `group_vars/` に置きます。
`ansible_host` に接続先 IP、`ansible_user` に SSH ユーザーを指定できます。DNS は不要です。
変数の意味・指定例・実行時の指定方法は [Inventory と接続変数](docs/inventory.md) を参照してください。

`-i` で inventory を指定し、`--limit`（`-l`）で登録済みホスト・グループに絞り込みます。
SSH ユーザーは `-u`、SSH パスワードの入力は `--ask-pass`（`-k`）、
sudo パスワードの入力は `--ask-become-pass`（`-K`）でも指定できます。

`ansible.cfg` の既定 inventory は `inventories/development/hosts.yml` です。
localhost へのローカル接続用で、次のコマンドで動作を確認できます。
リポジトリのルートから実行してください。

```sh
# 登録ホストと適用対象を確認（変更なし）
ansible-inventory --graph
ansible-playbook playbooks/site.yml --list-hosts

# 構文チェック（実機への接続・変更なし）
ansible-playbook playbooks/site.yml --syntax-check

# localhost の接続確認
ansible-playbook playbooks/site.yml
```

実機への適用では各手順書に従って用途別の inventory を `-i` で明示し、
`--list-hosts` と必要な `--limit` で対象を確認してください。

token・パスワード・秘密鍵を平文でコミットせず、秘密変数は Ansible Vault などで管理します。
用途固有の設定例と認証手順は各手順書に記載しています。

## ディレクトリ構成

```text
.
├── AGENTS.md                  # このリポジトリでの作業方針
├── ansible.cfg                # 既定 inventory・role 探索先
├── inventories/
│   ├── development/           # localhost の接続確認
│   └── <用途>/                # 用途ごとの接続先・環境設定
├── playbooks/                 # 用途ごとの実行入口
├── roles/                     # 導入・配置・運用の処理
├── docs/                      # 用途別の操作手順
└── tests/                     # 生成設定・SSH 処理の回帰テスト
```

## 開発時の検証

変更した Playbook の構文をチェックし、関連する role を lint します。
共通設定・SSH 処理を変更した場合は回帰テストも実行します。

```sh
ansible-playbook playbooks/site.yml --syntax-check
ansible-lint --offline playbooks roles
python -m unittest discover -s tests -v
git diff --check
```

回帰テストには Ansible・PyYAML を使います。OpenSSH の構文検証テストは
操作端末に `sshd`・`ssh-keygen` がある場合に実行されます。
ローカル検証の通過と実機での導入・認証・実 Agent の動作確認は区別してください。
