# 生成されるプロジェクト

このページでは、`fastkit init` が作成するすべてのプロジェクトに共通する点を説明します。

- プロジェクトが提供する HTTP API
- 設定
- 依存関係ファイル
- ほかの `fastkit` コマンドが読み取るメタデータのブロック
- fastkit がコードに残すコメント

各レベルがファイルをどこに置くかは、[レベルと機能](levels-and-features.md)のページに一覧があります。

## HTTP API {#http-api}

`layered`、`domain`、`production` の各レベルは同じサンプルの API を提供し、`fastkit addroute` が追加するリソースもすべて同じルールに従います。`domain` プロジェクトのルートは次のとおりです。

| メソッドとパス | 成功時 | エラー時 |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200、アイテム 1 ページ分 | 422 |
| `POST /api/v1/items` | 201(`Location` ヘッダー付き) | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404, 422 |
| `DELETE /api/v1/items/{item_id}` | 204、ボディは空 | 404, 422 |

この表の背後にあるルールは次のとおりです。

- 業務用のルートは、`API_V1_PREFIX` 設定(既定値は `/api/v1`)の下に置かれます。パスの末尾にスラッシュは付きません。
- `GET /health` はルートパス直下にあり、認証なしで、データベースにもアクセスせずに応答します。
- データベースまたは Redis キャッシュを使う場合は、ルートパス直下に `GET /ready` が追加されます。このエンドポイントは 200 `{"status": "ok"}` を返し、チェックが失敗した場合や 2 秒より長くかかった場合は 503 `{"status": "unavailable"}` を返します。
- 一覧のエンドポイントは `limit`(1 から 100、既定値 20)と `offset`(0 以上)を受け取り、`{"items": [...], "total": 0, "limit": 20, "offset": 0}` を返します。範囲外の値には 422 レスポンスを返し、値を範囲内に丸めることはしません。
- `POST` は、新しいアイテムの完全な URL を含む `Location` ヘッダーを付けて 201 を返します。
- `PUT` はアイテムを置き換え、`POST` と同じボディを受け取ります。`PATCH` は、送信したフィールドだけを変更します。
- `DELETE` は、空のボディで 204 を返します。
- 存在しないアイテムには、`{"detail": "Item not found"}` を付けて 404 を返します。401 レスポンスには必ず `WWW-Authenticate` ヘッダーが付きます。
- リクエストボディとレスポンスボディには、`ItemCreate`(`POST`、`PUT`)、`ItemUpdate`(`PATCH`)、`ItemRead`(レスポンス)の各スキーマを使います。一覧のレスポンスは `Page[ItemRead]` です。

アイテムのフィールドはレベルによって異なります。`layered` のアイテムには `name`、`description`、`price`、`category` があり、`domain` と `production` のアイテムには `name`、`price`、`in_stock` があります。

`production` では、次のエンドポイントが追加されます。

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/token`(フォームエンコード)
- `GET /api/v1/users/me`
- `GET /api/v1/users/{user_id}`

残りの 2 つのレベルは、より小規模です。`hello` は 1 つの `main.py` で `GET /`、`POST /items`(201、`Location` ヘッダーなし)、`GET /items/{item_id}`(存在しない場合は 404)を提供し、プレフィックスも `/health` もありません。`single-file` は、ルートを追加するまでは `GET /` と `GET /health` だけを提供します。

## 設定

`hello` 以外のすべてのレベルには、pydantic-settings をベースにした設定モジュールが 1 つあります。

- `single-file` では `src/main.py` または `src/core/config.py`
- `layered` では `src/core/config.py`
- `domain` と `production` では `src/app/core/config.py`

設定モジュールは、まず環境変数を読み、次に `.env` を読みます。

- `.env.example` は共有用のコピーで、プレースホルダーの値と、設定ごとのコメントが入っています。
- `.env` は、fastkit が `.env.example` をもとに、固有の `SECRET_KEY` を入れて作成します。`.gitignore` は `.env` と `.env.*` を git の管理対象から外し、`.env.example` は管理対象に含めます。
- `ENVIRONMENT` は `development`、`staging`、`production` のいずれかです(既定値は `development`)。
- `ENVIRONMENT=staging` または `production` の場合、`SECRET_KEY` が明示的に設定されていないとき、`changethis` のような公開されたサンプル値のとき、32 バイトより短いときは、アプリケーションが起動を拒否します。`development` では、サンプル値を使っても警告が表示されるだけです。
- `BACKEND_CORS_ORIGINS` には、API の呼び出しを許可するブラウザーのオリジンを、カンマ区切りか JSON のリストで指定します。オリジンを指定しない場合、CORS ミドルウェアは組み込まれません。`*` を指定した場合、認証情報(credentials)は無効になります。

`domain` プロジェクトで短いキーを指定したときに、起動が拒否される例です。

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## 依存関係ファイル

どのプロジェクトも依存関係を 2 つの形式で持っているので、どのパッケージマネージャーでも使えます。

- `pyproject.toml` では、`[project].dependencies` に実行時のパッケージが、`dev` 依存関係グループ(`[dependency-groups]`)にテストツールとリントツールが入っています。`layered`、`domain`、`production` では、同じツールが `[project.optional-dependencies] dev` にも記載されています。
- `requirements.txt` には実行時のパッケージだけが入っており、`Dockerfile` はこのファイルを使ってインストールします。`requirements-dev.txt` は `-r requirements.txt` で始まり、ツールを追加します。

`uv sync`、`pdm install`、`poetry install` は `pyproject.toml` を読みます。pip の場合は `pip install -r requirements-dev.txt` を実行します。プロジェクトの `README.md` には、選んだパッケージマネージャー用のコマンドが書かれています。

## テストとツールの設定

ツールの設定はすべて `pyproject.toml` にあり、`pytest.ini` や `setup.cfg` はありません。`[tool.pytest.ini_options]` は、すべてのレベルで pytest を設定します。

`single-file` 以降では、次の設定も入ります。

- `[tool.coverage.run]` と `[tool.coverage.report]` によって、`pytest --cov` が `src/` のコードを計測し、テストで一度も実行されなかった行を一覧にします。
- `[tool.black]`、`[tool.isort]`、`[tool.mypy]`、`[tool.ruff]` がリントツールを設定します。

`layered` プロジェクトでの例です。

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

SQL データベースを使う場合は、`[tool.coverage.run]` で `concurrency = ["greenlet", "thread"]` も設定されます。そのため、await したクエリのあとに実行される行も、カバレッジに数えられます。

## `[tool.fastapi-fastkit]` ブロック {#the-fastapi-fastkit-block}

`pyproject.toml` の末尾には、プロジェクトがどのように作られたかを記録するブロックがあります。次の例は `production` プロジェクトのものです。

```toml title="pyproject.toml"
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT", "testing:Coverage", "migrations:Alembic", "logging:structured", "tooling:ruff", "tooling:github-actions", "deployment:Docker", "deployment:docker-compose"]
```

| キー | 意味 |
| --- | --- |
| `managed` | フォルダーが fastkit のプロジェクトであることを示します。`fastkit addroute`、`fastkit doctor`、`fastkit deleteproject` はこのキーを確認します。 |
| `version` | プロジェクトを作成した fastkit のバージョンです。 |
| `template` | プロジェクトの元になったテンプレートです。 |
| `preset` | レベルのプリセットです。`hello` にはありません。 |
| `package_manager` | プロジェクトの設定に使ったパッケージマネージャーです。`.venv` がないときに `fastkit runserver` が表示するコマンドには、この値が使われます。 |
| `app_module` | `fastkit runserver` が起動するアプリケーションです(`hello` では `main:app`、`single-file` と `layered` では `src.main:app`)。 |
| `features` | 選択したオプションを `axis:option` の形式で並べたものです。機能を選択していない場合は空です。 |

また、`[project]` の `description` は `[FastAPI-fastkit templated]` で始まります。

`pyproject.toml` を編集するときは、このブロックを残してください。ブロックがないと、`fastkit doctor` には `--force` が必要になり、ブロックを使うチェックはスキップされます。

## README.md の次のステップ

生成される各 `README.md` には、`fastkit init` が最後に表示する Next steps(次のステップ)が入っています。この Next steps は、クローンしたばかりのプロジェクト向けに次のように書き直されています。

- `cd` を含まない
- 環境を作成する手順を含む
- サーバーの起動に uvicorn を使う

Next steps は、2 つのコメント行に挟まれています。

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

機能を選択した場合、このブロックには "Selected features"(選択した機能)のセクションも入り、オプションごとに見出しが 1 つ付きます(例: `### Database: PostgreSQL`)。各見出しの下には、次の内容が書かれています。

- そのオプションが追加するもの
- そのファイル
- その設定
- ドキュメントへのリンク

2 つのコメント行の外にあるテキストは、自由に書き換えてかまいません。fastkit が README を書き直すときは、コメント行に挟まれた部分だけを置き換えます。

## 概念コメント

レベルから作成したプロジェクトでは、テンプレートのコードと、機能が追加するコードが、FastAPI の各構成要素をそれが最初に登場する場所で 2 行のコメントで説明しています。1 行目は 1 文の説明で、2 行目はその要素を解説している FastAPI ドキュメントのページのアドレスです。

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

サンプルのテンプレートにはこのようなコメントはありません。各サンプルが扱っている概念は、サンプルプロジェクトについてのハウツーガイドのページに一覧があります。

1 つのプロジェクトに入る概念コメントは、概念ごとに 1 つまでです。アドレスは [FastAPI の概念](levels-and-features.md#fastapi-concepts)の一覧から取っています。`fastkit addroute` が書くコードには、概念コメントはありません。

## main.py のコメント行

テンプレートは、`main.py` と、リソースのルーターをまとめるルーターモジュール(`layered` では `src/api/api.py`、`domain` と `production` では `src/app/api/router.py`)の中で、2 つの位置に印を付けています。

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

`fastkit init` は、選択した機能のインポートとルーターの登録をこれらの行の位置に追加し、`fastkit addroute` は、新しいリソースのインポートとルーターの登録を追加します。

これらのファイルを編集するときは、どちらの行も残しておいてください。

`single-file` プロジェクトでは、`src/main.py` の設定部分が `# fastkit:settings-start` と `# fastkit:settings-end` で囲まれています。生成されたモジュールが設定を必要とすると、fastkit はこの部分を `src/core/config.py` に移します。
