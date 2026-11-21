# Debian 系 Linux の脆弱性対応

`playbooks/security-updates.yml` は、指定した inventory の Debian 系・APT を使うホストに、
APT で提供されるセキュリティ修正・通常のバグ修正を適用します。
`apt-get` による safe upgrade を使い、パッケージ削除が必要な更新は失敗させます。
新しい依存パッケージやカーネルが導入される場合があります。
OS のリリースアップグレードと不要パッケージの自動削除は行いません。
Ubuntu・Debian・Raspberry Pi OS を想定しています。
既存設定を維持するため role 名と `ubuntu_security_updates_*` 変数名はそのまま使います。

## 実行

接続先は既存の inventory を指定します。SSH・Python 3・sudo 権限が必要です。
対象が複数ある場合は1台ずつ更新し、失敗すると残りのホストの処理を止めます。
Mac などの混在 inventory を使う場合は `--limit` で対象の Debian 系ホストに限定してください。
Debian 系・APT 以外を指定すると、そのホストの更新前にチェックで失敗します。

```sh
# 対象ホストの確認（更新なし）
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/security-updates.yml --list-hosts

# 構文チェック
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/security-updates.yml --syntax-check

# 更新内容の予測（更新・再起動なし）
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/security-updates.yml --check --diff

# 更新を適用（自動再起動は無効）
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/security-updates.yml

# 必要な場合に再起動も行う
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/security-updates.yml \
  -e '{"ubuntu_security_updates_reboot": true}'
```

sudo パスワードが必要な環境では `--ask-become-pass` を追加してください。
1台だけ更新する場合は `--limit compass_runner` のようにホスト名を指定できます。

## 設定変数

role 名と変数名は `ubuntu_security_updates` ですが、Debian 系・APT のホストでも共通で使います。

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `ubuntu_security_updates_reboot` | `false` | `true` なら再起動要求マーカーを検出したホストを再起動。`false` は更新とマーカー検出まで |
| `ubuntu_security_updates_reboot_timeout` | `900` | 再起動の確認とテストコマンドの成功確認それぞれの上限秒数。合わせて最大2倍かかる場合がある |
| `ubuntu_security_updates_lock_timeout` | `600` | APT のロック取得を待つ上限秒数 |

inventory の `group_vars/` や `host_vars/`、または `-e` で指定します。
真偽値は `-e '{"ubuntu_security_updates_reboot": true}'` のように JSON / YAML の boolean で渡してください。
接続先・ユーザー・鍵は [inventory の変数](inventory.md) を参照してください。

## 再起動と運用

更新により、パッケージの処理や既存の needrestart 設定に従ってサービスが再起動する場合があります。
Orchestrator・Ralph の実行中 Agent への影響を考慮し、メンテナンス時間帯に実行してください。
更新前のバックアップ・スナップショットと復旧手段は別途用意します。

`/var/run/reboot-required` が存在すれば、最後の結果に `Reboot still required: True` と表示します。
このマーカーの作成はディストリビューションやパッケージに依存します。
Debian・Raspberry Pi OS などでマーカーが無い場合も、再起動不要を保証しません。
表示はマーカーの検出結果として扱い、カーネル更新後などは別途再起動を判断してください。
既定では OS を再起動しません。再起動を有効にすると、必要なホストだけ再起動し、
SSH 接続が復旧するまで待ちます。待機上限は `ubuntu_security_updates_reboot_timeout`（既定900秒）、
APT ロックの待機上限は `ubuntu_security_updates_lock_timeout`（既定600秒）で調整できます。

check mode はホストに現在あるパッケージ一覧を基にした予測です。
APT キャッシュ更新後の実際の更新内容や、更新後の再起動要否を保証しません。
表示される再起動要否は、その時点でホストに存在するマーカーに基づきます。

## 対応範囲

有効な APT リポジトリから取得できる修正を適用します。hold されたパッケージ、
依存関係の制約で更新できないパッケージ、修正未提供の脆弱性は残る場合があります。
Ubuntu Pro / ESM が必要なパッケージの修正は、対象ホスト側での有効化が前提です。
更新成功だけで全脆弱性の解消やアプリケーションの正常動作を保証するものではありません。
適用後はサービス状態と利用している脆弱性スキャナーの結果を確認してください。

このリポジトリの Orchestrator 構成で導入する以下のものは、APT 更新の対象外です。

- `/opt` の Node.js：`compass_orchestrator_node_version` を更新し、Orchestrator playbook で再配置
- npm の Codex：`compass_orchestrator_codex_version` に修正版を指定し、再配置
- native installer の Claude Code：専用ユーザーで `claude update`
- Compass の npm 依存：Compass 側で修正・検証したコミットを指定し、再配置

## 参照

- [Ansible APT モジュール](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html)
- [Ansible reboot モジュール](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/reboot_module.html)
- [Ubuntu のセキュリティ更新](https://documentation.ubuntu.com/security/security-updates/)
