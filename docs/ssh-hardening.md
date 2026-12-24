# 公開鍵の配布と SSH パスワード認証の無効化

実行前に [実行](#実行) の手順で鍵と復旧用の SSH セッションを準備してください。

`playbooks/ssh-hardening.yml` は、まず `ssh_key_distribution` で公開鍵を登録します。
`ssh_password_hardening_disable_password: true` を明示すると、
鍵だけで新規接続できることを確認したうえで、サーバーを公開鍵認証のみに変更します。
変数の既定値は `false` で、その場合は鍵の配布までです。

systemd と OpenSSH（`ssh.service`）が必要です。対応可否は role の事前チェックで判定します。
操作端末から直接 SSH 接続できるホスト向けです。

## 実行

`LOGIN_USER` を接続ユーザー名に変更してください。
操作端末の `~/.ssh/id_ed25519.pub` と、対応する `~/.ssh/id_ed25519` を使います。
パスフレーズ付き鍵は先に `ssh-add ~/.ssh/id_ed25519` で SSH agent に読み込んでください。
ホスト鍵も既知の正しい鍵として操作端末の known_hosts に登録しておきます。

復旧に使える既存の SSH セッションを別ターミナルで残してから実行します。

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/ssh-hardening.yml \
  -l compass_runner -u LOGIN_USER --ask-pass --ask-become-pass \
  --ssh-extra-args='-o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive' \
  -e '{"ssh_password_hardening_disable_password": true}'
```

SSH パスワードは初期接続に使います。sudo パスワードは SSH サーバー設定の変更に使います。
すでに公開鍵認証が使える場合は `--ask-pass` と `--ssh-extra-args` を省略できます。
パスワード認証は明示的に再有効化しません。

公開鍵が別の場所にある場合は次の変数を追加します。
秘密鍵の既定パスは公開鍵ファイル名の末尾 `.pub` を除いたものです。

```sh
-e ssh_key_distribution_public_key_file=/path/to/key.pub \
-e ssh_password_hardening_private_key_file=/path/to/key
```

秘密鍵を接続先へ転送することはありません。

## 設定変数

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `ssh_password_hardening_disable_password` | `false` | `true` のときだけ、鍵接続を確認してサーバーのパスワード認証を無効化。`false` は鍵配布までで、認証を再有効化する指定ではない |
| `ssh_password_hardening_private_key_file` | 配布する公開鍵のパスから末尾 `.pub` を除いたもの | 新規接続確認に使う操作端末の秘密鍵。サーバーへは転送しない |
| `ssh_password_hardening_connect_timeout` | `10` | 確認用 SSH 接続の接続タイムアウト秒数 |
| `ssh_password_hardening_probe_timeout` | `30` | 確認用 SSH コマンド全体の実行上限秒数 |

公開鍵の指定は [公開鍵配布の変数](ssh-key.md#設定変数)、
接続先・ユーザー・ポートの指定は [inventory の変数](inventory.md) を参照してください。
確認専用 SSH は inventory の秘密鍵指定ではなく `ssh_password_hardening_private_key_file` を使います。
実行時の真偽値は `-e '{"ssh_password_hardening_disable_password": true}'` のように JSON / YAML の boolean で渡します。

## 実施する確認と変更

1. 公開鍵を接続ユーザーの `authorized_keys` に追加
2. 接続共有・パスワード認証・keyboard-interactive を使わない別の SSH プロセスで接続確認
3. `Include` 先も含めて既存の `Match` 設定が無いことを確認
4. `sshd_config` の先頭へ管理ブロックを追加し、`sshd -t` で構文検証
5. `sshd -T` で全体と接続ユーザーの実効設定を確認
6. `ssh.service` を reload
7. 新規の鍵接続と、稼働中のサーバーが公開鍵認証だけを提示することを確認

管理する設定は次の4項目です。sudo や OS ユーザーのパスワードは変更しません。

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
AuthenticationMethods publickey
```

SSH は先に読んだ値が優先されるため、管理ブロックを先頭へ追加します。
既存の設定・Include は残し、バックアップも作成します。
ユーザーや接続元ごとの `Match` 設定がある場合は、別ユーザーにパスワード認証が残ることを避けるため、
サーバー設定の変更前に停止します。個別ポリシーを確認したうえで別途整理してください。

鍵接続確認はユーザーの `~/.ssh/config`、Ansible の SSH 追加引数、既存の ControlMaster を使いません。
直接接続できない ProxyJump / ProxyCommand 環境や独自の HostKeyAlias 設定には、このままでは対応しません。
接続確認に失敗した場合はパスワード認証の設定を変更しません。

既存の Ansible 接続は意図的に切断しません。設定検証や reload 後の接続確認に失敗した場合は、
その接続で元の `sshd_config` を復元して reload します。
ネットワーク断やホスト停止で既存接続も失われた場合には、自動復元ができないことがあります。
その場合は残しておいた SSH セッション、またはコンソールでバックアップから復旧してください。
公開鍵の登録は設定の復元時も保持します。

1台ずつ処理し、失敗すると残りのホストの処理を止めます。
`--check` では鍵配布の予測まで行い、鍵の新規接続確認・サーバーの認証設定変更は行いません。
設定済みでも有効化して再実行すると、設定の再検証・reload・新規接続確認を行います。

## 検証

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/ssh-hardening.yml --syntax-check
ansible-lint --offline playbooks/ssh-hardening.yml roles/ssh_password_hardening
python -m unittest discover -s tests -v
```

単体テストは SSH の引数・認証結果の判定・Include / Match の検出と、
ローカルの OpenSSH による設定構文・優先順位を確認します。対象実機の認証切替・復元は別途確認が必要です。

- [OpenSSH サーバー設定](https://man.openbsd.org/sshd_config)
- [Ansible SSH 接続の設定](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html)
