# 레벨 또는 예제 고르기

`fastkit init`은 `main.py` 파일 하나짜리부터 프로덕션 구조까지, 다섯 가지 레벨 중 하나로 프로젝트를 만듭니다. 레벨 대신 `fastkit init --template`을 사용하면 다섯 가지 예제 프로젝트 중 하나를 복사합니다. 이 페이지는 레벨이나 예제 중 하나를 고르는 데 도움을 줍니다.

## 필요한 것에 따라 고르기

| 하고 싶은 일 | 실행할 명령 |
|---|---|
| 파일 하나로 FastAPI 배우기 | `fastkit init` (기본값인 `hello` 레벨) |
| 설정을 갖춘 작은 서비스나 프로토타입 작성하기 | `fastkit init --level single-file` |
| 라우트, CRUD, 스키마처럼 계층별로 코드 나누기 | `fastkit init --level layered` |
| 업무 영역별로 API 확장하기 | `fastkit init --level domain` |
| 데이터베이스, 계정, CI, Docker를 갖추고 배포하기 | `fastkit init --level production` |
| 오류를 포함한 모든 응답을 하나의 응답 envelope로 보기 | `fastkit init --template fastapi-custom-response` |
| 액세스 토큰과 리프레시 토큰을 쓰는 실제 계정 기능으로 시작하기 | `fastkit init --template fastapi-auth-jwt` |
| SQLModel과 Alembic을 기반으로 만들기 | `fastkit init --template fastapi-sqlmodel` |
| API를 MCP 도구로 AI 클라이언트에 공개하기 | `fastkit init --template fastapi-mcp` |
| 도구 호출 루프를 갖춘 Claude 채팅 응답을 스트리밍하기 | `fastkit init --template fastapi-llm-agent` |

각 레벨을 자세히 살펴보면 다음과 같습니다.

<!-- fastkit:generated levels -->

| 레벨 | 설명 | 템플릿 | 데이터베이스 질문 | 먼저 읽을 파일 |
| --- | --- | --- | --- | --- |
| `hello` | main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다. | `fastapi-hello` | 아니요 | `main.py`를 위에서 아래로 읽어 보세요. 각 주석에는 해당 코드를 설명하는 FastAPI 튜토리얼 페이지의 링크가 있습니다. |
| `single-file` | 앱 전체를 모듈 하나에 담은 구조이며, 설정과 테스트도 함께 제공됩니다. | `fastapi-single-module`(프리셋 `single-module`) | 예(기본값: None) | `src/main.py`를 읽어 보세요. 설정, 앱, 라우트가 모듈 하나에 모여 있습니다. |
| `layered` | 라우트, CRUD, 스키마, 코어 설정이 계층별로 나뉘어 있습니다. | `fastapi-default`(프리셋 `classic-layered`) | 예(기본값: None) | `src/main.py`를 읽은 다음 `src/api/routes/items.py`, `src/crud/items.py`, `src/schemas/items.py`를 읽어 보세요. |
| `domain` | 도메인마다 라우터, 서비스, 리포지토리를 담은 패키지가 하나씩 있습니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: None) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`의 `router.py`, `service.py`, `repository.py`를 읽어 보세요. |
| `production` | 도메인형에 PostgreSQL, Alembic, JWT, CI, Docker를 더한 구성입니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: PostgreSQL) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`를 읽어 보세요. README.md에 선택한 기능이 하나씩 설명되어 있습니다. |

<!-- /fastkit:generated -->

다섯 가지 예제는 [예제 프로젝트로 시작하기](example-projects.md)에서 설명합니다.

## 레벨과 `--template`의 차이

레벨은 시작 템플릿에 사용자가 고른 선택 사항을 더한 것입니다. `hello`를 제외한 모든 레벨에서 데이터베이스를 고를 수 있고, 기능 커스터마이즈 단계에서 기능을 고를 수 있습니다([기능 커스터마이즈하기](customise-features.md)). fastkit은 각 선택에 맞는 코드를 프로젝트에 작성합니다.

`--template`은 템플릿을 있는 그대로 복사합니다. 데이터베이스 옵션이나 기능 옵션은 받지 않습니다.

```console
$ fastkit init --template fastapi-default --level layered --project-name orders
╭────────────────── Error ───────────────────╮
│ ❌ Use --template or --level, not both.    │
╰────────────────────────────────────────────╯
$ fastkit init --template fastapi-default --feature authentication=JWT --project-name orders
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ --template copies the template as it is; --feature applies to levels. │
╰──────────────────────────────────────────────────────────────────────────╯
```

`fastkit list-templates`는 가장 단순한 템플릿부터 가장 복잡한 템플릿까지 모든 템플릿을 나열합니다. 처음 네 개는 레벨이 사용하는 템플릿입니다.

## 각 레벨이 추가하는 것

아래 목록은 다른 옵션 없이 `fastkit init --level <level> --no-venv -y`로 만든 프로젝트를 기준으로 작성했습니다.

- **`hello`**: `main.py`, `tests/test_main.py`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md`, `.gitignore`가 들어 있습니다. 설정 모듈과 시크릿은 없습니다.
- **`single-file`**: 앱이 `src/main.py`로 옮겨지고, 이 파일에 설정도 함께 들어 있습니다. `.env`(고유한 `SECRET_KEY` 포함)와 `.env.example`, `.gitattributes`, 그리고 `tests/conftest.py`와 `tests/test_config.py`가 추가됩니다. 이 레벨부터는 `pyproject.toml`에 pytest와 coverage 설정이 들어 있고, 개발 의존성에 pytest-cov와 ruff가 포함됩니다.
- **`layered`**: `src/` 아래에 계층마다 패키지가 하나씩 있습니다. `api/`(`api.py`, `deps.py`, `routes/items.py`), `core/`(`config.py`, `pagination.py`, `responses.py`), `crud/items.py`, `schemas/items.py`로 구성됩니다. 아이템 데이터는 `src/mocks/mock_items.json`에 저장됩니다. `scripts/`(`format.sh`, `lint.sh`, `run-server.sh`, `test.sh`)와 아이템 API 및 그 저장소에 대한 테스트가 추가됩니다.
- **`domain`**: 코드가 `src/app/`으로 옮겨집니다. 업무 영역마다 `src/app/domains/` 아래에 패키지가 하나씩 있으며, 예제인 `items/`에는 `router.py`, `service.py`, `repository.py`, `schemas.py`, `models.py`가 들어 있습니다. `src/app/api/health.py`는 `/health`를 제공하고, `src/app/db/memory.py`는 아이템을 메모리에 보관합니다.
- **`production`**: `domain` 구조에 PostgreSQL(`src/app/core/database.py`), Alembic(`alembic.ini`, `alembic/`, `scripts/migrate.sh`), JWT 계정 기능(`src/app/domains/auth/`), 준비 상태 프로브(`src/app/features/readiness.py`), 구조화된 로그(`src/app/logging_config.py`), `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.github/workflows/test.yml`이 더해집니다.

`hello` 이후 레벨의 프로젝트에 공통으로 들어 있는 내용은 [생성된 프로젝트](../reference/generated-projects.md)에서 설명합니다.

## 나중에 상위 레벨로 옮기기

fastkit은 프로젝트를 다른 레벨로 변환하지 않습니다. 더 많은 구조가 필요해지면 다음 레벨로 새 프로젝트를 만들고, 기존 코드를 그 프로젝트로 옮기세요.

모든 레벨의 Next steps 패널에 그 명령이 나와 있습니다. 예를 들어 `hello` 프로젝트에서는 다음과 같이 표시됩니다.

```console
...
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
...
```

[도메인 구조와 데이터베이스로 옮기기](../learn/migrate.md)에서 이렇게 옮기는 과정을 하나 따라가 봅니다.
