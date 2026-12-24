# サンプルプロジェクトから始める

fastkit には、5 つのレベルのほかに 6 つのサンプルプロジェクトが付属しています。各サンプルは、テスト付きの動作する API で 1 つのテーマを示します。

`fastkit init --template <name>` はサンプルをそのままコピーするため、機能を追加することはできません。

以下の各セクションでは、次の点を説明します。

- サンプルが示す内容
- 作成方法
- 提供するエンドポイント
- 実行に必要なもの

詳しい内容はプロジェクトの `README.md` に書かれています。

<!-- fastkit:generated examples -->

| テンプレート | 説明 | 最初に読むファイル |
| --- | --- | --- |
| `fastapi-custom-response` | カスタムレスポンスの仕組みを備えた、非同期のアイテム管理 API です。 | `src/main.py` を読み、続いて `src/helper/responses.py` と `src/api/routes/items.py` を読むと、レスポンスのエンベロープの構造が分かります。 |
| `fastapi-auth-jwt` | JWT 認証を備えた FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/auth/` と `src/app/core/security.py` を読みましょう。 |
| `fastapi-sqlmodel` | SQLModel を使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/items/` と `src/app/db/session.py` を読みましょう。PostgreSQL や MySQL への切り替え方は README に書かれています。 |
| `fastapi-mcp` | MCP を使う FastAPI プロジェクトです。 | `src/main.py` を読み、続いて `src/mcp_server/router.py` と `src/auth/` を読みましょう。 |
| `fastapi-llm-agent` | LLM エージェントを使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/api/chat.py` と `src/app/llm/agent.py` を読みましょう。 |
| `fastapi-report-worker` | SQLite を使う FastAPI レポートワーカーです。 | `src/main.py` を読み、続いて `src/worker.py` を読みましょう。 |

<!-- /fastkit:generated -->

エンドポイントの一覧は、各プロジェクトを `uv sync` の直後に `uv run uvicorn` で起動し、その `/openapi.json` から取得したものです。

どのサンプルも `GET /health` に `{"status":"ok"}` で応答しますが、表には載せていません。

## fastapi-custom-response {#fastapi-custom-response}

エラーも含め、すべての JSON の応答を、次のフィールドを持つ 1 つのレスポンスのエンベロープで返します。

- `timestamp`
- `status`
- `code`
- `path`
- `message`

例外ハンドラーが、`HTTPException`、検証エラー、処理されなかった例外を同じエンベロープで包みます。アイテムは JSON ファイル(`src/mocks/mock_items.json`)に保存され、非同期で読み書きされます。

`uv sync` 以外の準備は必要ありません。

表のあとのリクエストは、エンベロープで返される 404 の例です。

```console
$ fastkit init --template fastapi-custom-response --project-name items_api
```

| メソッド | パス | 概要 |
|---|---|---|
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace item |
| PATCH | `/api/v1/items/{item_id}` | Update item |
| DELETE | `/api/v1/items/{item_id}` | Delete item |

```console
$ curl -s http://127.0.0.1:8000/api/v1/items/999
{"timestamp":"2026-12-03T17:26:02.677Z","status":404,"code":"DATA-002","path":"/api/v1/items/999","message":"Item not found"}
```

<!-- fastkit:generated concepts handling-errors,response-model,async -->

- [エラーハンドリング](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [レスポンスモデル](https://fastapi.tiangolo.com/tutorial/response-model/)
- [並行処理と async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## fastapi-auth-jwt {#fastapi-auth-jwt}

アクセストークンとリフレッシュトークンを使うアカウント機能です。

- リフレッシュトークンは使うたびにローテーションされます。
- パスワードは Argon2id でハッシュ化されます。
- 依存関係が、ロールとスコープに応じてルートを保護します。
- ユーザーは SQLModel で保存されます。
- ログイン、登録、トークン更新のエンドポイントにはレート制限がかかっています。

```console
$ fastkit init --template fastapi-auth-jwt --project-name accounts
```

| メソッド | パス | 概要 |
|---|---|---|
| GET | `/ready` | Ready |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/refresh` | Refresh |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/logout-all` | Logout All |
| GET | `/api/v1/users/me` | Read Current User |
| PATCH | `/api/v1/users/me` | Update Current User |
| GET | `/api/v1/users/me/scopes` | Read Current User Scopes |
| GET | `/api/v1/users` | List Users |
| GET | `/api/v1/users/{user_id}` | Read User |

最初に実行するときは、特別な準備は必要ありません。アプリはローカルの SQLite ファイルを使い(`.env` の `DATABASE_URL=sqlite:///./app.db`)、fastkit は固有の `SECRET_KEY` を入れた `.env` を書き出しています。

Next steps パネルの手順には、最初に起動する前に `uv run alembic upgrade head` を実行する手順が含まれています。

PostgreSQL へ移行するには `DATABASE_URL` を、スーパーユーザーを初期登録するには `FIRST_SUPERUSER_EMAIL` と `FIRST_SUPERUSER_PASSWORD` を使います。その方法は README に書かれています。

<!-- fastkit:generated concepts security-jwt,dependencies,sql-databases -->

- [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/)

<!-- /fastkit:generated -->

## fastapi-sqlmodel {#fastapi-sqlmodel}

非同期エンジン上の SQLModel、Alembic によるマイグレーション、汎用の CRUD 基底クラス、ページネーション付きの一覧エンドポイントを備えています。`DATABASE_URL` 1 つで SQLite、PostgreSQL、MySQL を切り替えられ、テストは SQLite のまま実行されます。

```console
$ fastkit init --template fastapi-sqlmodel --project-name notes
```

| メソッド | パス | 概要 |
|---|---|---|
| GET | `/ready` | Ready |
| GET | `/api/v1/items` | List Items |
| POST | `/api/v1/items` | Create Item |
| GET | `/api/v1/items/{item_id}` | Read Item |
| PUT | `/api/v1/items/{item_id}` | Replace Item |
| PATCH | `/api/v1/items/{item_id}` | Update Item |
| DELETE | `/api/v1/items/{item_id}` | Delete Item |

準備として、SQLite を使う場合はサーバーが必要ありません。

スキーマは Alembic が管理する(`.env` で `CREATE_TABLES_ON_STARTUP=false`)ため、`uv sync` のあと、最初に起動する前にテーブルを作成してください。

```console
$ uv run alembic upgrade head
...
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create items table
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, store items.created_at with a time zone
```

PostgreSQL や MySQL を使う場合は、README の "Use PostgreSQL or MySQL" セクションに従います。このセクションでは次の手順を説明しています。

1. 同梱の `docker-compose.yml` でローカルのサーバーを起動します(`docker compose --profile postgres up -d --wait`)。
2. ドライバーをインストールします(`uv sync --extra postgresql` または `--extra mysql`)。
3. `.env` に `DATABASE_URL` を設定します。

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [yield を使う依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan イベント](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## fastapi-mcp {#fastapi-mcp}

アイテムのエンドポイントが MCP(Model Context Protocol)のツールにもなっている FastAPI アプリです。ツールは次のとおりです。

- `list_items`
- `get_item`
- `create_item`
- `replace_item`
- `update_item`
- `delete_item`

ユーザーは OAuth2 のパスワードフローでログインします。アイテムの読み取りは誰でもでき、書き込みには所有者のトークンが必要です。

```console
$ fastkit init --template fastapi-mcp --project-name mcp_api
```

| メソッド | パス | 概要 |
|---|---|---|
| GET | `/` | Root |
| POST | `/api/v1/auth/token` | Get an access token |
| GET | `/api/v1/users/me` | Get the current user |
| GET | `/api/v1/users` | List users (superusers only) |
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create an item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace an item |
| PATCH | `/api/v1/items/{item_id}` | Update some fields of an item |
| DELETE | `/api/v1/items/{item_id}` | Delete an item |
| GET | `/api/v1/mcp-server` | Describe the MCP server |

MCP サーバーは `/mcp` にマウントされ、認証なしでアクセスできる状態には決してなりません。認証情報がないと 401 を返します。

```console
$ curl -s http://127.0.0.1:8000/api/v1/mcp-server
{"enabled":true,"mount_path":"/mcp","title":"FastAPI MCP Server","description":"FastAPI endpoints exposed as MCP tools","tool_tags":["items"]}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp
401
```

準備として、ユーザーストアは独自のものを組み込むまで(`src/auth/users.py` の `get_users_db()`)空のままです。

ローカルで試す場合は、`.env` で `ENABLE_DEMO_USERS=true` にすると、パスワードが公開されている 3 つのデモアカウントが有効になります(`development` 以外の環境では、デモアカウントの有効化は拒否されます)。

MCP のエンドポイントは、ユーザーの JWT か、`.env` の `MCP_API_KEY` に設定したキーを受け付けます。両方の使い方は README の "MCP Authentication" セクションにあります。

<!-- fastkit:generated concepts security-jwt,dependencies -->

- [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/)

<!-- /fastkit:generated -->

## fastapi-llm-agent {#fastapi-llm-agent}

Server-Sent Events で応答をストリーミングし、同梱の 2 つのツール(`calculator`、`current_time`)を使ってツール呼び出しループを実行する Claude のチャットエージェントです。会話は、差し替え可能なインターフェースの裏でメモリ上に保持されます。

テストでは Anthropic のクライアントを、あらかじめ応答を決めたフェイクに差し替えるため、API キーもネットワークも必要ありません。

```console
$ fastkit init --template fastapi-llm-agent --project-name chat_agent
```

| メソッド | パス | 概要 |
|---|---|---|
| POST | `/api/v1/chat` | Chat |
| GET | `/api/v1/conversations/{conversation_id}` | Read Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |

テストの実行とエンドポイントの利用には、特別な準備は必要ありません。アプリは API キーなしで起動し、88 件のテストは `uv run pytest` で合格します。

実際にチャットするには Anthropic の API キーが必要です。

1. `.env` に `ANTHROPIC_API_KEY` を設定します(fastkit は空のままにしています)。
2. `bash scripts/chat.sh "What is 12 * 34?"` でメッセージを送ります。

代わりに Anthropic 互換のゲートウェイを使う場合は、`LLM_BASE_URL` を設定し、ゲートウェイが Bearer 認証を使うなら `LLM_AUTH_TOKEN` も設定します。

<!-- fastkit:generated concepts async,settings -->

- [並行処理と async / await](https://fastapi.tiangolo.com/async/)
- [設定と環境変数](https://fastapi.tiangolo.com/advanced/settings/)

<!-- /fastkit:generated -->

## fastapi-report-worker {#fastapi-report-worker}

レポートを承認して API を停止し、`uv run python -EBS -m src.worker work` を実行します。API を再起動して結果を確認します。`REPORT_DB` と `REPORT_KEY` の設定方法はプロジェクトの README を参照してください。テストでは一時 SQLite ファイルを使います。

```console
$ fastkit init --template fastapi-report-worker --project-name closing
```

| メソッド | パス | 概要 |
|---|---|---|
| POST | `/api/v1/reports/{key}` | Approve Report |
| GET | `/api/v1/reports/{key}` | Read Report |
