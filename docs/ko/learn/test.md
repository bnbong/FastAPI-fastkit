# 앱 테스트하기

이 페이지에서는 다음 작업을 해 봅니다:

- [확장하기](extend.md)에서 만든 계층형 `shop` 프로젝트의 테스트 실행하기
- 테스트가 어떻게 구성되어 있는지 읽기
- 테스트를 직접 하나 작성하기

이 페이지에서 배우는 내용은 다음과 같습니다:

- FastAPI의 `TestClient`가 서버 없이 애플리케이션을 호출하는 방법
- pytest 픽스처가 각 테스트를 준비하는 방법
- `app.dependency_overrides`로 의존성을 테스트용 버전으로 바꾸는 방법
- 검증과 오류 응답을 확인하는 방법

또한 fastkit이 기본으로 제공하는 테스트와, Coverage 테스트 옵션으로 이 테스트들의 커버리지를 측정하는 방법도 살펴봅니다.

## 테스트 실행하기

fastkit의 모든 레벨에는 테스트가 함께 제공되며, `fastkit addroute`도 리소스를 추가할 때마다 그 리소스의 테스트를 작성합니다.

`shop`에서 pytest로 테스트를 실행합니다.

```console
$ uv run pytest -q
...
tests/test_config.py ......................................              [ 41%]
tests/test_item_store.py .....                                           [ 47%]
tests/test_items.py .........................                            [ 74%]
tests/test_main.py ......                                                [ 81%]
tests/test_users.py .................                                    [100%]

============================= 91 passed in 10.42s ==============================
```

pytest는 `tests/` 아래에 있는 모든 `test_*.py` 파일을 수집하고, 이름이 `test_`로 시작하는 함수를 하나씩 실행합니다. 점 하나는 통과한 테스트 하나를 뜻합니다.

각 테스트 파일은 다음과 같습니다:

- `test_config.py`는 설정 규칙(예를 들어 개발 환경이 아닐 때 수행하는 `SECRET_KEY` 검사)을 확인합니다.
- `test_item_store.py`는 파일 기반 아이템 저장소를 확인합니다.
- `test_items.py`와 `test_main.py`는 HTTP 엔드포인트를 확인합니다.
- `test_users.py`는 `fastkit addroute users`가 작성한 파일입니다.

## 테스트 클라이언트의 구성

`TestClient`는 uvicorn을 실행하지 않고 애플리케이션 객체에 요청을 직접 보냅니다. `client.get(...)`이나 `client.post(..., json=...)`을 호출하면 `status_code`, `headers`, `json()`을 가진 응답을 받습니다.

pytest 픽스처는 `@pytest.fixture`가 붙은 함수입니다. 테스트 함수가 픽스처의 이름을 인자로 받으면 그 픽스처가 만든 값이 전달됩니다. 픽스처가 `yield`를 사용하면 `yield` 뒤의 코드는 테스트가 끝난 다음에 실행됩니다.

`tests/conftest.py`에는 모든 테스트 파일이 공유하는 픽스처가 들어 있습니다.

```python title="tests/conftest.py"
@pytest.fixture
def store(tmp_path: Path) -> ItemStore:
    """Item store on a temporary file, so tests never touch src/mocks."""
    path = tmp_path / "items.json"
    path.write_text(json.dumps(SEED_ITEMS), encoding="utf-8")
    return ItemStore(path)


@pytest.fixture
def client(store: ItemStore) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_item_store] = lambda: store
    # TestClient sends requests straight to the app, without starting a server.
    # https://fastapi.tiangolo.com/tutorial/testing/
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

엔드포인트는 `get_item_store` 의존성에서 아이템 저장소를 받습니다([확장하기](extend.md) 참고). `app.dependency_overrides`는 애플리케이션에 있는 딕셔너리로, 키는 의존성 함수이고 값은 FastAPI가 그 대신 호출할 함수입니다.

여기서는 테스트가 보내는 모든 요청이 초기 아이템 두 개가 들어 있는 임시 파일 기반 저장소를 받으므로, 테스트가 `src/mocks/mock_items.json`을 변경하는 일은 없습니다. `tmp_path`는 pytest에 내장된 픽스처로, 테스트마다 새 임시 디렉터리를 제공합니다.

테스트가 끝나면 `clear()`가 오버라이드를 제거합니다. 이 기법은 FastAPI 가이드의 [오버라이드로 의존성 테스트하기](https://fastapi.tiangolo.com/advanced/testing-dependencies/)에서 자세히 설명합니다.

## 테스트 하나 읽어 보기

테스트는 요청 하나를 보내고 `assert`로 응답을 확인합니다. `tests/test_items.py`에 있는 다음 테스트는 존재하지 않는 ID에 대한 404 응답을 확인합니다.

```python title="tests/test_items.py"
def test_get_item_not_found(client: TestClient) -> None:
    response = client.get(f"{ITEMS_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
```

`ITEMS_URL`은 `conftest.py`에서 설정 값으로 만든 `/api/v1/items`입니다.

다른 테스트도 같은 패턴을 따릅니다:

- `test_create_item_returns_201_and_location`은 201 상태 코드와, `Location` 헤더가 새 아이템을 가리키는지를 확인합니다.
- `test_create_item_validates_input`은 잘못된 본문(빈 이름, 음수 가격, 가격 누락)을 보내고 422 응답을 기대합니다. 본문이 `ItemCreate` 모델과 맞지 않으므로 FastAPI는 엔드포인트가 실행되기 전에 422로 응답합니다.

## 테스트 작성하기

`fastkit addroute`가 추가한 `users` 리소스는 레코드를 메모리의 `UserRepository`에 보관합니다. 엔드포인트는 `src/crud/users.py`에 있는 `get_user_repository` 의존성에서 이 리포지토리를 받으며, `src/api/deps.py`가 이 의존성을 `UserRepositoryDep`로 감쌉니다.

`tests/test_users_override.py`를 만듭니다. 이 파일의 픽스처는 사용자 한 명이 이미 들어 있는 리포지토리를 엔드포인트에 제공합니다.

```python title="tests/test_users_override.py"
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.crud.users import UserRepository, get_user_repository
from src.main import app

USERS_URL = app.url_path_for("list_users")


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = UserRepository()
    repository.add({"name": "Ada"})
    app.dependency_overrides[get_user_repository] = lambda: repository
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_lists_the_users_of_the_test_repository(client: TestClient) -> None:
    response = client.get(USERS_URL)

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": 1, "name": "Ada", "description": None}]


def test_rejects_an_empty_name(client: TestClient) -> None:
    response = client.post(USERS_URL, json={"name": ""})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
```

`app.url_path_for("list_users")`는 엔드포인트 함수 `list_users`의 경로를 찾아 주므로, 접두사가 바뀌어도 테스트는 계속 동작합니다.

두 번째 테스트는 422 응답의 본문을 읽습니다. `detail`은 오류의 목록이고, `loc`는 잘못된 값이 있던 위치(요청 본문의 `name` 필드)를 나타냅니다.

테스트를 다시 실행합니다. 새 테스트 두 개가 더해져 전체 테스트는 93개가 됩니다.

```console
$ uv run pytest -q
...
============================== 93 passed in 0.90s ==============================
```

## 커버리지 측정하기

커버리지는 테스트가 코드의 어떤 줄을 실행했는지 알려 줍니다.

`hello` 다음의 모든 레벨에는 `pytest-cov`가 포함되어 있으며, 측정할 대상은 `pyproject.toml`에 설정되어 있습니다(`[tool.coverage.run]`, `source = ["src"]`). `shop`에서 다음 명령을 실행합니다.

```console
$ uv run pytest --cov
...
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
...
src/api/deps.py                  8      1    88%   14
...
src/main.py                     11      1    91%   24
...
----------------------------------------------------------
TOTAL                          350      4    99%
============================== 93 passed in 1.25s ==============================
```

`Miss`는 어떤 테스트도 실행하지 않은 줄의 개수이고, `Missing`은 그 줄의 번호입니다.

`src/api/deps.py`의 14번째 줄은 `get_item_store`의 본문인데, 테스트에서는 이 함수를 항상 오버라이드로 바꿔 끼우기 때문에 실행되지 않습니다.

## FastAPI 문서

<!-- fastkit:generated concepts testing -->

- [테스트](https://fastapi.tiangolo.com/tutorial/testing/)

<!-- /fastkit:generated -->

## 다음 단계

[도메인 구조와 데이터베이스로 옮기기](migrate.md)에서는 `shop`을 `domain` 레벨로 옮깁니다. 이 레벨에서는 아이템이 SQL 데이터베이스에 저장됩니다.
