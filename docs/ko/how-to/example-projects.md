# 예제 프로젝트로 시작하기

fastkit은 다섯 가지 레벨 외에 여섯 가지 예제 프로젝트도 제공합니다. 각 예제는 동작하는 API와 테스트를 통해 주제 하나를 보여 줍니다.

`fastkit init --template <name>`은 예제를 있는 그대로 복사하며, 예제에는 기능을 추가할 수 없습니다.

아래 각 섹션에서는 다음 내용을 설명합니다.

- 예제가 보여 주는 내용
- 예제를 만드는 방법
- 예제가 제공하는 엔드포인트
- 실행에 필요한 준비

자세한 내용은 프로젝트의 `README.md`에서 다룹니다.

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

엔드포인트 목록은 각 프로젝트에서 `uv sync`를 실행한 직후 `uv run uvicorn`으로 서버를 띄우고 `/openapi.json`을 읽어서 만들었습니다.

모든 예제는 `GET /health` 요청에도 `{"status":"ok"}`로 응답하지만, 표에서는 이 엔드포인트를 생략했습니다.

## fastapi-custom-response {#fastapi-custom-response}

이 예제는 오류를 포함한 모든 JSON 응답을 하나의 응답 envelope로 감쌉니다. envelope에는 다음 필드가 들어 있습니다.

- `timestamp`
- `status`
- `code`
- `path`
- `message`

예외 핸들러가 `HTTPException`, 검증 오류, 처리되지 않은 예외를 모두 같은 envelope로 감쌉니다. 아이템 데이터는 JSON 파일(`src/mocks/mock_items.json`)에 저장되며, 비동기로 읽고 씁니다.

`uv sync` 외에는 따로 준비할 것이 없습니다.

표 아래의 요청은 envelope에 담긴 404 응답을 보여 줍니다.

```console
$ fastkit init --template fastapi-custom-response --project-name items_api
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace item |
| PATCH | `/api/v1/items/{item_id}` | Update item |
| DELETE | `/api/v1/items/{item_id}` | Delete item |

```console
$ curl -s http://127.0.0.1:8000/api/v1/items/999
{"timestamp":"2026-12-03T17:26:02.677Z","status":404,"code":"DATA-002","path":"/api/v1/items/999","message":"Item not found"}
```

<!-- fastkit:generated concepts handling-errors,response-model,async -->

- [오류 처리](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [응답 모델](https://fastapi.tiangolo.com/tutorial/response-model/)
- [동시성과 async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## fastapi-auth-jwt {#fastapi-auth-jwt}

이 예제는 액세스 토큰과 리프레시 토큰을 사용하는 계정 기능을 제공합니다. 주요 특징은 다음과 같습니다.

- 리프레시 토큰은 사용할 때마다 새 토큰으로 교체됩니다.
- 비밀번호는 Argon2id로 해시됩니다.
- 의존성이 역할과 스코프에 따라 라우트를 보호합니다.
- 사용자 정보는 SQLModel로 저장합니다.
- 로그인, 회원 가입, 토큰 갱신 엔드포인트에는 요청 횟수 제한이 걸려 있습니다.

```console
$ fastkit init --template fastapi-auth-jwt --project-name accounts
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| GET | `/ready` | Ready |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/refresh` | Refresh |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/logout-all` | Logout All |
| GET | `/api/v1/users/me` | Read Current User |
| PATCH | `/api/v1/users/me` | Update Current User |
| GET | `/api/v1/users/me/scopes` | Read Current User Scopes |
| GET | `/api/v1/users` | List Users |
| GET | `/api/v1/users/{user_id}` | Read User |

준비 사항: 처음 실행할 때는 준비할 것이 없습니다. 앱은 로컬 SQLite 파일을 사용하며(`.env`의 `DATABASE_URL=sqlite:///./app.db`), fastkit이 고유한 `SECRET_KEY`를 넣어 `.env`를 작성해 두었습니다.

Next steps 패널의 단계에는 처음 시작하기 전에 `uv run alembic upgrade head`를 실행하는 과정이 들어 있습니다.

README에서는 `DATABASE_URL`로 PostgreSQL로 옮기는 방법과, `FIRST_SUPERUSER_EMAIL`과 `FIRST_SUPERUSER_PASSWORD`로 슈퍼유저를 미리 만드는 방법을 설명합니다.

<!-- fastkit:generated concepts security-jwt,dependencies,sql-databases -->

- [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [의존성](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/)

<!-- /fastkit:generated -->

## fastapi-sqlmodel {#fastapi-sqlmodel}

이 예제는 비동기 엔진 위에서 동작하는 SQLModel, Alembic 마이그레이션, 제네릭 CRUD 베이스 클래스, 페이지네이션을 지원하는 목록 엔드포인트를 보여 줍니다. `DATABASE_URL` 하나로 SQLite, PostgreSQL, MySQL 중 하나를 선택하며, 테스트는 계속 SQLite에서 실행됩니다.

```console
$ fastkit init --template fastapi-sqlmodel --project-name notes
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| GET | `/ready` | Ready |
| GET | `/api/v1/items` | List Items |
| POST | `/api/v1/items` | Create Item |
| GET | `/api/v1/items/{item_id}` | Read Item |
| PUT | `/api/v1/items/{item_id}` | Replace Item |
| PATCH | `/api/v1/items/{item_id}` | Update Item |
| DELETE | `/api/v1/items/{item_id}` | Delete Item |

준비 사항: SQLite는 서버가 필요 없습니다.

스키마는 Alembic이 관리하므로(`.env`의 `CREATE_TABLES_ON_STARTUP=false`), `uv sync`를 실행한 뒤 처음 시작하기 전에 테이블을 만드세요.

```console
$ uv run alembic upgrade head
...
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create items table
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, store items.created_at with a time zone
```

PostgreSQL이나 MySQL을 사용하려면 README의 "Use PostgreSQL or MySQL" 섹션을 따르세요. 이 섹션은 다음 과정을 안내합니다.

1. 함께 제공되는 `docker-compose.yml`로 로컬 서버를 띄웁니다(`docker compose --profile postgres up -d --wait`).
2. 드라이버를 설치합니다(`uv sync --extra postgresql` 또는 `--extra mysql`).
3. `.env`에 `DATABASE_URL`을 설정합니다.

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL 데이터베이스](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [yield를 사용하는 의존성](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan 이벤트](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## fastapi-mcp {#fastapi-mcp}

이 예제는 아이템 엔드포인트가 MCP(Model Context Protocol) 도구로도 제공되는 FastAPI 앱입니다. 제공되는 도구는 다음과 같습니다.

- `list_items`
- `get_item`
- `create_item`
- `replace_item`
- `update_item`
- `delete_item`

사용자는 OAuth2 패스워드 플로우로 로그인합니다. 아이템 조회는 누구나 할 수 있지만, 아이템을 변경하려면 소유자의 토큰이 필요합니다.

```console
$ fastkit init --template fastapi-mcp --project-name mcp_api
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| GET | `/` | Root |
| POST | `/api/v1/auth/token` | Get an access token |
| GET | `/api/v1/users/me` | Get the current user |
| GET | `/api/v1/users` | List users (superusers only) |
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create an item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace an item |
| PATCH | `/api/v1/items/{item_id}` | Update some fields of an item |
| DELETE | `/api/v1/items/{item_id}` | Delete an item |
| GET | `/api/v1/mcp-server` | Describe the MCP server |

MCP 서버는 `/mcp`에 마운트되어 있으며, 인증 없이 공개되는 경우는 없습니다. 인증 정보 없이 요청하면 401로 응답합니다.

```console
$ curl -s http://127.0.0.1:8000/api/v1/mcp-server
{"enabled":true,"mount_path":"/mcp","title":"FastAPI MCP Server","description":"FastAPI endpoints exposed as MCP tools","tool_tags":["items"]}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp
401
```

준비 사항: 직접 사용자 저장소를 연결하기 전까지(`src/auth/users.py`의 `get_users_db()`) 사용자 저장소는 비어 있습니다.

로컬에서 실험할 때는 `.env`에 `ENABLE_DEMO_USERS=true`를 설정하면, 비밀번호가 공개된 데모 계정 세 개가 활성화됩니다(`development` 이외의 환경에서는 데모 계정 활성화가 거부됩니다).

MCP 엔드포인트는 사용자의 JWT를 받거나, `.env`의 `MCP_API_KEY`에 설정한 키를 받습니다. 두 방법 모두 README의 "MCP Authentication" 섹션에서 설명합니다.

<!-- fastkit:generated concepts security-jwt,dependencies -->

- [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [의존성](https://fastapi.tiangolo.com/tutorial/dependencies/)

<!-- /fastkit:generated -->

## fastapi-llm-agent {#fastapi-llm-agent}

이 예제는 서버 전송 이벤트(SSE)로 응답을 스트리밍하고, 함께 제공되는 도구 두 개(`calculator`, `current_time`)로 도구 호출 루프를 실행하는 Claude 채팅 에이전트입니다. 대화 내용은 교체할 수 있는 인터페이스를 거쳐 메모리에 보관됩니다.

테스트에서는 Anthropic 클라이언트를 미리 정해 둔 응답을 돌려주는 가짜 클라이언트로 바꾸므로, API 키나 네트워크 없이 테스트를 실행할 수 있습니다.

```console
$ fastkit init --template fastapi-llm-agent --project-name chat_agent
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| POST | `/api/v1/chat` | Chat |
| GET | `/api/v1/conversations/{conversation_id}` | Read Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |

준비 사항: 테스트를 실행하거나 엔드포인트를 확인할 때는 준비할 것이 없습니다. 앱은 API 키 없이도 시작되며, `uv run pytest`로 88개 테스트가 모두 통과합니다.

실제로 채팅하려면 Anthropic API 키가 필요합니다.

1. `.env`에 `ANTHROPIC_API_KEY`를 설정합니다(fastkit은 이 값을 비워 둡니다).
2. `bash scripts/chat.sh "What is 12 * 34?"`로 메시지를 보냅니다.

Anthropic 호환 게이트웨이를 대신 사용하려면 `LLM_BASE_URL`을 설정하고, 게이트웨이가 bearer 인증을 사용한다면 `LLM_AUTH_TOKEN`도 설정하세요.

<!-- fastkit:generated concepts async,settings -->

- [동시성과 async / await](https://fastapi.tiangolo.com/async/)
- [설정과 환경 변수](https://fastapi.tiangolo.com/advanced/settings/)

<!-- /fastkit:generated -->

## fastapi-report-worker {#fastapi-report-worker}

보고서를 승인하고 API를 중지한 다음 `uv run python -EBS -m src.worker work`를 실행하세요. API를 다시 시작해 결과를 확인하세요. `REPORT_DB`와 `REPORT_KEY`를 설정하는 방법은 프로젝트 README를 참고하세요. 테스트에서는 임시 SQLite 파일을 사용합니다.

```console
$ fastkit init --template fastapi-report-worker --project-name closing
```

| 메서드 | 경로 | 요약 |
|---|---|---|
| POST | `/api/v1/reports/{key}` | Approve Report |
| GET | `/api/v1/reports/{key}` | Read Report |
