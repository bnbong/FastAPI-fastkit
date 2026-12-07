# 도메인 구조와 데이터베이스로 옮기기

이 페이지에서는 `shop`을 `domain` 레벨로 옮깁니다. 이 레벨에서는 아이템이 SQL 데이터베이스에 저장됩니다.

이 페이지에서 배우는 내용은 다음과 같습니다:

- FastAPI가 SQLAlchemy를 통해 비동기 SQL 데이터베이스와 함께 동작하는 방법
- `yield`를 사용하는 의존성이 요청마다 데이터베이스 세션을 제공하고 요청이 끝나면 정리하는 방법
- lifespan 이벤트가 무엇인지
- 도메인 패키지가 리소스 하나를 라우터, 서비스, 리포지토리로 나누는 방법

또한 다음 기능도 사용해 봅니다:

- fastkit의 `--database` 옵션
- Alembic 마이그레이션 옵션
- 생성된 README의 "Selected features" 섹션
- 도메인 프로젝트에서 사용하는 `fastkit addroute`

## 다음 레벨의 새 프로젝트

fastkit은 기존 프로젝트를 다른 레벨로 변환하지 않습니다. 새 프로젝트를 만들고, 직접 작성한 코드를 그 프로젝트로 옮겨야 합니다.

새 프로젝트의 이름도 `shop`이므로, 이 작업은 계층형 `shop`이 있는 폴더가 아닌 다른 폴더에서 진행합니다.

```console
$ fastkit init --level domain --name shop --database SQLite --feature migrations=Alembic --no-venv -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage; Migrations: Alembic                     │
...
```

SQLite는 데이터베이스 전체를 파일 하나에 저장하고 서버가 필요 없으므로 개발 환경에 적합합니다.

Alembic 옵션은 데이터베이스 마이그레이션을 추가합니다. `Testing: Coverage`는 `pytest-cov`를 사용하는 테스트 구성으로, `hello` 다음의 모든 레벨에 들어 있습니다.

`README.md`의 "Selected features" 아래에는 이 기능들마다 섹션이 하나씩 있으며, 각 섹션은 다음 내용을 설명합니다:

- 그 기능이 하는 일
- 그 기능이 추가한 파일
- 그 기능이 읽어 들이는 설정

새로 생긴 파일은 다음과 같습니다.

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

## 도메인 하나: items

도메인 패키지는 리소스 하나에 관한 모든 것을 폴더 하나에 모아 둡니다. `src/app/domains/items/`에 있는 파일의 역할은 다음과 같습니다:

- `router.py`는 HTTP를 처리합니다.
- `service.py`는 비즈니스 규칙을 담습니다.
- `repository.py`는 SQL을 실행합니다.
- `models.py`는 테이블을 정의합니다.
- `schemas.py`는 JSON의 형태를 정의합니다.

라우터는 `get_item_service(session: SessionDep)` 의존성에서 서비스를 받습니다. 이 의존성은 요청의 데이터베이스 세션을 `ItemRepository`로 감싸고, 그 리포지토리를 다시 `ItemService`로 감쌉니다.

아이템이 없으면 서비스는 자체 오류를 발생시키고, 라우터는 이 오류를 404 응답으로 바꿉니다.

핸들러는 `async def` 함수이며 데이터베이스 작업을 `await`합니다. 따라서 한 요청이 데이터베이스를 기다리는 동안 서버는 다른 요청을 처리합니다.

SQL은 리포지토리에만 있습니다.

```python title="src/app/domains/items/repository.py"
    async def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        """Store a new item and commit; the database hands out its id."""
        item = Item(name=name, price=price, in_stock=in_stock)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item
```

## 데이터베이스 세션

SQLAlchemy의 엔진은 데이터베이스 연결의 풀을 관리합니다. 세션은 하나의 작업 단위를 처리하는 동안 연결 하나를 빌려 씁니다.

`src/app/core/database.py`는 엔진과 세션을 모두 만들고, 요청마다 세션을 하나씩 전달합니다.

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

FastAPI는 `yield`를 사용하는 의존성을 다음 순서로 실행합니다:

1. 의존성을 `yield`까지 실행합니다.
2. `yield`가 내놓은 값을 엔드포인트에 전달합니다.
3. 응답을 보낸 뒤에 나머지 부분을 실행합니다.

이 예시에서 나머지 부분은 예외가 전파될 때 세션이 아직 커밋하지 않은 작업을 롤백하며, `async with`는 어떤 경우에도 세션을 닫습니다.

다만 이 롤백이 요청 전체를 되돌리지는 않습니다. 리포지토리 메서드는 각자 자신의 변경 사항을 커밋하며(`await self.session.commit()`), 이미 커밋한 내용은 그대로 유지됩니다.

lifespan도 애플리케이션 전체를 대상으로 같은 방식으로 동작합니다. `yield` 앞의 코드는 애플리케이션이 시작될 때 실행되고, `yield` 뒤의 코드는 종료될 때 실행됩니다. `src/app/main.py`는 `app.include_router(database_lifespan)`으로 이 lifespan을 추가합니다.

데이터베이스의 URL은 `DATABASE_URL` 설정에서 가져오며, 기본값은 `sqlite+aiosqlite:///./app.db`입니다.

## 테이블 만들기

Alembic은 `alembic/versions/`에 있는 마이그레이션 스크립트로 테이블을 만들고 변경합니다. 첫 번째 스크립트는 `items` 테이블을 만듭니다.

```console
$ uv sync -q
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
```

나중에 모델을 변경하면, 그 변경 사항을 기록하는 방법은 README의 Alembic 섹션에 나와 있습니다. 명령은 `alembic revision --autogenerate -m "add orders"`입니다.

!!! warning "자동 생성된 리비전은 반드시 읽어 보세요"
    자동 생성된 리비전은 초안일 뿐입니다. Alembic은 일부 변경 사항을 잘못 추측하기 때문에(예를 들어 열 이름을 바꾸면 기존 열을 삭제하고 새 열을 추가하는 것으로 생성합니다), 실제 데이터에 적용하기 전에 반드시 읽어 보고 테스트하세요.

## 다시 시작해도 남아 있는 아이템

1. `uv run uvicorn src.app.main:app`으로 서버를 실행합니다.
2. 두 번째 터미널에서 아이템을 하나 만듭니다.

    ```console
    $ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Lamp", "price": 25.5}'
    {"id":1,"name":"Lamp","price":25.5,"in_stock":true}
    ```

3. Ctrl+C로 서버를 멈춥니다.
4. 서버를 다시 실행합니다.
5. 아이템 목록을 조회합니다. 램프는 그대로 남아 있으며, 데이터베이스가 응답하므로 `/ready`는 `ok`로 응답합니다.

    ```console
    $ curl -s http://127.0.0.1:8000/api/v1/items
    {"items":[{"id":1,"name":"Lamp","price":25.5,"in_stock":true}],"total":1,"limit":20,"offset":0}
    $ curl -s http://127.0.0.1:8000/ready
    {"status":"ok"}
    ```

## 사용자 리소스 옮기기

`fastkit addroute`는 도메인 프로젝트에서도 동작하며, 이때는 도메인 패키지를 만듭니다.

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

`users`에 테이블을 만들어 주려면 Note가 안내하는 items 파일들을 본떠서 작성합니다.

[테스트하기](test.md)에서 직접 작성한 테스트도 import 문만 바꾸면 그대로 옮길 수 있습니다. 이 프로젝트에서는 엔드포인트가 `get_user_service`에서 `UserService`를 받기 때문입니다.

아래 줄들을 바꿉니다. 파일의 나머지 부분은 그대로 두면 되고, 91개의 테스트가 모두 통과합니다.

```python title="tests/test_users_override.py"
from src.app.domains.users.repository import UserRepository
from src.app.domains.users.router import get_user_service
from src.app.domains.users.service import UserService
from src.app.main import app
# ...
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
```

## PostgreSQL로 전환하기

PostgreSQL은 데이터베이스 서버이므로 Docker 등을 이용해 서버를 실행해야 합니다.

그다음 PostgreSQL의 비동기 드라이버인 `asyncpg`를 설치하고, `DATABASE_URL`이 그 서버를 가리키도록 설정합니다.

```console
$ docker run -d --name shop-db -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=shop -e POSTGRES_DB=shop -p 5432:5432 postgres:16-alpine
0acce6b1c7b75671fb3d42ef3bd279825c9a256825131db2a0bc70b0206b3ba0
$ uv add asyncpg
...
 + asyncpg==0.32.0
```

`.env`에 `DATABASE_URL=postgresql+asyncpg://shop:shop@localhost:5432/shop` 줄을 추가합니다. 이 URL은 `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE` 형식을 따릅니다.

!!! note "SQLite의 행은 옮겨지지 않습니다"
    `alembic upgrade head`는 비어 있는 새 데이터베이스에 테이블을 만듭니다. SQLite 파일 `app.db`에 있던 행은 복사되지 않습니다.

테이블을 만들고, 서버를 다시 시작한 다음 아이템을 하나 만듭니다.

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

Python 코드는 한 줄도 바뀌지 않았습니다. 테스트는 여전히 메모리 SQLite 데이터베이스에서 실행되므로(프로젝트 루트의 `conftest.py`가 앱을 import하기 전에 이렇게 설정합니다), `uv run pytest`를 실행할 때 서버가 필요하지 않습니다.

작업이 끝나면 `docker rm -f -v shop-db`로 컨테이너와 그 데이터를 삭제합니다.

## FastAPI 문서

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [yield를 사용하는 의존성](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan 이벤트](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## 다음 단계

[프로덕션에 배포하기](deploy.md)에서는 로그인, 구조화된 로그, 컨테이너를 갖춘 `production` 레벨로 `shop`을 만듭니다.
