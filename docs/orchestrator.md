# Compass Orchestrator のセットアップ

まず [接続先とツールの導入](#1-接続先とツールの導入) で対象ホストを設定してください。

既存の Compass Server（https://compass.akihiro-ob.workers.dev）へ MCP で接続します。
Server・DB・Ralph はこの playbook では起動しません。
現在の実装では APT と systemd が必要です。対応可否は role の事前チェックで判定します。
Node.js・Agent CLI のバイナリに合わせ、x86_64 / ARM64 の64bit OS が必要です。
32bit OS は対象外です。OS・CPU の条件を満たしていても、各 CLI の動作を確認したことにはなりません。

ユーザー・CLI 導入は `compass_runtime`、ソース取得は `compass_source`、
設定配置と systemd は `compass_service` を Ralph と共用します。
既存の `compass_orchestrator_*` 変数・設定パス・サービス名は継続して使えます。
Ralph と同じホストに置く場合も、実行ユーザーとソース配置先は分けてください。

## 初期設定とサービス

次の順で導入・配置・起動を進めます。

1. 初期値の `compass_orchestrator_phase: bootstrap` と `compass_orchestrator_enabled: false` で実行し、専用ユーザー `compass` とツールを導入します。この段階では実 Agent を起動しません。
2. 認証・Workspace / Project・Credential を準備し、`compass_orchestrator_phase: deploy` でソース・設定・systemd を配置します。
3. 接続と設定を確認してから `compass_orchestrator_enabled: true` にし、再度適用して起動します。

サービス名は `compass-orchestrator` です。共通 role の `compass_service` 自体が常駐するわけではありません。
Ralph とは別の playbook・inventory から独立して導入・停止・更新できます。

## 1. 接続先とツールの導入

操作端末には Ansible が必要です。接続先には SSH・Python 3・sudo 権限が必要です。
`inventories/orchestrator/hosts.yml` の対象ホストを設定します。
DNS は不要です。IP・SSHユーザー・鍵を実際の値に変更してください。

```yaml
      hosts:
        compass_runner:
          ansible_host: 192.0.2.10
          ansible_user: YOUR_SSH_USER
          ansible_ssh_private_key_file: ~/.ssh/id_ed25519
```

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/orchestrator.yml --syntax-check
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/orchestrator.yml
```

`bootstrap` では専用ユーザー `compass`、Node.js、Codex、Claude Code、Git、`gh`、ビルドツールを導入します。
CLI は非 root ユーザーの `~/.local/bin` に置きます。
Node.js は公式アーカイブと SHA256 一覧を使います。バージョンは defaults で変更できます。
Codex の `latest` は初回導入時だけ解決し、再実行で自動更新しません。
固定する場合は `compass_orchestrator_codex_version` を指定してください。
Claude は公式 native installer の stable を使います。以降の更新は Claude 自身の更新機構に従います。

## 2. 専用ユーザーの認証

SSH で接続して実行します。ログイン情報は管理端末や root のものをコピーせず、専用ユーザーで取得します。

```sh
sudo -iu compass
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
codex login --device-auth
claude
```

`gh auth status`・`codex login status` と Claude の対話起動で認証を確認してください。
`gh` は HTTPS Clone の認証補助と、Agent による PR 作成・参照に使います。
GitHub アカウントには Compass リポジトリの読取権限を付与してください。
SSH URL を使う場合は `compass_orchestrator_repo` と専用ユーザーの鍵・known_hosts を別途設定します。
CLI の対話認証やGitHubへの認証は Ansible から自動実行しません。

## 3. Compass 設定とソース配置

`inventories/orchestrator/group_vars/orchestrators.yml` に設定を追加します。
下記は strategist を Claude、manager を Codex に割り当てる例です。
実際の Workspace / Project ID に置き換えてください。researcher / evaluator は未設定なので起動しません。
全 Role を動かす場合はそれぞれのコマンドと Role に対応した MCP 設定を追加します。

```yaml
compass_orchestrator_phase: deploy
compass_orchestrator_enabled: false
# 再現可能な配置には、main の代わりに受入済みコミットSHAを指定します。
compass_orchestrator_revision: main
compass_orchestrator_config:
  workspaces:
    - workspaceId: YOUR_WORKSPACE_ID
      tokenEnv: COMPASS_ORCHESTRATOR_TOKEN
      agentEnv:
        AGENT_MCP_CONFIG: /home/compass/.config/compass/strategist.json
      projects:
        - projectId: YOUR_PROJECT_ID
          agentEnv:
            AGENT_CODEX_CONFIG: /home/compass/.config/compass/manager.toml
  roles:
    strategist:
      command: 'claude -p "$COMPASS_PROMPT" --strict-mcp-config --mcp-config "$AGENT_MCP_CONFIG"'
    manager:
      command: 'codex exec --sandbox workspace-write -c "$(cat "$AGENT_CODEX_CONFIG")" "$COMPASS_PROMPT"'
```

Agent の cwd は `/home/compass/compass` です。別リポジトリで作業する場合は Role のコマンドで
`cd` や CLI の作業ディレクトリ指定を設定してください。
非対話実行で使うツールの許可を各 CLI のポリシーに設定し、MCP の読取・書込を確認してください。
この構成ではツール承認・sandbox を一括で無効化しません。

秘密情報は Vault ファイルで管理します。

```sh
ansible-vault create inventories/orchestrator/group_vars/orchestrators.vault.yml
```

同じグループ名の別ファイルは自動読込されないため、実行時に `-e @...` で渡します。
Vault の内容例です。秘密値と ID を置き換えます。

```yaml
compass_orchestrator_environment: |
  COMPASS_ORCHESTRATOR_TOKEN="YOUR_WORKSPACE_RUNTIME_CREDENTIAL"
compass_orchestrator_agent_files:
  - name: strategist.json
    content: |
      {
        "mcpServers": {
          "compass": {
            "type": "http",
            "url": "https://compass.akihiro-ob.workers.dev/mcp",
            "headers": {
              "Authorization": "Bearer YOUR_WORKSPACE_AGENT_CREDENTIAL",
              "X-Compass-Active-Role": "strategist"
            }
          }
        }
      }
  - name: manager.toml
    content: |
      mcp_servers.compass={url="https://compass.akihiro-ob.workers.dev/mcp",http_headers={Authorization="Bearer YOUR_PROJECT_AGENT_CREDENTIAL",X-Compass-Active-Role="manager"}}
```

`manager.toml` は `codex -c` に渡す1行の TOML 上書き設定です。
Runtime Credential は Workspace の `runtime:state:read` を持つものを使います。
Agent 用の Credential は Runtime Credential と分け、Workspace の strategist Grant、Project の manager Grant に対応させます。
実行観測も使う場合は Compass の `docs/agent-run-observation.md` に従い、
Runtime Credential に `agent:run:write` を付け、`agentPrincipals` を設定します。

```sh
ansible-playbook -i inventories/orchestrator/hosts.yml playbooks/orchestrator.yml \
  -e @inventories/orchestrator/group_vars/orchestrators.vault.yml --ask-vault-pass
```

このコマンドでソースを Clone し、Orchestrator workspace の依存関係と開発依存（tsx・TypeScript）を導入して型検査します。
Server workspace の起動・ビルド・DB 初期化は行いません。
再配置時は実行中のサービスを停止してから更新します。失敗した場合は停止状態のまま原因を修正し、再実行してください。
起動記録はソースの外に保持します。同じ Workspace を別ホストでも同時実行しないでください。

## 4. 起動と確認

認証と MCP 接続を確認した後、`compass_orchestrator_enabled: true` に変更し、上記 playbook を再実行します。
有効化すると実 Agent を起動し、Grant に応じて Compass を操作します。

接続先で確認します。

```sh
sudo systemctl status compass-orchestrator
sudo journalctl -u compass-orchestrator -f
```

`compass_orchestrator_enabled: false` で deploy を再実行すると、サービスを停止して自動起動を無効にします。
停止時は起動済み Agent の終了を待ち、1900秒後に systemd が残ったプロセスを終了します。
`leaseMs` を延長する場合は service の `TimeoutStopSec` も調整してください。

## 設定変数

Ansible の変数は `inventories/orchestrator/group_vars/orchestrators.yml` で設定します。
秘密情報は Vault に分け、実行例のように `-e @...` で渡してください。
JSON 内の `workspaces`・`roles` などは `compass_orchestrator_config` の内容です。

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `compass_orchestrator_phase` | `bootstrap` | `bootstrap` はユーザー・ツールの導入、`deploy` はソース・設定・サービスの配置まで実行 |
| `compass_orchestrator_enabled` | `false` | `deploy` 時に `true` ならサービスを起動して自動起動を有効化。`false` なら停止して自動起動を無効化 |
| `compass_orchestrator_user` | `compass` | 接続先で Orchestrator と Agent を実行する OS ユーザー |
| `compass_orchestrator_home` | `/home/compass` | 実行ユーザーのホーム。CLI・設定・起動記録の配置基点 |
| `compass_orchestrator_repo` | `https://github.com/akihiroxob/compass.git` | 取得する Compass リポジトリ |
| `compass_orchestrator_revision` | `main` | 配置するブランチ・タグ・コミット SHA。実運用では受入済み SHA を推奨 |
| `compass_orchestrator_source` | `/home/compass/compass` | Compass ソースの配置先 |
| `compass_orchestrator_server_url` | `https://compass.akihiro-ob.workers.dev` | 接続先 Compass Server の URL |
| `compass_orchestrator_node_version` | `24.11.1` | 導入する Node.js のバージョン |
| `compass_orchestrator_codex_version` | `latest` | Codex の導入バージョン。`latest` は初回のみ解決し、再実行で自動更新しない |
| `compass_orchestrator_config` | `{}` | Workspace・Role コマンドなどの設定。`serverUrl`・`stateDir` は role が設定する |
| `compass_orchestrator_environment` | 空文字列 | Runtime Credential などを記載する systemd EnvironmentFile の内容。Vault で管理 |
| `compass_orchestrator_agent_files` | `[]` | MCP 設定などのファイル一覧。各項目の `name`・`content` を指定し、ホームの `.config/compass/` に権限0600で配置 |

`phase: deploy` は配置の指定であり、起動には別途 `enabled: true` が必要です。
`bootstrap` のまま `enabled: false` にしても、すでに配置済みのサービスを停止する処理は実行されません。
`compass_orchestrator_home` を変える場合、固定値の `compass_orchestrator_source` も合わせて確認してください。
SSH の接続先・ユーザー・鍵は [inventory の変数](inventory.md) で別に指定します。

## 参照

- Compass: `orchestrator/README.md` と `orchestrator/src/config.ts`
- [Codex CLI](https://github.com/openai/codex)
- [Codex MCP 設定](https://developers.openai.com/codex/config-reference/)
- [Claude Code インストール](https://code.claude.com/docs/en/setup)
