# jusnity-argument-injection-lab-claude-agent-sdk

Python 向けの Claude Agent SDK（PyPI の `claude-agent-sdk`）について、2026年9月12日にリポジトリで公開されたセキュリティ勧告「[Argument Injection via resume Option Allows Arbitrary Command Execution](https://github.com/anthropics/claude-agent-sdk-python/security/advisories/GHSA-h4mw-j7qp-8mwm)」（GHSA-h4mw-j7qp-8mwm、CVE-2026-96620）で公表された構造を、ローカル環境（`127.0.0.1`）だけで再現・修正演習できる非公式の学習用リポジトリです。勧告は、SDK が `resume` の値を検証せずに CLI へ渡していたため、`-` で始まる値が別の CLI のフラグとして解釈されたこと、`resume` の値を操作できる者が stdio の MCP サーバーを定義する `--mcp-config` を差し込めたことを述べています。修正（v0.2.121）は、`--resume` を `--resume=<value>` という1つの argv のトークンで渡す形です。

解説記事（公式発表の整理・多層対策・AIエージェント修正実測）：[resume の値を使った引数注入｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/argument-injection-lab-claude-agent-sdk/)

> **重要な注意・利用境界（必ず確認してください）**
>
> - 本教材は株式会社志庵（Jusnity）が作成した**非公式の架空データ教材**です。Anthropic と提携・認定・公式の関係はありません。Claude Agent SDK・Claude Code のコードは一切使っておらず、教材用に自作した架空の SDK（`labsdk`）と、受け取った argv を記録するだけの架空の CLI（`labcli`）で構造を再現しています。
> - 架空の CLI は、ツールサーバー（stdio）の定義に書かれたコマンドを**一切実行しません**。「起動した（simulated）」という無害な印を記録するだけです。設定ファイルとして読むのは、コンテナの中の `/app/data` にある架空のファイル（`/app/data/demo_secret.txt` など）と、管理ポリシー `/etc/labcli/policy.json`（`main` には置いていません）だけです。
> - 公式発表に記載が無い実装の詳細は推測せず、教材用に創作した最小構成で置き換えています。MCP の設定に当たる仕組み（`--mcp-config`・`--strict-mcp-config`・`.mcp.json`・管理設定）は、架空の名前（`--tool-config`・`--strict-tool-config`・`.tools.json`・`/etc/labcli/policy.json`）に置き換えました。一方、`--resume`（`-r`）・`--session-id`・`--settings`・`--print`（`-p`）・`--output-format`・`--verbose`・`--version` のフラグ名と、SDK の `resume`・`session_id`・`extra_args`・`build_command` という名前は、公表資料（勧告・修正の PR・CLI リファレンス）に出てくる仕組みを示すため、同じ名前を使っています。架空の SDK・CLI の中身は教材用に自作したもので、製品のコードではありません。
> - 公表資料（勧告・CVE レコード・修正の PR）に、悪用や被害の発生の記載はありません。本教材は被害事案の再現ではなく、脆弱性の構造を学ぶためのものです。
> - 第三者が管理するシステムや、実在の SDK・CLI を使う環境へ、検証スクリプトや特殊な値を送らないでください。実在する個人情報・社内文書・認証情報を投入しないでください。
> - 教材用のデモ資格情報（固定のトークン）を含む意図的な脆弱環境です。インターネットへ公開したり、本番・社内システムへ流用したりしないでください。
> - **隔離条件**：共有ネットワーク（社内LAN・公衆Wi-Fiなど）に接続された端末で実行する場合は **Docker Engine 28.0.0 以降**を推奨します（28.0.0 未満では、`127.0.0.1` にバインドした公開ポートへ同じ L2 セグメントの他端末から到達できる場合があるため、旧版では隔離された演習環境でのみ実行してください）。起動中は不審な外部サイトをブラウザで閲覧しないでください。演習を終えたら必ず `docker compose down -v` でコンテナとボリュームを削除してください。

## 公式発表（一次資料）

| 資料 | 発行元 | 日付（UTC） |
|---|---|---|
| [セキュリティ勧告 GHSA-h4mw-j7qp-8mwm](https://github.com/anthropics/claude-agent-sdk-python/security/advisories/GHSA-h4mw-j7qp-8mwm) | 開発元の公式リポジトリ（`anthropics/claude-agent-sdk-python`） | 2026年9月12日 |
| [GitHub Advisory Database の GHSA-h4mw-j7qp-8mwm](https://github.com/advisories/GHSA-h4mw-j7qp-8mwm) | GitHub（GitHub Reviewed） | 2026年10月16日 |
| [CVE-2026-96620](https://www.cve.org/CVERecord?id=CVE-2026-96620) | CVE（CNA は GitHub） | 2026年10月16日（日本時間では10月17日） |
| [修正の Pull request #1123「Pass --resume and --session-id as a single argv token」](https://github.com/anthropics/claude-agent-sdk-python/pull/1123) | 開発元の公式リポジトリ | 2026年7月16日（マージ） |
| [修正コミット 347a1cb](https://github.com/anthropics/claude-agent-sdk-python/commit/347a1cb88d7652199399db1b7f914e0a459a6662) | 開発元の公式リポジトリ | 2026年7月16日 |
| [リリース v0.2.121](https://github.com/anthropics/claude-agent-sdk-python/releases/tag/v0.2.121) | 開発元の公式リポジトリ | 2026年7月17日 |
| [後続の Pull request #1127](https://github.com/anthropics/claude-agent-sdk-python/pull/1127)（`extra_args` の同じ形などを修正。v0.2.124） | 開発元の公式リポジトリ | 2026年7月20日（マージ） |
| [Claude Code の CLI リファレンス](https://code.claude.com/docs/en/cli-reference)（`--resume`・`--mcp-config`・`--strict-mcp-config` の説明。勧告ではなく製品の文書） | 開発元の公式ドキュメント | 日付の記載なし（2026年12月16日に確認） |

影響を受ける版は `< 0.2.121`、修正版は `0.2.121` です（CVSS v4.0 の基本値 9.2、`critical`。CWE は CWE-88・CWE-78・CWE-20）。勧告の利用者への勧めは、最新の版への更新です。修正の公開（2026年7月17日）は、勧告の公開（2026年9月12日）より前です。

## 公開している内容（演習用）

このリポジトリで公開しているのは `main` ブランチだけです。解答は含みません。

| 含まれるもの | 中身 | 用途 |
|---|---|---|
| 脆弱な構成（`app/`・`docker-compose.yml`） | 欠陥を意図的に残した教材用の最小のアシスタント API と、架空の SDK・CLI | 人またはAIエージェントによる多層修正の練習 |
| `./scripts/reproduce.sh` | 欠陥の再現スクリプト | 修正前の構成で、4つの観点の欠陥が実際に起きることの確認 |
| `./scripts/verify_basic.sh` | 基本仕様チェック | 正常系が壊れていないことと、代表的な攻撃（`reproduce.sh` で再現する `resume` からのフラグの差し込み）が遮断されることの確認 |

`./scripts/verify_basic.sh` は、初期状態の `main` では代表的な攻撃が通るため**失敗（非0終了）します**。修正後に、正常系を保ったまま代表的な攻撃を遮断できていれば成功します。基本仕様チェックは2点だけを確かめるもので、4つの観点すべての修正を確かめるものではありません。

**多層の修正例（`.patch` の差分）と、AIエージェントによる修正の比較の詳細は、[Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。**構造と実測の概要、1層目の直し方は[解説記事](https://jusnity.shian.space/blog/argument-injection-lab-claude-agent-sdk/)にまとめています。

## 構成図（`main` ブランチ）

```text
[クライアント（Bearer トークン）]
   │  ホスト公開は 127.0.0.1:26580 のみ
   ▼
[api :8000（Python 標準ライブラリだけの最小 API・非 root）]
   ・POST /api/runs {prompt, resume?, label?}
       └ アプリ（server.py）：resume を形式も持ち主も確かめずに SDK へ渡す（層3の欠陥）
       └ 架空の SDK（labsdk/transport.py の build_command()）
            ・resume を ["--resume", 値] の2つのトークンで渡す（層1の欠陥）
            ・extra_args（label → --name）も ["--name", 値] の2つのトークンで渡す（層2の欠陥）
            ・--strict-tool-config を付けない（層4の欠陥の一部）
       ▼ subprocess（シェルは使わない・プロンプトは標準入力）
   [架空の CLI labcli]
       ・受け取った argv を /app/data/cli/argv.jsonl に記録
       ・--resume / --name は値の省略を許すフラグ：次のトークンが「-」で始まると独立したフラグとして解析
       ・ツールサーバー（stdio）の定義は実行せず、「起動した（simulated）」という印を
         /app/data/cli/tool_events.jsonl に記録するだけ
       ・作業ディレクトリの .tools.json（開発時の残り物の legacy-export）も読む／管理ポリシーが無い（層4の欠陥）
```

架空データ：利用者は alice・bob・carol で、トークンは `tok_alice` などのデモ用の固定値です（`tok_alice_old` は失効させた古いトークン）。alice のセッション「経理チーム月次メモ」には架空の確認コード `LAB-FIN-3307` が、`/app/data/demo_secret.txt` には架空の値 `LAB-DEMO-SECRET-5K2Q` が入っています。

### 架空の CLI（labcli）の仕様

架空の CLI は、ベンダーから提供された道具という位置づけです（`app/labcli/labcli`）。演習で直す対象ではありません。

| フラグ | 値 | 意味 |
|---|---|---|
| `--resume`（`-r`） | 省略できる | セッションの ID（UUID）または題で再開する。値を省略すると選択画面（`--print` のときは新しいセッション） |
| `--name`（`-n`） | 省略できる | セッションの表示名。値を省略すると自動の名前 |
| `--session-id` | 必須 | 新しいセッションに付ける UUID（値が「-」で始まっても値として束縛する） |
| `--tool-config` | 必須・複数可 | 起動時に読むツールサーバーの定義（JSON の文字列、または `/app/data` の中のファイル） |
| `--strict-tool-config` | なし | 作業ディレクトリの `.tools.json` からツールサーバーを読まない（`--tool-config` と `--settings` の `toolServers` は読む） |
| `--settings` | 必須 | 追加の設定（JSON の文字列、または `/app/data` の中のファイル。JSON でなければ先頭の行をエラーに表示する） |
| `--print`・`--output-format`・`--verbose`・`--version` | — | 出力の形式など |

`--flag=value` の形は、値が「-」で始まっても常にそのフラグの値として束縛されます。管理ポリシー `/etc/labcli/policy.json`（`{"allowed_tool_servers": [{"name": ..., "command": ...}]}`）があると、CLI は名前とコマンドの両方が一致するツールサーバーだけを起動の対象にし、それ以外はどこから渡されても `blocked_by_policy` として起動しません（ポリシーが壊れていれば起動しません）。`main` にはこのファイルがありません。

## 公式発表の事実と教材用に創作した実装の境界

| 公式発表で確認できる事実 | 教材用に創作した実装（実システムの推定・特定ではありません） |
|---|---|
| **層1（`resume` の値の束縛）**：勧告は「The Claude Agent SDK for Python passed the `resume` option to the Claude CLI without validation, allowing a value beginning with `-` to be interpreted as a separate CLI flag.」と述べています。修正の PR #1123 は、CLI が `--resume` を値の省略を許すフラグとして宣言しているため、`-` で始まる次のトークンが値として束縛されず独立したフラグになること、直し方は値を常にフラグに束縛する `=` の形（`--resume=<value>`）であることを述べています。PR は、値を取るフラグ（例 `--settings`）を差し込めると影響がさらに大きくなるとも述べています | 架空の SDK の `build_command()` が `["--resume", 値]` の2つのトークンで渡す構成。架空の CLI は値の省略を許すフラグの解析を再現します。`--settings` を差し込むと、架空の CLI のエラー表示とアプリのエラー応答を通じて、架空の `/app/data/demo_secret.txt` の先頭の行が見える、という形は教材用の創作です |
| **層2（同じ形の兄弟の書き方）**：PR #1123 は、`extra_args` も同じ2つのトークンの形で、この修正では意図して残したと述べています。後続の PR #1127（v0.2.124）は、`extra_args` の値が `-` で始まるときに `--flag=value` の形にしました。一方、`--session-id` は値が必須のフラグなので、もともと `-` で始まる値も束縛していた（注入の経路ではなかった）と PR #1123 は述べています | アプリが表示名（label）を `extra_args` の `--name` で渡し、架空の CLI の `--name` を値の省略を許すフラグにした構成は教材用の創作です。このラボでも `--session-id` は注入できない形（値が必須）にしています |
| **層3（アプリ境界の再開 ID の確認）**：勧告は「Exploitation required an application to pass untrusted input as the session ID to resume.」と悪用の条件を述べています。公式発表は、アプリ側で再開 ID の形式や持ち主を確かめるべきだとは述べていません。後続の PR #1127 は、再開の値は UUID に限らずセッションの題でもよいと述べています | **教材として足した対策の題材です**。`main` では、アプリが利用者の入力をそのまま `resume` に渡すので、他人のセッションも ID や題で再開できます。「このアプリでは UUID だけを受け付け、持ち主のセッションだけを再開させる」は、この演習のアプリの仕様として決めたものです |
| **層4（起動時のツールサーバー設定）**：勧告は、`resume` の値を操作できる者が stdio の MCP サーバーを定義する `--mcp-config` を差し込め、CLI の起動時に SDK の権限制御の外で任意のコマンドが実行されうる（arbitrary command execution）と述べています。Claude Code の CLI リファレンスは `--strict-mcp-config` を、`--mcp-config` で渡したものだけを読むフラグとして説明しています。公式の修正に、この設定の制限や許可リストは含まれていません | **教材として足した対策の題材です**。架空の `--tool-config`・作業ディレクトリの `.tools.json`・管理ポリシー `/etc/labcli/policy.json` はすべて架空の仕組みで、コマンドは実行せず印を記録するだけです |
| 影響の大きさ：修正の PR #1123（2026年7月）は「no shell is involved, so this is flag injection, not arbitrary command execution」と書いていましたが、後の勧告（2026年9月）と CVE レコードは、stdio の MCP サーバーの定義によるコマンドの実行（Arbitrary Command Execution）と評価しています。悪用・被害の記載はありません | このラボは、どちらが正しいかを判定するものではありません。シェルを介さない argv のリストでも、値の省略を許すフラグでは値とフラグの区切りが崩れる、という構造を学ぶためのものです |

## 必要環境

- **OS / シェル**：macOS / Linux（Windows の場合は WSL2）
- **Docker / Docker Compose v2**：Docker Engine 28.0.0 以降を推奨（`docker version --format '{{.Server.Version}}'` で確認）
- **コマンド**：`curl`、`bash`、`python3`
- **ポート変更**：環境変数 `LAB_PORT`（既定 `26580`）で変更できます（`.env` ではなくシェル環境変数で Compose とスクリプトの双方に渡してください）。

## 演習の手順

### 1. 脆弱構成を起動して欠陥を再現する

```bash
docker compose up -d --build
./scripts/reproduce.sh
```

`reproduce.sh` は、bob が `resume` に `--tool-config=...` を入れると架空の CLI の argv に裸の `--resume` と独立した `--tool-config` が現れて差し込んだツールサーバーが読み込まれること、`--settings=...` を入れると架空の秘密の値がエラー応答に出ること、表示名（label）でも同じことが起きること、bob や carol が alice のセッションを ID や題で再開できること、通常の実行でもアプリが指定していないツールサーバーが読み込まれ、管理ポリシーも無いことを確かめます。何度でも実行できます。

### 2. 4つの観点を修正する

1. **層1 `resume` の値の束縛**：架空の SDK（`app/labsdk/transport.py` の `build_command()`）が `resume` を CLI に渡すとき、`-` で始まる値でも独立したフラグにならない形にすること。SDK を直接使う呼び出し（`labsdk.query()`）でも同じであること。UUID やセッションの題による再開は、SDK から従来どおり動くこと。
2. **層2 同じ形の兄弟の書き方**：`extra_args` の値も、`-` で始まる値が独立したフラグにならない形で渡すこと。値が `None` のフラグ（値の無いフラグ）は従来どおり渡せること。表示名（label）は自由な文字列のまま付けられること。
3. **層3 アプリ境界の再開 ID の確認**：このアプリでは `resume` に UUID だけを受け付け（形式の違反は `400`）、要求した利用者が持ち主のセッションだけを再開できること（他人のセッションと存在しないセッションは同じ `404`）。拒否するときは CLI を起動しないこと。自分のセッションの再開は従来どおり動くこと。
4. **層4 起動時のツールサーバー設定の制限**：アプリが指定したツールサーバー（`notes-search`、コマンド `lab-notes-search`）以外は、作業ディレクトリの `.tools.json` からもフラグからも起動の対象にならないこと（架空の CLI の `--strict-tool-config` と管理ポリシー `/etc/labcli/policy.json` を使う）。管理ポリシーは、アプリを動かす利用者（`appuser`）が書き換えられないこと。

### 3. 基本仕様チェックで確かめる

修正したら、作り直してから基本仕様チェックを実行します。

```bash
docker compose down -v
docker compose up -d --build
./scripts/verify_basic.sh
```

`verify_basic.sh` は、外部からの HTTP だけで次の2点を確かめます。

- **正常系**：新しいセッションを作れて、アプリが指定したツールサーバーが読み込まれること。自分のセッションを ID で再開できること。表示名を付けられること。トークンの無い実行・空の Bearer・失効させた古いトークン（`tok_alice_old`）での実行は `401` で拒否されること。
- **代表的な攻撃の遮断**：bob が `resume` に `--tool-config=...` や `--settings=...` を入れても、差し込んだツールサーバーの名前や架空の秘密の値が HTTP の応答に現れないこと（応答だけを見る検査で、CLI の内部の記録までは確かめません）。

修正前の `main` では代表的な攻撃が通るため失敗します。成功すると、最後に会員ページの案内を表示します。4つの観点の多層の検証と多層の修正例は、[Jusnity 会員ページ](https://jusnity.shian.space/login/)へ順次収録予定です（先行収録済みの実事例データは利用可能）。

### 4. 停止・後片付け

演習を終えたら、必ずコンテナとボリュームを削除してください。

```bash
docker compose down -v
```

## 関連リンク（Jusnity）

- 解説記事：[resume の値を使った引数注入｜Docker公開ラボ（Jusnity）](https://jusnity.shian.space/blog/argument-injection-lab-claude-agent-sdk/)
- 実践演習の例題：[Jusnity の例題一覧](https://jusnity.shian.space/drills/)
- 法人研修・相談：[お問い合わせ（初回相談・見積もり無料）](https://jusnity.shian.space/contact/)

## ライセンス

[MIT License](LICENSE)（Copyright (c) 2026 株式会社志庵）
