# 생성된 프로젝트

이 페이지에서는 `fastkit init`이 만드는 모든 프로젝트에 공통된 부분을 설명합니다. 다루는 내용은 다음과 같습니다.

- 프로젝트가 제공하는 HTTP API
- 설정
- 의존성 파일
- 다른 `fastkit` 명령이 읽는 메타데이터 블록
- fastkit이 코드에 남기는 주석

레벨마다 파일을 어디에 두는지는 [레벨과 기능](levels-and-features.md) 페이지에 정리되어 있습니다.

## HTTP API {#http-api}

`layered`, `domain`, `production` 레벨은 같은 예제 API를 제공하며, `fastkit addroute`로 추가하는 리소스도 모두 같은 규칙을 따릅니다. 다음은 `domain` 프로젝트의 라우트입니다.

| 메서드와 경로 | 성공 | 오류 |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200, 아이템 한 페이지 | 422 |
| `POST /api/v1/items` | 201, `Location` 헤더 포함 | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404, 422 |
| `DELETE /api/v1/items/{item_id}` | 204, 빈 본문 | 404, 422 |

이 표에 적용되는 규칙은 다음과 같습니다.

- 비즈니스 라우트는 `API_V1_PREFIX` 설정(기본값 `/api/v1`) 아래에 있습니다. 경로 끝에는 슬래시를 붙이지 않습니다.
- `GET /health`는 루트에 있으며, 인증을 요구하지 않고 데이터베이스에도 접근하지 않은 채 응답합니다.
- 데이터베이스나 Redis 캐시를 사용하면 루트에 `GET /ready`가 추가됩니다. 이 엔드포인트는 200 `{"status": "ok"}`로 응답하고, 검사가 실패하거나 2초보다 오래 걸리면 503 `{"status": "unavailable"}`로 응답합니다.
- 목록 엔드포인트는 `limit`(1에서 100까지, 기본값 20)과 `offset`(0 이상)을 받고 `{"items": [...], "total": 0, "limit": 20, "offset": 0}`을 반환합니다. 범위를 벗어난 값은 범위 안으로 조정하지 않고 422 응답을 반환합니다.
- `POST`는 201로 응답하며, 새 아이템의 전체 URL을 담은 `Location` 헤더를 함께 보냅니다.
- `PUT`은 아이템을 통째로 교체하며 `POST`와 같은 본문을 받습니다. `PATCH`는 보낸 필드만 변경합니다.
- `DELETE`는 빈 본문과 함께 204로 응답합니다.
- 아이템이 없으면 `{"detail": "Item not found"}`와 함께 404로 응답합니다. 모든 401 응답에는 `WWW-Authenticate` 헤더가 들어 있습니다.
- 요청 본문과 응답 본문에는 `ItemCreate`(`POST`, `PUT`), `ItemUpdate`(`PATCH`), `ItemRead`(응답) 스키마를 사용합니다. 목록 응답의 형식은 `Page[ItemRead]`입니다.

아이템의 필드는 레벨마다 다릅니다. `layered`의 아이템에는 `name`, `description`, `price`, `category`가 있고, `domain`과 `production`의 아이템에는 `name`, `price`, `in_stock`이 있습니다.

`production`에는 다음 엔드포인트가 추가됩니다.

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/token`(폼 인코딩)
- `GET /api/v1/users/me`
- `GET /api/v1/users/{user_id}`

두 레벨은 이보다 규모가 작습니다. `hello`는 `main.py` 하나에서 `GET /`, `POST /items`(201, `Location` 헤더 없음), `GET /items/{item_id}`(아이템이 없으면 404)를 제공하며, 접두사와 `/health`가 없습니다. `single-file`은 라우트를 추가하기 전까지 `GET /`와 `GET /health`만 제공합니다.

## 설정

`hello`를 제외한 모든 레벨에는 pydantic-settings로 만든 설정 모듈이 하나 있습니다. 이 모듈의 위치는 레벨마다 다음과 같습니다.

- `single-file`에서는 `src/main.py` 또는 `src/core/config.py`
- `layered`에서는 `src/core/config.py`
- `domain`과 `production`에서는 `src/app/core/config.py`

설정 모듈은 환경 변수를 먼저 읽은 다음 `.env`를 읽습니다.

- `.env.example`은 공유해도 되는 사본이며, 설정마다 자리 표시자 값과 주석이 들어 있습니다.
- `.env`는 fastkit이 `.env.example`을 바탕으로 만들며, 이때 고유한 `SECRET_KEY`를 넣습니다. `.gitignore`는 `.env`와 `.env.*`를 git 추적 대상에서 제외하고, `.env.example`은 추적하도록 둡니다.
- `ENVIRONMENT`의 값은 `development`, `staging`, `production` 중 하나입니다(기본값 `development`).
- `ENVIRONMENT=staging`이나 `production`에서는 `SECRET_KEY`를 명시적으로 지정하지 않았거나, `changethis` 같은 공개된 예시 값을 사용했거나, 길이가 32바이트보다 짧으면 애플리케이션이 시작을 거부합니다. `development`에서는 예시 값을 사용해도 경고만 출력합니다.
- `BACKEND_CORS_ORIGINS`에는 API를 호출할 수 있는 브라우저 출처를 쉼표로 구분하거나 JSON 목록 형식으로 나열합니다. 출처를 하나도 지정하지 않으면 CORS 미들웨어를 설치하지 않으며, `*`를 지정하면 자격 증명(credentials)을 허용하지 않습니다.

다음은 `domain` 프로젝트에서 짧은 키를 지정했을 때 시작을 거부하는 모습입니다.

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## 의존성 파일

모든 프로젝트는 의존성을 두 가지 형식으로 갖추고 있어서 어떤 패키지 관리자로도 사용할 수 있습니다.

- `pyproject.toml`: `[project].dependencies`에는 런타임 패키지가 들어 있고, `dev` 의존성 그룹(`[dependency-groups]`)에는 테스트 도구와 린트 도구가 들어 있습니다. `layered`, `domain`, `production`에서는 같은 도구가 `[project.optional-dependencies] dev`에도 나열됩니다.
- `requirements.txt`에는 런타임 패키지만 들어 있으며, `Dockerfile`은 이 파일로 패키지를 설치합니다. `requirements-dev.txt`는 `-r requirements.txt`로 시작하고 그 뒤에 도구를 추가합니다.

`uv sync`, `pdm install`, `poetry install`은 `pyproject.toml`을 읽습니다. pip를 사용한다면 `pip install -r requirements-dev.txt`를 실행합니다. 프로젝트의 `README.md`에는 선택한 패키지 관리자에 맞는 명령이 나와 있습니다.

## 테스트 설정과 도구 설정

모든 도구 설정은 `pyproject.toml`에 들어 있으며, `pytest.ini`나 `setup.cfg`는 없습니다. 모든 레벨에서 `[tool.pytest.ini_options]`가 pytest를 구성합니다.

`single-file`부터는 다음 설정도 들어 있습니다.

- `[tool.coverage.run]`과 `[tool.coverage.report]`는 `pytest --cov`가 `src/`의 코드를 측정하고 테스트가 한 번도 실행하지 않은 줄을 나열하게 합니다.
- `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`는 린트 도구를 구성합니다.

다음은 `layered` 프로젝트에서 실행한 결과입니다.

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

SQL 데이터베이스를 사용하면 `[tool.coverage.run]`에 `concurrency = ["greenlet", "thread"]`도 설정됩니다. 그래서 coverage는 await한 쿼리 뒤에 실행되는 줄도 셉니다.

## `[tool.fastapi-fastkit]` 블록 {#the-fastapi-fastkit-block}

`pyproject.toml`은 프로젝트를 어떻게 만들었는지 기록한 블록으로 끝납니다. 다음 블록은 `production` 프로젝트에서 가져온 것입니다.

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

| 키 | 의미 |
| --- | --- |
| `managed` | 폴더가 fastkit 프로젝트임을 표시합니다. `fastkit addroute`, `fastkit doctor`, `fastkit deleteproject`가 이 키를 확인합니다. |
| `version` | 프로젝트를 만든 fastkit의 버전입니다. |
| `template` | 프로젝트의 출발점이 된 템플릿입니다. |
| `preset` | 레벨의 프리셋입니다. `hello`에는 이 키가 없습니다. |
| `package_manager` | 프로젝트에서 사용하도록 설정된 패키지 관리자입니다. `.venv`가 없을 때 `fastkit runserver`가 출력하는 명령에 이 값이 쓰입니다. |
| `app_module` | `fastkit runserver`가 실행하는 애플리케이션입니다(`hello`에서는 `main:app`, `single-file`과 `layered`에서는 `src.main:app`). |
| `features` | 선택한 옵션을 `axis:option` 형식으로 나열합니다. 기능을 하나도 선택하지 않았으면 비어 있습니다. |

`[project]`의 `description`도 `[FastAPI-fastkit templated]`로 시작합니다.

`pyproject.toml`을 편집할 때 이 블록을 지우지 마세요. 블록이 없으면 `fastkit doctor`를 실행할 때 `--force`가 필요하고, 블록을 사용하는 검사는 건너뜁니다.

## README.md의 다음 단계

생성된 `README.md`에는 `fastkit init`이 마지막에 출력하는 다음 단계(Next steps)가 들어 있습니다. 이 단계는 프로젝트를 새로 클론한 상황을 기준으로 작성되어 있으므로 다음과 같은 특징이 있습니다.

- `cd` 단계가 없습니다.
- 가상 환경을 만드는 단계가 있습니다.
- 서버를 시작할 때 uvicorn을 사용합니다.

이 단계는 두 주석 줄 사이에 들어 있습니다.

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

기능을 선택하면 이 블록에 "Selected features" 섹션도 들어갑니다. 이 섹션에는 옵션마다 제목이 하나씩 있으며(예: `### Database: PostgreSQL`), 각 제목 아래에는 다음 내용이 나옵니다.

- 옵션이 추가하는 내용
- 관련 파일
- 설정
- 문서 링크

두 주석 줄 바깥에 있는 텍스트는 자유롭게 편집해도 됩니다. fastkit이 README를 다시 작성할 때는 두 주석 줄 사이의 내용만 교체합니다.

## 개념 주석

레벨로 만든 프로젝트에서는 템플릿의 코드와 기능이 추가한 코드에 두 줄짜리 주석이 들어 있으며, 이 주석은 각 FastAPI 구성 요소가 처음 나오는 위치에서 그 요소를 설명합니다. 첫 줄은 설명 문장 하나이고, 둘째 줄은 그 요소를 다루는 FastAPI 문서 페이지의 주소입니다.

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

예제 템플릿에는 이런 주석이 없으며, 각 예제가 보여 주는 개념은 실전 가이드의 예제 프로젝트로 시작하기 페이지에 정리되어 있습니다.

한 프로젝트에는 개념마다 주석이 최대 하나만 들어가며, 주소는 [FastAPI 개념](levels-and-features.md#fastapi-concepts) 목록에서 가져옵니다. `fastkit addroute`가 작성하는 코드에는 개념 주석이 없습니다.

## main.py의 주석 줄

템플릿은 `main.py`와, 리소스 라우터를 모으는 라우터 모듈(`layered`에서는 `src/api/api.py`, `domain`과 `production`에서는 `src/app/api/router.py`)에 두 위치를 표시해 둡니다.

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

`fastkit init`은 선택한 기능의 import와 라우터 등록 코드를 이 줄 위치에 추가하고, `fastkit addroute`는 새 리소스의 import와 라우터 등록 코드를 추가합니다.

이 파일을 편집할 때 두 줄을 그대로 남겨 두세요.

`single-file` 프로젝트의 `src/main.py`에는 설정을 감싸는 `# fastkit:settings-start`와 `# fastkit:settings-end`도 있습니다. 생성된 모듈이 설정을 필요로 하면 fastkit은 이 사이의 설정을 `src/core/config.py`로 옮깁니다.
