# fastkit 1.x からアップグレードする

fastkit 2.0 では、プロジェクトの作成方法と、テンプレートが生成する内容が変わりました。既存のプロジェクトはそのまま動きます。

このページでは、コマンド、スクリプト、保存した設定ファイルで変更が必要な点をまとめます。変更点の完全な一覧は[変更履歴](../changelog.md)にあります。

## 既存のプロジェクト

fastkit をアップグレードしても、以前に生成したプロジェクトは変わりません。削除されたテンプレートから作成したプロジェクトも、`addroute`、`doctor`、`runserver` で引き続き使えます。

各プロジェクトで `fastkit doctor` を実行すると、2.0 のテンプレートで修正された問題のうちどれがまだ残っているか、そしてそのうちどれを fastkit が修正できるかが分かります。詳しくは[プロジェクトを検査して修正する](doctor.md)を参照してください。

## `startdemo` は `init --template` になりました

`fastkit startdemo` は今も使え、1 行の注意書きを表示します。`-y` を付けると、プロジェクト名だけを尋ねます。

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

移行するには、`fastkit init --template <name> --project-name <name>` を使います。

`init` は作成者、メールアドレス、説明を尋ねません。`--author`、`--author-email`、`--description` を渡すか、`git config user.name` と `user.email` の値で最初の 2 つが自動的に入るようにしてください。

## 削除されたテンプレート

`fastapi-async-crud`、`fastapi-dockerized`、`fastapi-psql-orm`、`fastapi-empty` は削除されました。

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| 削除されたテンプレート | 代わりに使うもの |
|---|---|
| `fastapi-async-crud`、`fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel`(非同期、SQLite・PostgreSQL・MySQL に対応)、または `--database` を指定したレベル |
| `fastapi-dockerized` | `fastkit init --template fastapi-default`、または `--feature deployment=Docker` を指定したレベル |
| `fastapi-empty` | `fastkit init --level single-file` |

## スタックの質問はなくなりました

`init` は、`minimal`、`standard`、`full` のどのスタックにするかを尋ねなくなりました。これらのスタックはパッケージを追加するだけで、コードは追加しませんでした。レベルと機能は、追加するものに対応するコードを生成します。

最も近い代替は、`minimal` には `--level single-file`、`standard` と `full` には `--database` と `--feature migrations=Alembic` または `--feature async_tasks=Celery` を指定したレベルです。レベルどうしの比較は[レベルまたはサンプルを選ぶ](choose-a-level.md)にあります。

## 答えをパイプで渡すスクリプト

`init` は、標準入力から答えを読み込まなくなりました。ターミナルがない場合は何も質問せず、`--project-name` が必要です。

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

答えはオプションか `--config` に置き換えてください([スクリプトや設定ファイルからプロジェクトを作成する](scripts-and-config.md)を参照)。

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive` は今も受け付けますが、効果はありません。

fastkit 1.x で保存した設定ファイルも引き続き読み込めますが、1 つだけ結果が変わります。`minimal` プリセット、またはプリセットの指定がない場合は、`single-file` のプロジェクト(テンプレート `fastapi-single-module`)が作成されるようになりました。[fastkit 1.x で保存した設定ファイル](scripts-and-config.md#configurations-saved-by-fastkit-1x)を参照してください。

## 生成されるコードの変更点

ここで説明する違いは、fastkit 2.0 で生成するプロジェクトと、そこから移植するコードに関するものです。1.x で生成したプロジェクトはそのまま変わりません。

`fastapi-hello` 以外のすべてのテンプレート、`init` がオプションに応じて生成するコード、`addroute` が書き出すコードは、どれも共通の HTTP の取り決めに従います。

- 業務用のルートは `API_V1_PREFIX`(既定値は `/api/v1`)の下に置き、`GET /health` はルートパスに置きます。`GET /ready` は、データベースやキャッシュがある場合に置きます。
- 一覧のエンドポイントは `limit` と `offset` を受け取り、`{"items", "total", "limit", "offset"}` を返します。
- リソースを作成するエンドポイントは、`Location` ヘッダーを付けて 201 を返します。削除は 204 を返し、PUT は置き換え、PATCH は送られたフィールドだけを更新します。
- リソースが存在しない場合は、404 と `{"detail": "<Resource> not found"}` を返します。
- `hello` 以外のすべてのプロジェクトは、`.env` を読み込む 1 つの設定モジュールから設定を読み取ります。`development` 以外の環境では、`SECRET_KEY` が未設定、サンプルのまま、または短すぎる場合に起動を拒否します。

特定のテンプレートやオプションだけに関わる変更もあります。

- `fastapi-mcp`: `POST /api/v1/auth/login` は削除されました(代わりに `POST /api/v1/auth/token` を使います)。`/auth/me` は `GET /api/v1/users/me` になり、`/mcp-routes/*` は `GET /api/v1/mcp-server` に置き換わりました。
- `fastapi-auth-jwt`: 拒否されたリフレッシュトークンには、401 ではなく 400 と `{"error": "invalid_grant"}` を返します。
- `fastapi-llm-agent`: 会話 ID はサーバーが生成します。存在しない `conversation_id` には 404 を返します。
- WebSocket のオプション: 接続一覧は `/api/v1/ws/connections` から `/api/v1/connections` に移りました。

そのほかの変更は[変更履歴](../changelog.md)の "Breaking changes" セクションにあります。そのアップグレードノートには、`fastapi-auth-jwt` と `fastapi-sqlmodel` のプロジェクトで必要なデータベースのマイグレーションも記載されています。

## Docker イメージ

2.0 の Dockerfile からビルドしたイメージは `ENVIRONMENT=production` を設定し、`.env` を含みません。

少なくとも 32 バイトの `SECRET_KEY` を含め、設定は実行時に渡してください。渡さないと、アプリは起動を拒否します。

生成された `production` プロジェクトの `Dockerfile` に、そのコマンドが書かれています。

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

生成された `.env` は `ENVIRONMENT=development` を設定しているため、`-e ENVIRONMENT=production` が必要です。
