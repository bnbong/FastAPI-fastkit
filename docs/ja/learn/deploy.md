# 本番環境にデプロイする

このページでは、次のことを行います。

- `production` レベルで `shop` を作成する
- コンテナで実行する
- リリース前にチェックする

このページでは、次のことを学びます。

- FastAPI が環境ごとに設定を読み込む方法
- JWT トークンを使う OAuth2 パスワードフローがエンドポイントを保護する仕組み
- ミドルウェアの役割(ここではリクエスト ID と構造化ログ)
- `/health` と `/ready` のプローブを備えた FastAPI をコンテナで実行する方法

また、次のものも紹介します。

- fastkit の `production` バンドル
- その Docker Compose ファイルにある `migrate` サービス
- `fastkit doctor`

## プロジェクトを作成する

`production` レベルは、`domain` レベルに機能のバンドルを加えたものです。前のページと同じように、`shop` がまだ存在しないフォルダーを使ってください。

```console
$ fastkit init --level production --name shop --no-venv -y
...
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff, github-actions; Logging: │
│                 │ structured; Deployment: Docker, docker-compose             │
...
$ cd shop
$ ls -A
.dockerignore		Dockerfile		pyproject.toml
.env			README.md		requirements-dev.txt
.env.example		alembic			requirements.txt
.gitattributes		alembic.ini		scripts
.github			conftest.py		src
.gitignore		docker-compose.yml	tests
```

`src/app/domains/` には、`items` ドメインと並んで `auth` ドメインがあり、`src/app/logging_config.py` がログを設定します。`README.md` の "Selected features" の下には、各機能の説明があります。

## 設定とシークレット

`src/app/core/config.py` は、環境変数と `.env` から設定を読み込みます。同じ名前の値が両方にある場合は、環境変数が優先されます。

fastkit は固有のキー(`SECRET_KEY=...`)を入れた `.env` を書き出しており、`.env` は Git の管理対象から除外されています。このキーは後で説明するアクセストークンに署名するものなので、秘密にしておく必要があります。

設定 `ENVIRONMENT` の値は `development`、`staging`、`production` のいずれかで、開発環境以外では、キーが弱いとアプリは起動を拒否します。

```console
$ uv sync -q
$ env ENVIRONMENT=production SECRET_KEY=too-short uv run uvicorn src.app.main:app
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti...ECRET_KEY': 'too-short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## コンテナで実行する

コンテナイメージには、アプリと Python、そしてアプリのパッケージが入っているので、Docker が動く環境ならどこでも同じように動作します。イメージの内容は `Dockerfile` に記述します。

```dockerfile title="Dockerfile"
# The image starts from the official slim Python image and adds the app on top.
# https://fastapi.tiangolo.com/deployment/docker/
FROM python:3.12-slim
# ...
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# ...
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`docker-compose.yml` は 3 つのサービスを起動します。

- `postgres`(データベース)
- `migrate`(`alembic upgrade head` を 1 回実行して終了します)
- `app`(データベースが正常な状態になり、マイグレーションが成功した後にだけ起動します)

このとき `alembic/versions/` にあるすべてのリビジョンがそのデータベースに対して実行されるので、自動生成されたリビジョンは、そのデータベースに適用される前に内容を読んでテストしてください。たとえば Alembic は、列名の変更を列の削除と新しい列の追加として認識します。

コンテナをビルドして起動し、プローブを呼び出します。

```console
$ docker compose up --build -d
...
 ✔ Container shop-postgres-1    Healthy6.7s
 ✔ Container shop-migrate-1     Exited7.6s
 ✔ Container shop-app-1         Started7.7s
$ curl -s http://127.0.0.1:8000/health
{"status":"ok"}
$ curl -s http://127.0.0.1:8000/ready
{"status":"ok"}
```

`/health` は、プロセスが動いている限り応答します。イメージの `HEALTHCHECK` がこのエンドポイントを呼び出します。

`/ready` はデータベースも確認し、データベースに到達できないときは 503 を返します。そのため、コンテナを実行するプラットフォームは、準備ができたコンテナにだけトラフィックを送れます。

!!! note "Compose ではアプリが開発モードで動く"
    コンテナも `.env` を読み込みます。`.env` には `ENVIRONMENT=development` が設定されており、これがイメージの `ENVIRONMENT=production` より優先されるので、`docker compose up` はアプリを開発モードで実行します。このことは README と `docker-compose.yml` のコメントにも書かれています。

本番モードで実行するには、次の手順に従います。

1. `app` サービスの `environment:` の下に `ENVIRONMENT=production` を追加します(ここに書いた項目は `.env` より優先されます)。

    ```yaml title="docker-compose.yml"
        environment:
          - DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}@postgres:5432/${POSTGRES_DB:-dbname}
          - ENVIRONMENT=production
    ```

2. アプリのコンテナを作り直します。

    ```console
    $ docker compose up -d
    ...
    $ docker compose exec app printenv ENVIRONMENT
    production
    ```

!!! warning "最初の起動の前にデータベースのアカウントを設定する"
    データベースのユーザー名、パスワード、データベース名の既定値は、`user`、`password`、`dbname` です。`docker-compose.yml` はこれらを `${POSTGRES_USER:-user}`、`${POSTGRES_PASSWORD:-password}`、`${POSTGRES_DB:-dbname}` としてシェルまたは `.env` から読み込み、`postgres` サービスと、`app` と `migrate` の `DATABASE_URL` の両方で使います。

    最初の `docker compose up` の前に設定してください。PostgreSQL がアカウントを作成するのは、ボリュームが空のときだけです。

    後から変更しても変わるのはアプリが送る値だけなので、アプリはデータベースに接続できなくなります。その場合は PostgreSQL の中でアカウントを変更するか、`docker compose down -v` でボリュームを削除してください。ボリュームを削除するとデータも消えます。

!!! warning "本番モードにしても HTTPS にはならない"
    `ENVIRONMENT=production` にしても通信は暗号化されません。また、以下のリクエストはパスワードとトークンを送信します。アプリを公開する前に、HTTPS を終端するプロキシやプラットフォームをアプリの前段に置いてください。[About HTTPS](https://fastapi.tiangolo.com/deployment/https/) を参照してください。

## エンドポイントを保護する

OAuth2 パスワードフローでは、クライアントがメールアドレスとパスワードをトークンエンドポイントに送り、アクセストークンを受け取ります。

このフローは、アプリケーション自身の Web ページやモバイルアプリのような、そのアプリケーション専用のクライアントに向いています。第三者のクライアントには、認可コードフローのような別のフローを使います。

JWT アクセストークンは、ユーザーと有効期限を記した署名付きの文字列です。クライアントはこれを `Authorization: Bearer <token>` ヘッダーに入れて送り返し、サーバーは `SECRET_KEY` で署名を検証します。

`src/app/domains/auth/dependencies.py` では、依存関係がこのヘッダーをログイン中のユーザーに変換します。

```python title="src/app/domains/auth/dependencies.py"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
# ...
async def get_current_user(token: TokenDep, users: UserRepositoryDep) -> User:
    """Resolve the bearer token into a live, active account."""
# ...
CurrentUser = Annotated[User, Depends(get_current_user)]
```

`OAuth2PasswordBearer` はヘッダーからトークンを読み取り、トークンがなければ 401 を返します。また、`/docs` の Swagger UI に Authorize ボタンを用意します。

`get_current_user` はトークンを検証してアカウントを読み込み、いずれかに失敗すると 401 を返します。

`current_user: CurrentUser` を宣言したエンドポイントは、`GET /api/v1/users/me` のように、ログイン中のユーザーに対してだけ実行されます。

試してみましょう。

1. ユーザーを登録します。
2. トークンを取得します。トークンエンドポイントが読み取るのは JSON ではなくフォームで、メールアドレスは `username` に入れます。
3. `TOKEN=...` のようにして、`access_token` の値をシェル変数に入れます。
4. まずトークンなしで、次にトークンありでエンドポイントを呼び出します。最後のリクエストでは、独自のリクエスト ID も送ります。

```console
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"email": "ada@example.com", "password": "correct-horse-battery"}'
{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token -d "username=ada@example.com" -d "password=correct-horse-battery"
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc5NjMxNzM5NiwiZXhwIjoxNzk2MzE5MTk2fQ.Jkd-gVyg3b9HxgmWbR3-BdraUWRhw826EzDFjlEfifg","token_type":"bearer","expires_in":1800}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me
HTTP/1.1 401 Unauthorized
...
x-request-id: b6354ce0dfad4b76acb25d2f128f2cb2

{"detail":"Not authenticated"}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me -H "Authorization: Bearer $TOKEN" -H "X-Request-ID: ada-1"
HTTP/1.1 200 OK
...
x-request-id: ada-1

{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
```

![production レベルの shop の Swagger UI。OAuth2PasswordBearer の Authorize ダイアログが開いて username と password が入力され、背後に GET /api/v1/users/me が表示されています](../img/2.0/deploy-swagger-authorize.png)

## ログとミドルウェア

ミドルウェアは、すべてのリクエストの前後、つまりエンドポイントの実行前とレスポンスの後に動くコードです。

`src/app/logging_config.py` が追加するミドルウェアは、各リクエストに ID(クライアントが送った `X-Request-ID`、なければ新しく生成したランダムな値)を付け、上のレスポンスのように `X-Request-ID` ヘッダーで返します。

```python title="src/app/logging_config.py"
# A middleware runs around every request: this one tags it and its logs with an id.
# https://fastapi.tiangolo.com/tutorial/middleware/
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach an id to every request and expose it on the response."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        # ...
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
```

その間で `await call_next(request)` がエンドポイントに応答させ、その後ミドルウェアがリクエストごとにアクセスログを 1 行書き出します。

同じファイルは、すべてのログ行を 1 つの JSON オブジェクトとして書き出すので、ログツールでフィールドごとに検索できます。

```console
$ docker compose logs app
...
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 401", "request_id": "b6354ce0dfad4b76acb25d2f128f2cb2", "method": "GET", "path": "/api/v1/users/me", "status_code": 401, "duration_ms": 0.51, "client": "192.168.176.1"}
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 200", "request_id": "ada-1", "method": "GET", "path": "/api/v1/users/me", "status_code": 200, "duration_ms": 3.51, "client": "192.168.176.1"}
```

ミドルウェアは `call_next` の前に ID を設定し、アクセスログの行を書いた後に消去します。その間にエンドポイントや依存関係が出力したログ行には ID が付き、アクセスログの行にも付きます。そのため、クライアントが伝えてきた `X-Request-ID` を手がかりに、1 つのリクエストに関するログ行を探せます。

処理されなかった例外に対する uvicorn のトレースバックはその後に書き出されるので、`"request_id": "-"` と表示されます。そのリクエストのアクセスログの行(ステータス 500)には ID が付いています。

## 継続的インテグレーション

`.github/workflows/test.yml` は、GitHub で `main` へのプッシュがあるたびと、プルリクエストのたびに実行されます。`requirements-dev.txt` をインストールした後、以下のコマンドを実行します。

プッシュする前に、`uv run bash scripts/lint.sh` で black、isort、mypy、`ruff check` を、`uv run pytest` でテストを実行してください。生成されたプロジェクトは、これらすべてと `ruff format --check .` に合格します(テストは 101 個)。

```yaml title=".github/workflows/test.yml"
      - name: Lint
        run: |
          ruff check .
          ruff format --check .

      - name: Run tests
        run: pytest
```

## リリースする前に

`fastkit doctor` は、Git にコミットされた `.env` やサンプルのままの `SECRET_KEY` のような既知の問題がないか、生成されたプロジェクトをチェックします。チェックの中には Git リポジトリが必要なものがあります。

```console
$ git init -q
$ git add .
$ fastkit doctor
...
┃Check                 ┃ Status  ┃ Severity ┃ Details                          ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│env-tracked           │ ok      │ -        │ No .env file is committed to git │
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

問題が残っているとステータス 1 で終了するので、CI のジョブで実行することもできます。見つけた問題を修正する方法は、[プロジェクトを検査して修正する](../how-to/doctor.md)で説明しています。

作業が終わったら、`docker compose down -v --rmi local` でコンテナを停止して削除し、データベースのボリュームとアプリのイメージも削除します。

## FastAPI のドキュメント

<!-- fastkit:generated concepts security-jwt,middleware,deployment-docker -->

- [パスワードと JWT トークンを使う OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [ミドルウェア](https://fastapi.tiangolo.com/tutorial/middleware/)
- [コンテナでの FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/)

<!-- /fastkit:generated -->

## 次へ

「学ぶ」コースはここで終わりです。ハウツーガイドでは個別の作業を取り上げています。まずは[レベルまたはサンプルを選ぶ](../how-to/choose-a-level.md)から始めてください。また、[CLI リファレンス](../reference/cli.md)にはすべてのコマンドとオプションが載っています。
