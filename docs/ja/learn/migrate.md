# ドメイン構成とデータベースへ移行する

このページでは、`shop` を `domain` レベルに移します。このレベルでは、アイテムは SQL データベースに保存されます。

このページでは、次のことを学びます。

- FastAPI が SQLAlchemy を通じて非同期の SQL データベースと連携する方法
- `yield` を使う依存関係がリクエストごとにデータベースセッションを渡し、終了後に後片付けをする仕組み
- lifespan イベントとは何か
- ドメインパッケージが 1 つのリソースをルーター、サービス、リポジトリに分ける方法

また、次のものも使います。

- fastkit の `--database` オプション
- Alembic によるマイグレーションのオプション
- 生成された README の "Selected features" セクション
- ドメイン構成のプロジェクトでの `fastkit addroute`

## 次のレベルの新しいプロジェクト

fastkit はプロジェクトを別のレベルに変換しません。新しいプロジェクトを作成し、自分のコードをそこに移します。

新しいプロジェクトも `shop` という名前になるので、`layered` レベルの `shop` とは別のフォルダーで作業してください。

```console
$ fastkit init --level domain --name shop --database SQLite --feature migrations=Alembic --no-venv -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage; Migrations: Alembic                     │
...
```

SQLite はデータベース全体を 1 つのファイルに保存し、サーバーを必要としないので、開発に向いています。

Alembic のオプションは、データベースのマイグレーションを追加します。`Testing: Coverage` は `pytest-cov` を使うテストの構成で、`hello` より後のすべてのレベルに含まれています。

`README.md` の "Selected features" の下には、これらの機能ごとにセクションがあり、次の内容が書かれています。

- その機能の役割
- 追加したファイル
- 読み込む設定

新しく作成されるファイルは次のとおりです。

```console
$ cd shop
$ find src alembic -type f -not -name '__init__.py' | sort
alembic/env.py
alembic/script.py.mako
alembic/versions/182fb3ba8f64_initial.py
...
src/app/core/database.py
...
src/app/domains/items/models.py
src/app/domains/items/repository.py
src/app/domains/items/router.py
src/app/domains/items/schemas.py
src/app/domains/items/service.py
src/app/features/readiness.py
src/app/main.py
```

## items というドメイン

ドメインパッケージは、1 つのリソースに関するものをすべて 1 つのフォルダーにまとめます。`src/app/domains/items/` の各ファイルの役割は次のとおりです。

- `router.py` は HTTP を扱います。
- `service.py` はルールを持ちます。
- `repository.py` は SQL を実行します。
- `models.py` はテーブルを定義します。
- `schemas.py` は JSON を定義します。

ルーターは依存関係 `get_item_service(session: SessionDep)` からサービスを受け取ります。この依存関係は、リクエストのデータベースセッションを `ItemRepository` で包み、さらにそのリポジトリを `ItemService` で包みます。

アイテムが見つからないとき、サービスは独自のエラーを発生させ、ルーターがそれを 404 に変換します。

ハンドラーは `async def` で、データベースの処理を `await` します。あるリクエストがデータベースを待っている間、サーバーはほかのリクエストを処理します。

SQL を書く場所はリポジトリだけです。

```python title="src/app/domains/items/repository.py"
    async def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        """Store a new item and commit; the database hands out its id."""
        item = Item(name=name, price=price, in_stock=in_stock)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item
```

## データベースセッション

SQLAlchemy のエンジンは、データベース接続のプールを保持しています。セッションは、ひとまとまりの処理のために接続を 1 つ借ります。

`src/app/core/database.py` はエンジンとセッションの両方を作成し、リクエストごとにセッションを 1 つ渡します。

```python title="src/app/core/database.py"
# A dependency with `yield` gives the endpoint a session and closes it afterwards.
# https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield one session per request and roll it back if the request fails."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


#: ``session: SessionDep`` in an endpoint or service dependency signature.
SessionDep = Annotated[AsyncSession, Depends(get_db)]


# A lifespan runs its code after `yield` once, when the application shuts down.
# https://fastapi.tiangolo.com/advanced/events/
@asynccontextmanager
async def engine_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Dispose of the connection pool when the application shuts down."""
    try:
        yield
    finally:
        await engine.dispose()
```

FastAPI は `yield` を使う依存関係を次の順序で実行します。

1. 依存関係を `yield` まで実行します。
2. `yield` された値をエンドポイントに渡します。
3. 残りの部分をレスポンスの後に実行します。

この例の残りの部分は、例外が通過したときに、セッションがまだコミットしていない処理をロールバックします。また、`async with` によってセッションは必ず閉じられます。

ただし、このロールバックでリクエスト全体が取り消されるわけではありません。リポジトリの各メソッドは自分の変更をそれぞれコミットしており(`await self.session.commit()`)、コミット済みの内容はそのまま残ります。

lifespan も、アプリケーション全体に対して同じように動作します。`yield` より前のコードは起動時に、後のコードは終了時に実行されます。`src/app/main.py` は、`app.include_router(database_lifespan)` でこの lifespan を追加します。

データベースの URL は設定 `DATABASE_URL` から読み込まれ、既定値は `sqlite+aiosqlite:///./app.db` です。

## テーブルを作成する

Alembic は、`alembic/versions/` にあるマイグレーションスクリプトでテーブルを作成・変更します。最初のスクリプトは `items` テーブルを作成します。

```console
$ uv sync -q
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
```

後でモデルを変更したときに、その変更を記録する方法は README の Alembic のセクションに書かれています。`alembic revision --autogenerate -m "add orders"` です。

!!! warning "自動生成されたリビジョンは必ず読む"
    自動生成されたリビジョンは下書きです。Alembic は一部の変更を誤って推測することがあるので(たとえば、列名の変更は列の削除と新しい列の追加として出力されます)、実際のデータに対して実行する前に、内容を読んでテストしてください。

## 再起動してもアイテムが残る

1. `uv run uvicorn src.app.main:app` でサーバーを起動します。
2. 2 つ目のターミナルで、アイテムを作成します。

    ```console
    $ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Lamp", "price": 25.5}'
    {"id":1,"name":"Lamp","price":25.5,"in_stock":true}
    ```

3. Ctrl+C でサーバーを止めます。
4. もう一度起動します。
5. アイテムの一覧を取得します。ランプはまだ残っています。また、データベースが応答するので、`/ready` は `ok` を返します。

    ```console
    $ curl -s http://127.0.0.1:8000/api/v1/items
    {"items":[{"id":1,"name":"Lamp","price":25.5,"in_stock":true}],"total":1,"limit":20,"offset":0}
    $ curl -s http://127.0.0.1:8000/ready
    {"status":"ok"}
    ```

## users を移す

`fastkit addroute` はドメイン構成のプロジェクトでも動作し、ドメインパッケージを作成します。

```console
$ fastkit addroute users .
...
Files to create (7):
  + src/app/domains/users/__init__.py
...
  + tests/test_users.py
Files to modify (1):
  ~ src/app/api/router.py
Note: users keeps its records in memory (src/app/domains/users/repository.py); src/app/domains/items/ shows the SQL-backed version (model, repository, service and router); an Alembic revision in alembic/versions/ creates its table.

Do you want to add route 'users' to the current project? [Y/n]: y
...
```

`users` にテーブルを持たせるには、メモ(Note)が挙げている items のファイルにならってください。

[アプリをテストする](test.md)で書いた自分のテストは、import を変えれば移せます。このプロジェクトでは、エンドポイントが `get_user_service` から `UserService` を受け取るからです。

次の行を変更してください。ファイルの残りの部分はそのままで、91 個のテストがすべて成功します。

```python title="tests/test_users_override.py"
from src.app.domains.users.repository import UserRepository
from src.app.domains.users.router import get_user_service
from src.app.domains.users.service import UserService
from src.app.main import app
# ...
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
```

## PostgreSQL に切り替える

PostgreSQL はデータベースサーバーなので、Docker などでサーバーを動かします。

次に、その非同期ドライバーである `asyncpg` をインストールし、`DATABASE_URL` がそのサーバーを指すようにします。

```console
$ docker run -d --name shop-db -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=shop -e POSTGRES_DB=shop -p 5432:5432 postgres:16-alpine
0acce6b1c7b75671fb3d42ef3bd279825c9a256825131db2a0bc70b0206b3ba0
$ uv add asyncpg
...
 + asyncpg==0.32.0
```

`.env` に `DATABASE_URL=postgresql+asyncpg://shop:shop@localhost:5432/shop` という行を追加します。URL の形式は `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE` です。

!!! note "SQLite の行は移されない"
    `alembic upgrade head` は、新しい空のデータベースにテーブルを作成します。SQLite ファイル `app.db` にある行はコピーされません。

テーブルを作成し、サーバーを再起動して、アイテムを作成します。

```console
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
$ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Desk", "price": 120}'
{"id":1,"name":"Desk","price":120.0,"in_stock":true}
$ docker exec shop-db psql -U shop -c "SELECT * FROM items;"
 id | name | price | in_stock
----+------+-------+----------
  1 | Desk |   120 | t
(1 row)
```

Python のコードは一切変更していません。テストは引き続きメモリ上の SQLite データベースで実行されるので(プロジェクトのルートにある `conftest.py` が、アプリを import する前にそう設定します)、`uv run pytest` にサーバーは必要ありません。

作業が終わったら、`docker rm -f -v shop-db` でコンテナとそのデータを削除します。

## FastAPI のドキュメント

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL データベース](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [yield を使う依存関係](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan イベント](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## 次へ

[本番環境にデプロイする](deploy.md)では、ログイン機能、構造化ログ、コンテナを備えた `production` レベルで `shop` を作成します。
