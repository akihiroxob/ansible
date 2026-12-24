# Inventory と接続変数

まず `inventories/<用途>/hosts.yml` に接続先を登録します。
グループ共通の設定は同じ inventory の `group_vars/` に置きます。
各 Playbook の対象グループは [README の一覧](../README.md#playbook-一覧) を参照してください。

## 接続変数

| 変数 | 未指定時 | 説明 |
| --- | --- | --- |
| `ansible_host` | inventory に書いたホスト名 | 実際に接続する IP またはホスト名。別名を使う場合も DNS 登録は不要 |
| `ansible_user` | 実行時設定・SSH 設定に従う | SSH のログインユーザー。接続先で Agent を動かす専用ユーザーとは別に指定 |
| `ansible_ssh_private_key_file` | 実行時設定・SSH 設定・SSH agent に従う | Ansible の接続に使う操作端末の秘密鍵のパス。公開鍵の配布先へ転送する指定ではない |
| `ansible_port` | 通常 `22`（SSH 設定に従う） | 接続先の SSH ポート |

```yaml
all:
  children:
    orchestrators:
      hosts:
        compass_runner:
          ansible_host: 192.0.2.10
          ansible_user: YOUR_SSH_USER
          ansible_ssh_private_key_file: ~/.ssh/id_ed25519
          ansible_port: 22
```

`compass_runner` は Ansible 内の別名、`192.0.2.10` は実際の接続先です。
この例の IP・ユーザーを実際の値に変更してください。

## Inventory と対象ホストの指定

`-i` で inventory を読み込み、`-l` / `--limit` で登録した別名やグループに絞ります。

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/orchestrator.yml \
  -l compass_runner --list-hosts
```

`-i 'compass_runner,'` と指定すると、Ansible は `compass_runner` を実際の接続先として扱い、inventory の別名を解決しません。
登録した `ansible_host` を使うには inventory を指定してください。

## 実行時のユーザー・パスワード指定

- `-u USER`：SSH ユーザーの指定。inventory に `ansible_user` がある場合は、そちらが優先されます。
- `--private-key PATH`：Ansible の接続に使う秘密鍵。inventory に対応する鍵変数がある場合は、そちらが優先されます。
- `-k` / `--ask-pass`：SSH パスワードの入力。
- `-K` / `--ask-become-pass`：sudo パスワードの入力。

`group_vars/`・`host_vars/` の変数は `-e` で実行時に上書きできます。
秘密値を平文ファイルやコマンド引数に書かず、パスワードの入力や Ansible Vault を使ってください。
SSH パスワードと sudo パスワードは別の用途です。

指定方法の優先順位は [Ansible の公式説明](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html) を参照してください。
