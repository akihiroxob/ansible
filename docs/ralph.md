# Compass Ralph のセットアップ

まず [ツールの導入](#1-ツールの導入) で接続先を登録してください。

Compass 製品側の `ralph/` を配置し、既存の Server
（https://compass.akihiro-ob.workers.dev）へ接続します。
agent-foundation 版 Ralph とは別です。Server・DB は起動しません。
現在の実装では APT・systemd と、64bit x86_64 / ARM64 の環境が必要です。
対応可否は role の事前チェックで判定します。

## 構成

Orchestrator と以下の role を共用します。

| role | 責務 |
| --- | --- |
| `compass_runtime` | ユーザー、Node.js、Codex、Claude、Git、gh、jq などの導入 |
| `compass_source` | Compass の取得、指定された npm workspace の依存導入・build |
| `compass_service` | 更新前の停止、設定・秘密情報の配置、systemd 起動管理 |

`compass_service` 自体が常駐するわけではなく、この playbook は `compass-ralph` サービスを作成します。
Orchestrator とは別の playbook・inventory から独立して導入・停止・更新できます。

Ralph 本体は bash で動くため npm workspace の依存は導入せず、shell 構文を検査します。
Node.js・Python 3・Git は、相談のために保存した実行を再開するときにも必要です。

同じホストへの配置を考慮し、既定では Orchestrator と異なるユーザー `compass-ralph` を使います。
配置先は以下です。

- Ralph 本体：`/home/compass-ralph/compass`
- Agent の作業先：`/home/compass-ralph/projects/project`
- 設定：`/home/compass-ralph/.config/compass/ralph.json`
- Credential：同ディレクトリの `ralph.env`（root 所有・0600）
- Log・worktree lock：作業先の `.compass-ralph/`

両サービスでユーザーやソース配置先を共有しないでください。個別に更新できるよう、
Clone と npm の依存・CLI 認証を分離します。Agent の作業先も本体ソースとは分けます。
この構成は1ホストにつき1つの Ralph サービス・Project を管理します。

## 1. ツールの導入

Ralph の接続先 `compass_worker` は `inventories/ralph/hosts.yml` に登録済みです。
接続先を変更する場合はこの inventory を編集してください。Orchestrator と同じホストに配置する場合も、ここに登録します。

```yaml
      hosts:
        compass_worker:
          ansible_host: YOUR_IP_ADDRESS
          ansible_user: YOUR_SSH_USER
```

```sh
ansible-playbook -i inventories/ralph/hosts.yml playbooks/ralph.yml --syntax-check
ansible-playbook -i inventories/ralph/hosts.yml playbooks/ralph.yml --ask-become-pass
```

初期値は `bootstrap` で、ツールの導入まで行います。Ralph は起動しません。

## 2. 認証と作業用リポジトリ

接続先で専用ユーザーとしてログインします。

```sh
sudo -iu compass-ralph
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
codex login --device-auth
claude
```

`gh auth status`・`codex login status` と Claude の対話起動で認証を確認します。
PR を作成・レビューするための GitHub 権限を付与し、Git の `user.name` / `user.email` も設定してください。
Agent が作業する Project の repository は `compass_ralph_project_repo` に指定できます。
初回だけ Clone し、再実行では pull・checkout・reset を行いません。
既存の作業先を使う場合は repo を空のままにして、専用ユーザーが読み書きできるディレクトリを用意します。
プロジェクト固有の依存・テストツールは対象プロジェクトに合わせて別途導入します。

## 3. 配置設定

`inventories/ralph/group_vars/ralphs.yml` に追加します。

```yaml
compass_ralph_phase: deploy
compass_ralph_enabled: false
# 実運用では受入済みコミットSHAを指定します。
compass_ralph_revision: main
compass_ralph_project_repo: https://github.com/YOUR_OWNER/YOUR_PROJECT.git
compass_ralph_project_revision: main
compass_ralph_config:
  projectId: YOUR_COMPASS_PROJECT_ID
  pollIntervalSeconds: 300
  retry:
    initialSeconds: 300
    tokenLimitSeconds: 1800
  claude:
    dangerouslySkipPermissions: false
  codex:
    dangerouslyBypassApprovalsAndSandbox: false
  roles:
    worker:
      tokenEnv: COMPASS_RALPH_WORKER_TOKEN
      agentProvider: claude
    reviewer:
      tokenEnv: COMPASS_RALPH_REVIEWER_TOKEN
      agentProvider: codex
```

`serverUrl` と `projectRoot` は role の変数から設定します。
`compass_ralph_mode` は `auto`（既定）、`worker`、`reviewer`、`manager` です。
`auto` では Reviewer → Worker の順で確認します。Manager を使う場合は
`roles.manager` と、その Role 用の別 Credential を設定してください。

非対話実行に必要なツール許可・sandbox の設定は各 CLI のポリシーに合わせて調整してください。
上記の例は Claude の権限確認や Codex の sandbox を無効化しません。

## 4. Credential の配置

Worker と Reviewer は別 Principal・別 Credential を使います。
Compass の対象 Project で、それぞれの Grant を付与して発行してください。
Orchestrator の Runtime Credential を流用しません。

```sh
ansible-vault create inventories/ralph/ralph.vault.yml
```

Vault の内容例です。

```yaml
compass_ralph_environment: |
  COMPASS_RALPH_WORKER_TOKEN="YOUR_WORKER_AGENT_CREDENTIAL"
  COMPASS_RALPH_REVIEWER_TOKEN="YOUR_REVIEWER_AGENT_CREDENTIAL"
```

Ralph が実行ごとの MCP 設定を作成し、起動する Agent には該当 Role の token を渡します。
Claude・Codex 用の Compass MCP 設定ファイルを Ansible で個別作成する必要はありません。

```sh
ansible-playbook -i inventories/ralph/hosts.yml playbooks/ralph.yml \
  -e @inventories/ralph/ralph.vault.yml --ask-vault-pass --ask-become-pass
```

## 5. 起動と停止

認証・作業先・設定を確認したら `compass_ralph_enabled: true` にして、上記コマンドを再実行します。
実 Agent が Task の作業・レビューを開始し、GitHub や Compass を操作します。

```sh
sudo systemctl status compass-ralph
sudo journalctl -u compass-ralph -f
```

停止・自動起動の無効化には `compass_ralph_enabled: false` で deploy を再実行します。
再配置はサービスを停止してから行い、失敗すると停止したままになります。
作業先の未コミット差分・未追跡ファイル・相談再開用 Context は保存してください。
同じ Project / worktree に複数の Ralph を起動しないでください。

systemd は最初にメインプロセスへ SIGTERM を送り、Agent の終了を待ちます。
`compass_ralph_stop_timeout`（既定1900秒）を過ぎると残ったプロセスを強制終了します。
長時間 Task の運用に合わせて調整してください。

## 設定変数

Ansible の変数は `inventories/ralph/group_vars/ralphs.yml` で設定します。
秘密情報は Vault に分け、`-e @...` で渡してください。
JSON 内の `projectId`・`roles`・provider の設定は `compass_ralph_config` の内容です。

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `compass_ralph_phase` | `bootstrap` | `bootstrap` はユーザー・ツールの導入、`deploy` はソース・設定・サービスの配置まで実行 |
| `compass_ralph_enabled` | `false` | `deploy` 時に `true` ならサービスを起動して自動起動を有効化。`false` なら停止して自動起動を無効化 |
| `compass_ralph_user` | `compass-ralph` | 接続先で Ralph と Agent を実行する OS ユーザー |
| `compass_ralph_home` | `/home/compass-ralph` | 実行ユーザーのホーム。CLI・設定・既定のソース配置先の基点 |
| `compass_ralph_repo` | `https://github.com/akihiroxob/compass.git` | Ralph 本体を取得する Compass リポジトリ |
| `compass_ralph_revision` | `main` | Ralph 本体として配置するブランチ・タグ・コミット SHA |
| `compass_ralph_source` | `<home>/compass` | Ralph 本体の配置先。`home` は `compass_ralph_home` |
| `compass_ralph_server_url` | `https://compass.akihiro-ob.workers.dev` | 接続先 Compass Server の URL |
| `compass_ralph_node_version` | `24.11.1` | 導入する Node.js のバージョン |
| `compass_ralph_codex_version` | `latest` | Codex の導入バージョン。`latest` は初回のみ解決し、再実行で自動更新しない |
| `compass_ralph_mode` | `auto` | 監視する Role。`auto`・`worker`・`reviewer`・`manager` を指定可能 |
| `compass_ralph_stop_timeout` | `1900` | 停止時に実行中 Agent の終了を待つ上限秒数。超過時は強制終了 |
| `compass_ralph_project_root` | `<home>/projects/project` | Agent が編集する作業ディレクトリ。本体ソースとは分けて配置 |
| `compass_ralph_project_repo` | 空文字列 | 作業用リポジトリの URL。指定時は初回だけ Clone、空なら既存の `project_root` を使用 |
| `compass_ralph_project_revision` | `main` | 作業用リポジトリを初回 Clone するときのブランチ・タグ・コミット SHA。既存の作業先は切り替えない |
| `compass_ralph_config` | `{}` | Project ID・Role 別 provider・待機間隔などの設定。`serverUrl`・`projectRoot` は role が設定する |
| `compass_ralph_environment` | 空文字列 | Worker / Reviewer の Credential などを記載する systemd EnvironmentFile の内容。Vault で管理 |

`phase: deploy` は配置の指定であり、起動には別途 `enabled: true` が必要です。
`bootstrap` のまま `enabled: false` にしても、すでに配置済みのサービスを停止する処理は実行されません。
SSH の接続先・ユーザー・鍵は [inventory の変数](inventory.md) で別に指定します。

## 検証範囲

Ansible の構文・lint と生成設定の確認は実機のインストール・認証・実 Agent の稼働検証とは別です。
既存の Ansible エラーはログを確認して対処する必要があります。
製品側の設定仕様は Compass の `ralph/README.md`・`ralph/examples/config.json` が参照元です。

共通 role の変更時は Ansible・PyYAML を導入した操作端末で、生成する設定の回帰テストを実行できます。

```sh
python -m unittest discover -s tests -v
```
