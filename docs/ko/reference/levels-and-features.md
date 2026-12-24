# 레벨과 기능

이 페이지에는 `fastkit init`이 만들 수 있는 것을 정리했습니다. 다루는 내용은 다음과 같습니다.

- 다섯 가지 레벨
- 기능 옵션과 그 사이의 규칙
- 패키지 관리자
- 예제 프로젝트

표의 내용은 명령줄과 웹 생성기가 함께 읽는 카탈로그에서 가져옵니다.

이 중에서 무엇을 고르면 되는지는 [레벨 고르기](../how-to/choose-a-level.md)와 [기능 커스터마이즈하기](../how-to/customise-features.md)에서 설명합니다.

## 레벨

<!-- fastkit:generated levels -->

| 레벨 | 설명 | 템플릿 | 데이터베이스 질문 | 먼저 읽을 파일 |
| --- | --- | --- | --- | --- |
| `hello` | main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다. | `fastapi-hello` | 아니요 | `main.py`를 위에서 아래로 읽어 보세요. 각 주석에는 해당 코드를 설명하는 FastAPI 튜토리얼 페이지의 링크가 있습니다. |
| `single-file` | 앱 전체를 모듈 하나에 담은 구조이며, 설정과 테스트도 함께 제공됩니다. | `fastapi-single-module`(프리셋 `single-module`) | 예(기본값: None) | `src/main.py`를 읽어 보세요. 설정, 앱, 라우트가 모듈 하나에 모여 있습니다. |
| `layered` | 라우트, CRUD, 스키마, 코어 설정이 계층별로 나뉘어 있습니다. | `fastapi-default`(프리셋 `classic-layered`) | 예(기본값: None) | `src/main.py`를 읽은 다음 `src/api/routes/items.py`, `src/crud/items.py`, `src/schemas/items.py`를 읽어 보세요. |
| `domain` | 도메인마다 라우터, 서비스, 리포지토리를 담은 패키지가 하나씩 있습니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: None) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`의 `router.py`, `service.py`, `repository.py`를 읽어 보세요. |
| `production` | 도메인형에 PostgreSQL, Alembic, JWT, CI, Docker를 더한 구성입니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: PostgreSQL) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`를 읽어 보세요. README.md에 선택한 기능이 하나씩 설명되어 있습니다. |

<!-- /fastkit:generated -->

`hello`는 `fastapi-hello`를 그대로 복사하며 기능 옵션을 받지 않습니다. 나머지 레벨은 각각 프리셋 하나를 지정하고, 그 프리셋이 프로젝트의 출발점이 되는 템플릿을 지정합니다.

`production`은 `domain-starter` 프리셋에 다음 기능을 미리 선택해 둔 구성입니다.

- PostgreSQL
- Alembic
- JWT
- Coverage
- 구조화된 로깅
- ruff
- GitHub Actions
- Docker
- docker-compose

이 선택은 기능 커스터마이즈 단계에서 바꾸거나 `--feature`로 바꿀 수 있습니다.

fastkit 1.x에서 저장한 설정 파일에 `minimal` 프리셋이 지정되어 있어도 그대로 불러올 수 있습니다. 이제 `minimal`은 `single-module`을 뜻합니다.

## 생성된 파일이 놓이는 위치

각 프리셋은 기능이 생성하는 모듈을 템플릿의 기존 코드 옆에 둡니다.

| 모듈 | `single-module` (`single-file`) | `classic-layered` (`layered`) | `domain-starter` (`domain`, `production`) |
| --- | --- | --- | --- |
| 설정 | `src/main.py`(생성된 모듈이 설정을 읽게 되면 `src/core/config.py`) | `src/core/config.py` | `src/app/core/config.py` |
| 데이터베이스 | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| 인증 | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| 준비 상태 프로브(데이터베이스나 Redis 캐시를 사용할 때) | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| 페이지네이션 | 기능을 선택한 경우 `src/core/pagination.py` | `src/core/pagination.py` | `src/app/core/pagination.py` |

생성된 모듈은 설정 모듈에서 설정값을 읽고, 설정 모듈은 `.env`를 불러옵니다.

`layered`, `domain`, `production` 레벨에서 PostgreSQL, MySQL, SQLite 중 하나를 선택하면 예제 `/items` API가 아이템을 그 데이터베이스에 저장합니다. MongoDB나 Redis를 선택하면 예제 API는 자체 저장소를 계속 사용하며, fastkit은 이 사실을 안내 메시지와 `README.md`에 적어 둡니다.

## 테스트 도구와 린트 도구

| 레벨 | 개발 의존성 | 도구 설정 |
| --- | --- | --- |
| `hello` | pytest, httpx | `pyproject.toml`의 `[tool.pytest.ini_options]` |
| `single-file` | pytest, pytest-cov, httpx, black, isort, mypy, ruff | `pyproject.toml`: pytest, coverage, black, isort, mypy, ruff |
| `layered`, `domain` | 위와 같음 | 위와 같고, `scripts/lint.sh`(black, isort, `mypy src`, `ruff check`)가 추가됨 |
| `production` | 위와 같고, aiosqlite, httpx2, pytest-asyncio가 추가됨 | 위와 같음 |

`hello`를 제외한 모든 레벨에서 `uv run pytest --cov`를 실행하면 커버리지를 보고합니다.

기능을 선택하면 fastkit은 프로젝트 루트에 `conftest.py`도 작성합니다. 이 파일은 테스트가 애플리케이션을 가져오기 전에 테스트 전용 설정을 지정합니다.

## 기능이 main.py에 연결되는 방식

모든 레벨은 템플릿의 `main.py`를 그대로 유지합니다. fastkit은 이 파일에 있는 두 주석 줄 위치에 각 기능을 추가합니다.

- `# fastkit:imports`: 생성된 모듈을 가져오는 import 줄이 이곳에 들어갑니다.
- `# fastkit:routes`: 기능마다 문장 하나가 이곳에 들어갑니다. 인증 라우트와 같은 비즈니스 라우터는 `settings.API_V1_PREFIX`(기본값 `/api/v1`) 아래에 마운트하고, 데이터베이스 lifespan 라우터와 `/ready` 프로브는 루트에 마운트합니다.

구조화된 로깅을 위한 `setup_logging(app)`처럼 미들웨어를 설정하는 코드는 CORS 블록 위에 들어갑니다. 그래서 CORS는 계속 가장 바깥쪽 미들웨어로 남습니다.

`fastkit --debug init`을 실행하면 fastkit이 추가한 항목을 나열하는 `Wired generated features into src/app/main.py: ...` 줄이 출력됩니다.

## fastkit이 변경하지 않는 부분

fastkit은 템플릿의 `main.py`를 변경할 때 두 주석 줄 위치에 import 줄과 문장 하나씩을 추가할 뿐입니다. 템플릿 코드나 템플릿의 lifespan은 다시 쓰지 않습니다. 시작이나 종료 시점에 작업이 필요한 기능은 그 작업을 자신의 라우터에 담아서 가져옵니다.

유일한 예외는 `single-file`입니다. 생성된 모듈이 설정을 필요로 하면 fastkit은 설정을 `src/main.py`에서 `src/core/config.py`로 옮기고 안내 메시지를 출력합니다. 그렇게 하지 않으면 그 모듈이 `src.main`을 가져와야 하기 때문입니다.

## 기능 {#features}

<!-- fastkit:generated features -->

### 데이터베이스

데이터베이스와 ORM을 선택합니다. 옵션은 `--database OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | asyncpg 기반 비동기 SQLAlchemy로 PostgreSQL을 사용합니다. | `asyncpg`, `sqlalchemy[asyncio]` |  | [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | aiomysql 기반 비동기 SQLAlchemy로 MySQL을 사용합니다. | `aiomysql[rsa]`, `sqlalchemy[asyncio]` |  | [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | PyMongo의 비동기 클라이언트로 MongoDB를 사용합니다. | `pymongo>=4.13` |  | [Lifespan 이벤트](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | Redis를 키-값 저장소로 사용합니다(redis-py asyncio 클라이언트). | `redis[hiredis]` |  | [Lifespan 이벤트](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | aiosqlite 기반 비동기 SQLAlchemy로 SQLite 파일을 사용하며, 서버가 필요 없습니다. | `sqlalchemy[asyncio]`, `aiosqlite` |  | [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### 인증

사용자 인증과 권한 부여를 선택합니다. 옵션은 `--feature authentication=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `JWT` | JWT를 사용하는 OAuth2 패스워드 플로우입니다(API에 권장). | `pyjwt[crypto]`, `pwdlib[argon2]`, `email-validator`, `python-multipart` |  | [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | authlib를 사용하는 OAuth2입니다. | `authlib`, `itsdangerous`, `httpx2` |  | [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | 완전한 사용자 관리 기능입니다(JWT, SQL 데이터베이스 전용). | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | 전통적인 세션 기반 인증입니다. | `itsdangerous`, `pwdlib[argon2]`, `email-validator` |  | [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/) |

### 백그라운드 작업

백그라운드 작업 처리를 선택합니다. 옵션은 `--feature async_tasks=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Celery` | Redis를 브로커로 쓰는 Celery 워커입니다. | `celery[redis]`, `redis[hiredis]` |  | [백그라운드 작업](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | Redis를 브로커로 쓰는 Dramatiq 워커입니다. | `dramatiq[redis]`, `redis[hiredis]` |  | [백그라운드 작업](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### 테스트

테스트 프레임워크와 도구를 선택합니다. 옵션은 `--feature testing=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Basic` | API 테스트를 위한 pytest와 httpx입니다. |  | `pytest`, `pytest-asyncio`, `httpx`, `httpx2` | [테스트](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | 기본 구성에 코드 커버리지를 더합니다. |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2` | [테스트](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | 커버리지에 픽스처용 faker와 factory-boy를 더합니다. |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2`, `faker`, `factory-boy` | [테스트](https://fastapi.tiangolo.com/tutorial/testing/) |

### 캐싱

응답과 데이터 캐싱을 선택합니다. 옵션은 `--feature caching=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Redis` | Redis에 응답을 캐싱합니다(fastapi-cache2). | `redis[hiredis]`, `fastapi-cache2`, `jinja2` |  | [문서](https://github.com/long2ice/fastapi-cache) |

### 모니터링

애플리케이션 모니터링과 로깅을 선택합니다. 옵션은 `--feature monitoring=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Loguru` | Loguru로 로깅을 강화합니다. | `loguru` |  | [문서](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | 분산 추적과 메트릭을 제공합니다. | `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-exporter-otlp-proto-http` |  | [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Prometheus 메트릭 계측을 제공합니다. | `prometheus-client`, `prometheus-fastapi-instrumentator` |  | [문서](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### 유틸리티

추가 유틸리티와 미들웨어를 선택합니다. 옵션은 `--feature utilities=OPTION`으로 지정하며, 여러 옵션은 쉼표로 구분합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `CORS` | 모든 프로젝트에 기본으로 들어 있습니다. |  |  | [CORS](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | 클라이언트별 API 요청 횟수를 제한합니다(limits). | `limits>=3.4` |  | [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | 모든 프로젝트에 기본으로 들어 있습니다. |  |  | [쿼리 매개변수](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | WebSocket 엔드포인트 예제입니다(websockets). | `websockets` |  | [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/) |

### 마이그레이션

데이터베이스 스키마 마이그레이션을 선택합니다. 옵션은 `--feature migrations=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Alembic` | alembic.ini, 비동기 alembic/env.py, scripts/migrate.sh를 만듭니다. | `alembic` |  | [문서](https://alembic.sqlalchemy.org/en/latest/) |

### 개발자 도구

개발자 도구와 CI 설정을 선택합니다. 옵션은 `--feature tooling=OPTION`으로 지정하며, 여러 옵션은 쉼표로 구분합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `ruff` | pyproject.toml에 ruff와 ruff-format 설정을 추가합니다(black과 isort를 대체). |  | `ruff` | [문서](https://docs.astral.sh/ruff/) |
| `pre-commit` | .pre-commit-config.yaml을 만듭니다. |  | `pre-commit` | [문서](https://pre-commit.com/) |
| `github-actions` | .github/workflows/test.yml을 만듭니다(Python 3.12). |  |  | [문서](https://docs.github.com/en/actions) |
| `devcontainer` | .devcontainer/devcontainer.json을 만듭니다. |  |  | [문서](https://containers.dev/) |
| `makefile` | install/test/lint/format/run 명령을 담은 Makefile을 만듭니다. |  |  | [문서](https://www.gnu.org/software/make/manual/make.html) |

### 로깅

애플리케이션 로그 형식을 선택합니다. 옵션은 `--feature logging=OPTION`으로 지정합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `structured` | JSON 로그와 X-Request-ID 상관관계 미들웨어를 제공합니다(표준 라이브러리만 사용). |  |  | [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/) |

### 배포

컨테이너 배포 파일을 선택합니다. 옵션은 `--feature deployment=OPTION`으로 지정하며, 여러 옵션은 쉼표로 구분합니다.

| 옵션 | 요약 | 런타임 패키지 | 개발 패키지 | 더 알아보기 |
| --- | --- | --- | --- | --- |
| `Docker` | Dockerfile을 만듭니다. |  |  | [컨테이너 환경의 FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | docker-compose.yml을 만듭니다(Docker 포함). |  |  | [컨테이너 환경의 FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## 규칙

<!-- fastkit:generated rules -->

- 인증 `FastAPI-Users` 옵션을 사용하려면 데이터베이스 `PostgreSQL`, `MySQL` 또는 `SQLite` 옵션이 필요합니다.
- 배포 `docker-compose` 옵션을 선택하면 배포 `Docker` 옵션도 함께 선택됩니다.
- 데이터베이스 `PostgreSQL` 또는 `MySQL` 옵션을 선택하면 `aiosqlite`(개발용) 패키지가 추가됩니다.
- 캐싱 `Redis` 및 백그라운드 작업 `Celery` 또는 `Dramatiq` 옵션을 선택한 경우: 캐싱과 작업 큐에서 Redis를 함께 사용합니다(공유 의존성).

<!-- /fastkit:generated -->

## 패키지 관리자

<!-- fastkit:generated package-managers -->

| 패키지 관리자 | 의존성 파일 | 설명 |
| --- | --- | --- |
| `pip` | `requirements.txt` | Python 표준 패키지 관리자입니다. |
| `uv` | `pyproject.toml` | 빠른 Python 패키지 관리자입니다. |
| `pdm` | `pyproject.toml` | 최신 방식의 Python 의존성 관리 도구입니다. |
| `poetry` | `pyproject.toml` | Python 의존성 관리와 패키징을 함께 지원하는 도구입니다. |

<!-- /fastkit:generated -->

## 예제 프로젝트

<!-- fastkit:generated examples -->

| 템플릿 | 설명 | 먼저 읽을 파일 |
| --- | --- | --- |
| `fastapi-custom-response` | 커스텀 응답 시스템을 갖춘 비동기 아이템 관리 API입니다. | `src/main.py`를 읽은 다음 `src/helper/responses.py`와 `src/api/routes/items.py`를 읽으면 응답 envelope의 구조를 볼 수 있습니다. |
| `fastapi-auth-jwt` | JWT 인증을 갖춘 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/domains/auth/`와 `src/app/core/security.py`를 읽어 보세요. |
| `fastapi-sqlmodel` | SQLModel을 사용하는 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`와 `src/app/db/session.py`를 읽어 보세요. PostgreSQL이나 MySQL로 바꾸는 방법은 README에 설명되어 있습니다. |
| `fastapi-mcp` | MCP를 사용하는 FastAPI 프로젝트입니다. | `src/main.py`를 읽은 다음 `src/mcp_server/router.py`와 `src/auth/`를 읽어 보세요. |
| `fastapi-llm-agent` | LLM 에이전트를 사용하는 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/api/chat.py`와 `src/app/llm/agent.py`를 읽어 보세요. |
| `fastapi-report-worker` | SQLite를 사용하는 FastAPI 보고서 워커입니다. | `src/main.py`를 읽은 다음 `src/worker.py`를 읽어 보세요. |

<!-- /fastkit:generated -->

## FastAPI 개념 {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [첫걸음](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [경로 매개변수](https://fastapi.tiangolo.com/tutorial/path-params/)
- [쿼리 매개변수](https://fastapi.tiangolo.com/tutorial/query-params/)
- [요청 본문](https://fastapi.tiangolo.com/tutorial/body/)
- [응답 모델](https://fastapi.tiangolo.com/tutorial/response-model/)
- [응답 상태 코드](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [오류 처리](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [의존성](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [yield를 사용하는 의존성](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [여러 파일로 구성하는 대규모 애플리케이션](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [설정과 환경 변수](https://fastapi.tiangolo.com/advanced/settings/)
- [Lifespan 이벤트](https://fastapi.tiangolo.com/advanced/events/)
- [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/)
- [테스트](https://fastapi.tiangolo.com/tutorial/testing/)
- [백그라운드 작업](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/)
- [컨테이너 환경의 FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/)
- [동시성과 async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
