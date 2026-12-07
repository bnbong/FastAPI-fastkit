# 첫 FastAPI 앱 생성하기

이 페이지에서는 다음 작업을 해 봅니다:

- `fastkit init`으로 작은 FastAPI 애플리케이션 만들기
- `fastkit runserver`로 애플리케이션 실행하기
- 애플리케이션에 요청 보내기

그 과정에서 다음 요소를 차례로 접하게 됩니다:

- FastAPI 애플리케이션 객체
- 경로 작동(path operation)
- uvicorn 서버
- FastAPI가 자동으로 만들어 주는 대화형 API 문서

`hello` 레벨은 `main.py` 하나로 이루어진 `shop`이라는 프로젝트를 만듭니다. 이 프로젝트에는 다음 내용이 들어 있습니다:

- 엔드포인트 3개
- 메모리에 저장되는 아이템
- 엔드포인트마다 하나씩 작성된 테스트

배우기 과정의 나머지 페이지에서도 이 프로젝트를 계속 따라가므로 이름은 `shop`으로 유지하세요.

!!! note "준비할 것"
    fastkit([설치](../start/installation.md))이 필요하며, 이 페이지의 명령을 실행하려면 [uv](https://docs.astral.sh/uv/)도 필요합니다.

## 프로젝트 만들기
![fastkit init을 실행한 터미널: 프로젝트 이름 shop, Levels 표, Project summary, Next steps 패널](../img/2.0/generate-init-dialogue.svg)

1. 프로젝트를 만들 폴더에서 `fastkit init`을 실행합니다.
2. 프로젝트 이름을 물으면 `shop`을 입력합니다.
3. 이어서 다섯 가지 레벨을 나열한 표가 나타납니다. 모든 질문에서 Enter를 눌러 기본값을 그대로 사용합니다. 기본값을 따르면 다음과 같이 답하게 됩니다:
    - `hello` 레벨을 선택합니다.
    - 패키지 관리자와 프로젝트 세부 정보를 바꾸는 질문에는 `N`으로 답합니다.
    - 프로젝트 생성에 동의합니다.

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: shop
...

Select a level [1]:

Customise package manager and project details? [y/N]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
│ Level           │ hello: One main.py: 3 endpoints, in-memory data, tests.    │
│ Template        │ fastapi-hello                                              │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ (not set)                                                  │
│ Package manager │ uv                                                         │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
╭──────────────────────── Success ────────────────────────╮
│ ✨ Created 7 project files in the new folder 'shop'.    │
╰─────────────────────────────────────────────────────────╯
...
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd shop                                                                 │
│ 2. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 3. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 4. Add a resource by imitation: copy the `Item` models, `create_item`,       │
│    `read_item` and their tests, and rename them for `/users`.                │
│ 5. Read `main.py` from top to bottom: each comment links the FastAPI         │
│    tutorial page that explains it.                                           │
│ 6. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

Author 행의 값은 `git config`에서 가져옵니다(이 예시에서는 git에 작성자 이름이 설정되어 있지 않았습니다). fastkit은 `shop/.venv`에 가상 환경을 만들고 그 안에 패키지를 설치했습니다.

Next steps 패널은 앞으로 할 일을 정리한 목록입니다. 프로젝트의 `README.md`에는 프로젝트를 새로 클론했을 때 따라야 할 단계가 정리되어 있습니다.

`fastkit init --no-venv`로 실행하면 fastkit은 파일만 만듭니다. 이 경우에는 git에서 프로젝트를 클론했을 때와 마찬가지로 프로젝트 폴더에서 `uv sync`를 실행해 `.venv`를 나중에 만듭니다.

## fastkit이 만든 파일

```text
shop/.gitignore
shop/README.md
shop/main.py
shop/pyproject.toml
shop/requirements-dev.txt
shop/requirements.txt
shop/tests/test_main.py
shop/uv.lock
```

`main.py`에는 애플리케이션 전체가 들어 있고, `tests/test_main.py`가 이 애플리케이션을 테스트합니다.

`pyproject.toml`에는 프로젝트에 필요한 패키지가 나열되어 있습니다. 두 `requirements` 파일은 같은 패키지를 pip용으로 나열하고, `uv.lock`은 uv가 설치한 정확한 버전을 기록합니다.

## 실행하기

이 명령은 `shop` 폴더 안에서 실행합니다(`cd shop`).

```console
$ fastkit runserver
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

서버는 Ctrl+C를 누를 때까지 계속 실행됩니다. 또한 `main.py`를 수정해서 저장하면 서버가 스스로 다시 시작합니다.

fastkit 없이 같은 서버를 실행하려면 `uv run uvicorn main:app --reload`를 사용합니다.

## 요청 보내 보기
![shop 앱의 /docs에 열린 Swagger UI: GET /, POST /items, GET /items/{item_id}가 나열되어 있고 그 아래에 Schemas 섹션이 있는 화면](../img/2.0/generate-swagger-ui.png)

1. 브라우저에서 <http://127.0.0.1:8000/docs>를 엽니다. 이 페이지에는 엔드포인트 세 개가 나열되어 있습니다.
2. 엔드포인트 하나를 클릭합니다.
3. "Try it out"과 "Execute"를 차례로 누르면 실제 요청을 보내고 응답을 확인할 수 있습니다.

<http://127.0.0.1:8000/redoc>은 같은 API를 레퍼런스 형식의 페이지로 보여 줍니다.

두 번째 터미널에서 요청을 보낼 수도 있습니다.

```console
$ curl -s http://127.0.0.1:8000/
{"message":"Hello, World! Welcome to shop","docs":"/docs"}
$ curl -s "http://127.0.0.1:8000/?name=Ada"
{"message":"Hello, Ada! Welcome to shop","docs":"/docs"}
```

## 방금 일어난 일

FastAPI 코드는 애플리케이션 객체에서 시작합니다. 애플리케이션 객체는 API에 있는 모든 엔드포인트를 알고 있는 객체입니다.

`@app.get("/")` 같은 데코레이터가 붙은 함수를 *경로 작동*이라고 부릅니다. FastAPI는 해당 HTTP 메서드(GET)와 경로(`/`)로 들어온 요청에 대해 이 함수를 호출하고, 함수가 반환한 값을 JSON으로 변환합니다.

```python title="main.py"
# `app` is the application object that uvicorn serves.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(title="shop")
# ...
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

FastAPI는 직접 요청을 받지 않습니다. 서버 역할은 uvicorn이 맡습니다. uvicorn은 HTTP 연결을 받아들이고, Python 웹 서버와 애플리케이션 사이의 표준 인터페이스인 ASGI를 통해 각 요청을 `app`에 전달합니다.

`fastkit runserver`는 uvicorn을 `main:app`으로 실행하는데, 이 값은 "`main.py`에 있는 `app` 객체"를 뜻합니다.

FastAPI는 경로, 타입 힌트, 반환 타입을 바탕으로 API의 OpenAPI 명세를 작성합니다. 이 명세는 `/openapi.json`에서 제공되는 JSON 문서이며, 각 엔드포인트와 그 매개변수, 응답을 나열합니다.

`/docs`와 `/redoc`의 페이지는 이 문서를 바탕으로 만들어집니다. 따라서 이 페이지들에는 FastAPI가 코드에서 읽어 낼 수 있는 정보, 즉 직접 선언한 경로, 매개변수, 모델, 상태 코드가 표시됩니다.

`read_item`의 404처럼 함수 안에서 예외로 발생시키기만 한 응답은 따로 선언하지 않으면 목록에 나타나지 않습니다.

## FastAPI 문서

<!-- fastkit:generated concepts first-steps -->

- [첫걸음](https://fastapi.tiangolo.com/tutorial/first-steps/)

<!-- /fastkit:generated -->

## 다음 단계

[코드 이해하기](understand.md)에서는 `main.py`를 위에서 아래로 읽고, 실패하는 요청을 포함해 각 엔드포인트를 직접 호출해 봅니다.
