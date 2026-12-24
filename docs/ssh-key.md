# SSH 公開鍵の配布

まず [公開鍵の準備](#1-公開鍵の準備) で、操作端末にある公開鍵を確認してください。

`playbooks/ssh-key.yml` は `ssh_key_distribution` role を使い、操作端末の公開鍵を接続先ユーザーの
`~/.ssh/authorized_keys` に追加します。既存の鍵を保持し、同じ行は重複追加しません。
SSH サーバーの設定とパスワード認証の有効・無効は変更しません。
追加の Ansible collection は不要です。

鍵配布とパスワード認証の無効化をまとめて行う場合は、
[SSH 認証の切り替え](ssh-hardening.md) を参照してください。

## 設定変数

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `ssh_key_distribution_public_key_file` | 操作端末の `~/.ssh/id_ed25519.pub` | 配布する公開鍵ファイルのパス。接続先のパスではなく、Ansible を実行する端末のパス |

`-e ssh_key_distribution_public_key_file=/path/to/key.pub` で実行時に上書きできます。
配布先のユーザーは SSH 接続ユーザーです。接続ユーザーと実際の接続先は
[inventory の変数](inventory.md) または `-u` などで指定します。

## 1. 公開鍵の準備

操作端末の `~/.ssh/id_ed25519.pub` を使います。
鍵がまだない場合だけ、別のターミナルで次のコマンドを実行してください。
既存の鍵がある場合は上書きしないでください。

```sh
ssh-keygen -t ed25519
```

既定と異なる鍵は `-e ssh_key_distribution_public_key_file=/path/to/key.pub` で指定します。
指定するのは `.pub` ファイルです。秘密鍵をサーバーへ転送する処理はありません。

## 2. 最初の1回はパスワードで登録

`LOGIN_USER` を既存の SSH ユーザー名に置き換えます。
接続先は inventory の `compass_runner` です。IP は inventory の設定を参照します。
対象ユーザー自身のファイルを変更するため sudo は不要です。
この playbook には `-b` / `--become` を付けないでください。

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/ssh-key.yml \
  -l compass_runner -u LOGIN_USER --ask-pass \
  --ssh-extra-args='-o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive'
```

Ansible から `sshpass` が必要と表示された場合は、操作端末に導入してから同じコマンドを再実行します。
サーバーがパスワード認証を許可していることが前提です。
初回のホスト鍵確認では接続先のフィンガープリントを確認して登録してください。

## 3. 公開鍵認証を確認

別ターミナルで、パスワード認証を使わずに接続できるか確認します。
秘密鍵のパスが異なる場合は `-i` を変更してください。
パスフレーズ付き鍵は SSH agent に読み込んでから確認します。

```sh
ssh-add ~/.ssh/id_ed25519
ssh -i ~/.ssh/id_ed25519 -o IdentitiesOnly=yes \
  -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
  LOGIN_USER@192.168.68.72
```

接続に成功したら、inventory の `ansible_user` と必要に応じて
`ansible_ssh_private_key_file` を設定します。以降は SSH パスワードの指定を省略できます。
sudo パスワードが必要な場合は引き続き `--ask-become-pass` を指定します。

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/orchestrator.yml \
  --ask-become-pass
```
