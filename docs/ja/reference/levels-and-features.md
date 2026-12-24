# レベルと機能

このページでは、`fastkit init` で作成できるものを一覧にしています。

- 5 つのレベル
- 機能のオプションとそれらの間のルール
- パッケージマネージャー
- サンプルプロジェクト

表の内容は、コマンドラインと Web ジェネレーターも読み込むカタログから生成しています。

どれを選べばよいかは、[レベルを選ぶ](../how-to/choose-a-level.md)と[機能をカスタマイズする](../how-to/customise-features.md)で説明しています。

## レベル

<!-- fastkit:generated levels -->

| レベル | 説明 | テンプレート | データベースの質問 | 最初に読むファイル |
| --- | --- | --- | --- | --- |
| `hello` | main.py 1 ファイルにエンドポイント 3 つとメモリ上のデータをまとめ、テストも付いています。 | `fastapi-hello` | なし | `main.py` を上から下まで読んでみましょう。各コメントに、その部分を説明する FastAPI チュートリアルのページへのリンクがあります。 |
| `single-file` | アプリ全体を 1 つのモジュールにまとめた構成で、設定とテストも用意しています。 | `fastapi-single-module`(プリセット `single-module`) | あり(既定値: None) | `src/main.py` を読みましょう。設定、アプリ、ルートが 1 つのモジュールにまとまっています。 |
| `layered` | ルート、CRUD、スキーマ、コア設定がレイヤーごとに分かれています。 | `fastapi-default`(プリセット `classic-layered`) | あり(既定値: None) | `src/main.py` を読み、続いて `src/api/routes/items.py`、`src/crud/items.py`、`src/schemas/items.py` を読みましょう。 |
| `domain` | ドメインごとにパッケージを 1 つ置き、その中にルーター、サービス、リポジトリを持たせます。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: None) | `src/app/main.py` を読み、続いて `src/app/domains/items/` の `router.py`、`service.py`、`repository.py` を読みましょう。 |
| `production` | ドメイン型に PostgreSQL、Alembic、JWT、CI、Docker を加えた構成です。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: PostgreSQL) | `src/app/main.py` を読み、続いて `src/app/domains/items/` を読みましょう。README.md には、選択した機能が 1 つずつ説明されています。 |

<!-- /fastkit:generated -->

`hello` は `fastapi-hello` をそのままコピーし、機能のオプションは受け付けません。それ以外のレベルはそれぞれ 1 つのプリセットを指定し、そのプリセットが、プロジェクトの元になるテンプレートを指定します。

`production` は、`domain-starter` プリセットに次の決まった選択を加えたものです。

- PostgreSQL
- Alembic
- JWT
- Coverage
- 構造化ログ
- ruff
- GitHub Actions
- Docker
- docker-compose

この選択は、カスタマイズの手順か `--feature` で変更できます。

`minimal` プリセットを指定した fastkit 1.x の設定ファイルも、引き続き読み込めます。現在の `minimal` は `single-module` を意味します。

## 生成されたファイルの置き場所

各プリセットは、機能が生成するモジュールを、テンプレート自体のコードと並べて配置します。

| モジュール | `single-module` (`single-file`) | `classic-layered` (`layered`) | `domain-starter` (`domain`, `production`) |
| --- | --- | --- | --- |
| 設定 | `src/main.py`(生成されたモジュールが設定を読み込むようになると `src/core/config.py`) | `src/core/config.py` | `src/app/core/config.py` |
| データベース | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| 認証 | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| レディネスプローブ(データベースまたは Redis キャッシュを使う場合) | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| ページネーション | 機能を選択した場合は `src/core/pagination.py` | `src/core/pagination.py` | `src/app/core/pagination.py` |

生成されたモジュールは、`.env` を読み込む設定モジュールから設定値を読み取ります。

`layered`、`domain`、`production` で PostgreSQL、MySQL、SQLite のいずれかを選ぶと、サンプルの `/items` API はアイテムをそのデータベースに保存します。MongoDB や Redis を選んだ場合、サンプルの API は独自のストアを使い続けます。fastkit はそのことをメモとして表示し、`README.md` にも記載します。

## テストツールとリントツール

| レベル | 開発用の依存関係 | ツールの設定 |
| --- | --- | --- |
| `hello` | pytest、httpx | `pyproject.toml` の `[tool.pytest.ini_options]` |
| `single-file` | pytest、pytest-cov、httpx、black、isort、mypy、ruff | `pyproject.toml` で pytest、coverage、black、isort、mypy、ruff を設定 |
| `layered`、`domain` | 同上 | 同上。加えて `scripts/lint.sh`(black、isort、`mypy src`、`ruff check`) |
| `production` | 同上。加えて aiosqlite、httpx2、pytest-asyncio | 同上 |

`hello` 以外のすべてのレベルで、`uv run pytest --cov` を実行するとカバレッジが報告されます。

機能を選択した場合、fastkit はプロジェクトのルートに `conftest.py` も作成します。このファイルは、テストがアプリケーションをインポートする前に、テスト専用の設定を行います。

## 機能を main.py に組み込む仕組み

どのレベルでも、テンプレートの `main.py` はそのまま使われます。fastkit は、その中にある 2 つのコメント行の位置に各機能を追加します。

- `# fastkit:imports` の位置には、生成されたモジュールのインポート行が入ります。
- `# fastkit:routes` の位置には、機能ごとに 1 つの文が入ります。認証のルートのような業務用のルーターは `settings.API_V1_PREFIX`(既定値は `/api/v1`)の下にマウントされ、データベースの lifespan ルーターと `/ready` プローブはルートパス直下にマウントされます。

構造化ログのための `setup_logging(app)` のようなミドルウェアの設定は、CORS のブロックより上に入ります。そのため、CORS は常に最も外側のミドルウェアになります。

`fastkit --debug init` を実行すると、fastkit が追加したものを列挙する `Wired generated features into src/app/main.py: ...` という行が表示されます。

## fastkit が変更しないもの

fastkit がテンプレートの `main.py` に加える変更は、2 つのコメント行の位置にインポート行と単独の文を追加することだけです。テンプレートのコードやテンプレートの lifespan を書き換えることはありません。起動時や終了時の処理が必要な機能は、その処理を自身のルーターに含めて持ち込みます。

唯一の例外は `single-file` です。生成されたモジュールが設定を必要とする場合、fastkit は設定を `src/main.py` から `src/core/config.py` に移し、そのことをメモとして表示します。そうしないと、そのモジュールが `src.main` をインポートすることになるためです。

## 機能 {#features}

<!-- fastkit:generated features -->

### データベース

データベースと ORM を選びます。オプションは `--database OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | asyncpg を使う非同期 SQLAlchemy で PostgreSQL に接続します。 | `asyncpg`、`sqlalchemy[asyncio]` |  | [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | aiomysql を使う非同期 SQLAlchemy で MySQL に接続します。 | `aiomysql[rsa]`、`sqlalchemy[asyncio]` |  | [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | PyMongo の非同期クライアントで MongoDB に接続します。 | `pymongo>=4.13` |  | [Lifespan イベント](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | Redis をキーバリューストアとして使います(redis-py の asyncio クライアント)。 | `redis[hiredis]` |  | [Lifespan イベント](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | aiosqlite を使う非同期 SQLAlchemy で SQLite ファイルに接続します。サーバーは不要です。 | `sqlalchemy[asyncio]`、`aiosqlite` |  | [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### 認証

ユーザー認証と認可を選びます。オプションは `--feature authentication=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `JWT` | JWT を使う OAuth2 パスワードフローです(API に推奨)。 | `pyjwt[crypto]`、`pwdlib[argon2]`、`email-validator`、`python-multipart` |  | [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | authlib を使う OAuth2 です。 | `authlib`、`itsdangerous`、`httpx2` |  | [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | ユーザー管理機能一式です(JWT を使用し、SQL データベースのみに対応)。 | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | 従来型のセッションベース認証です。 | `itsdangerous`、`pwdlib[argon2]`、`email-validator` |  | [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/) |

### バックグラウンドタスク

バックグラウンドタスクの処理方式を選びます。オプションは `--feature async_tasks=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Celery` | Redis をブローカーにする Celery ワーカーです。 | `celery[redis]`、`redis[hiredis]` |  | [バックグラウンドタスク](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | Redis をブローカーにする Dramatiq ワーカーです。 | `dramatiq[redis]`、`redis[hiredis]` |  | [バックグラウンドタスク](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### テスト

テストフレームワークとツールを選びます。オプションは `--feature testing=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Basic` | API テスト用の pytest と httpx です。 |  | `pytest`、`pytest-asyncio`、`httpx`、`httpx2` | [テスト](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | 基本構成にコードカバレッジを加えます。 |  | `pytest`、`pytest-asyncio`、`pytest-cov`、`httpx`、`httpx2` | [テスト](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | カバレッジに、フィクスチャ用の faker と factory-boy を加えます。 |  | `pytest`、`pytest-asyncio`、`pytest-cov`、`httpx`、`httpx2`、`faker`、`factory-boy` | [テスト](https://fastapi.tiangolo.com/tutorial/testing/) |

### キャッシュ

レスポンスとデータのキャッシュを選びます。オプションは `--feature caching=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Redis` | Redis でレスポンスをキャッシュします(fastapi-cache2)。 | `redis[hiredis]`、`fastapi-cache2`、`jinja2` |  | [ドキュメント](https://github.com/long2ice/fastapi-cache) |

### モニタリング

アプリケーションの監視とログを選びます。オプションは `--feature monitoring=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Loguru` | Loguru でログを強化します。 | `loguru` |  | [ドキュメント](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | 分散トレーシングとメトリクスを提供します。 | `opentelemetry-api`、`opentelemetry-sdk`、`opentelemetry-instrumentation-fastapi`、`opentelemetry-exporter-otlp-proto-http` |  | [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Prometheus のメトリクス計測を提供します。 | `prometheus-client`、`prometheus-fastapi-instrumentator` |  | [ドキュメント](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### ユーティリティ

追加のユーティリティとミドルウェアを選びます。オプションは `--feature utilities=OPTION` で指定します。複数のオプションはカンマで区切ります。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `CORS` | すべてのプロジェクトに組み込まれています。 |  |  | [CORS](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | クライアントごとに API のリクエスト数を制限します(limits)。 | `limits>=3.4` |  | [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | すべてのプロジェクトに組み込まれています。 |  |  | [クエリパラメータ](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | WebSocket エンドポイントの例です(websockets)。 | `websockets` |  | [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/) |

### マイグレーション

データベーススキーマのマイグレーションを選びます。オプションは `--feature migrations=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Alembic` | alembic.ini、非同期の alembic/env.py、scripts/migrate.sh を作ります。 | `alembic` |  | [ドキュメント](https://alembic.sqlalchemy.org/en/latest/) |

### 開発ツール

開発ツールと CI の設定を選びます。オプションは `--feature tooling=OPTION` で指定します。複数のオプションはカンマで区切ります。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `ruff` | pyproject.toml に ruff と ruff-format の設定を追加します(black と isort の代わり)。 |  | `ruff` | [ドキュメント](https://docs.astral.sh/ruff/) |
| `pre-commit` | .pre-commit-config.yaml を作ります。 |  | `pre-commit` | [ドキュメント](https://pre-commit.com/) |
| `github-actions` | .github/workflows/test.yml を作ります(Python 3.12)。 |  |  | [ドキュメント](https://docs.github.com/en/actions) |
| `devcontainer` | .devcontainer/devcontainer.json を作ります。 |  |  | [ドキュメント](https://containers.dev/) |
| `makefile` | install/test/lint/format/run を備えた Makefile を作ります。 |  |  | [ドキュメント](https://www.gnu.org/software/make/manual/make.html) |

### ログ

アプリケーションのログ形式を選びます。オプションは `--feature logging=OPTION` で指定します。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `structured` | JSON ログと X-Request-ID の相関ミドルウェアを提供します(標準ライブラリのみ)。 |  |  | [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/) |

### デプロイ

コンテナ用のデプロイファイルを選びます。オプションは `--feature deployment=OPTION` で指定します。複数のオプションはカンマで区切ります。

| オプション | 概要 | 実行時のパッケージ | 開発用のパッケージ | 詳しく見る |
| --- | --- | --- | --- | --- |
| `Docker` | Dockerfile を作ります。 |  |  | [コンテナでの FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | docker-compose.yml を作ります(Docker を含む)。 |  |  | [コンテナでの FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## ルール

<!-- fastkit:generated rules -->

- 「認証の `FastAPI-Users`」には、「データベースの `PostgreSQL`、`MySQL` または `SQLite`」が必要です。
- 「デプロイの `docker-compose`」を選ぶと、「デプロイの `Docker`」も選択されます。
- 「データベースの `PostgreSQL` または `MySQL`」を選ぶと、開発用の `aiosqlite` が追加されます。
- 「キャッシュの `Redis`」、「バックグラウンドタスクの `Celery` または `Dramatiq`」を選んだ場合、キャッシュとタスクキューの両方で Redis を使います(共有の依存関係)。

<!-- /fastkit:generated -->

## パッケージマネージャー

<!-- fastkit:generated package-managers -->

| パッケージマネージャー | 依存関係ファイル | 説明 |
| --- | --- | --- |
| `pip` | `requirements.txt` | Python 標準のパッケージマネージャーです。 |
| `uv` | `pyproject.toml` | 高速な Python パッケージマネージャーです。 |
| `pdm` | `pyproject.toml` | モダンな Python の依存関係管理ツールです。 |
| `poetry` | `pyproject.toml` | Python の依存関係管理とパッケージ化を行うツールです。 |

<!-- /fastkit:generated -->

## サンプルプロジェクト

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

## FastAPI の概念 {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [最初のステップ](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [パスパラメータ](https://fastapi.tiangolo.com/tutorial/path-params/)
- [クエリパラメータ](https://fastapi.tiangolo.com/tutorial/query-params/)
- [リクエストボディ](https://fastapi.tiangolo.com/tutorial/body/)
- [レスポンスモデル](https://fastapi.tiangolo.com/tutorial/response-model/)
- [レスポンスステータスコード](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [エラーハンドリング](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [yield を使う依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [複数ファイルで作る大きなアプリケーション](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [設定と環境変数](https://fastapi.tiangolo.com/advanced/settings/)
- [Lifespan イベント](https://fastapi.tiangolo.com/advanced/events/)
- [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/)
- [テスト](https://fastapi.tiangolo.com/tutorial/testing/)
- [バックグラウンドタスク](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/)
- [コンテナでの FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/)
- [並行処理と async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
