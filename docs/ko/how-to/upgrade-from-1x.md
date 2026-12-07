# fastkit 1.x에서 업그레이드하기

fastkit 2.0에서는 프로젝트를 만드는 방법과 템플릿이 생성하는 코드가 바뀌었습니다. 이미 만든 프로젝트는 계속 동작합니다.

이 페이지에서는 명령, 스크립트, 저장해 둔 설정 파일에서 바꿔야 할 부분을 정리합니다. 전체 변경 사항은 [변경 로그](../changelog.md)에서 확인할 수 있습니다.

## 기존 프로젝트

fastkit을 업그레이드해도 이전에 생성한 프로젝트는 바뀌지 않습니다. 제거된 템플릿으로 만든 프로젝트도 `addroute`, `doctor`, `runserver`와 함께 계속 사용할 수 있습니다.

각 프로젝트에서 `fastkit doctor`를 실행하면 2.0 템플릿에서 고쳐진 문제 중 그 프로젝트에 아직 남아 있는 문제와, 그중 fastkit이 대신 고칠 수 있는 문제를 확인할 수 있습니다. 자세한 내용은 [프로젝트 검사하고 고치기](doctor.md)를 참고하세요.

## `startdemo`는 `init --template`으로 바뀌었습니다

`fastkit startdemo`는 여전히 동작하며, 한 줄짜리 안내를 출력합니다. `-y`를 지정하면 프로젝트 이름만 묻습니다.

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

새 방식으로 바꾸려면 `fastkit init --template <name> --project-name <name>`을 사용하세요.

`init`은 작성자, 이메일, 설명을 묻지 않습니다. `--author`, `--author-email`, `--description`을 지정하거나, `git config user.name`과 `user.email`의 값으로 앞의 두 항목이 채워지게 하세요.

## 제거된 템플릿

`fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm`, `fastapi-empty`는 제거되었습니다.

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| 제거된 템플릿 | 대신 사용할 방법 |
|---|---|
| `fastapi-async-crud`, `fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel`(비동기, SQLite, PostgreSQL, MySQL 지원) 또는 `--database`를 지정한 레벨 |
| `fastapi-dockerized` | `fastkit init --template fastapi-default` 또는 `--feature deployment=Docker`를 지정한 레벨 |
| `fastapi-empty` | `fastkit init --level single-file` |

## 스택 질문이 없어졌습니다

`init`은 더 이상 `minimal`, `standard`, `full` 스택을 묻지 않습니다. 이 스택들은 코드 없이 패키지만 추가했지만, 레벨과 기능은 추가하는 대상에 맞는 코드를 생성합니다.

가장 가까운 대안은 `minimal` 대신 `--level single-file`을 쓰고, `standard`와 `full` 대신 `--database`와 함께 `--feature migrations=Alembic` 또는 `--feature async_tasks=Celery`를 지정한 레벨을 쓰는 것입니다. 각 레벨의 비교는 [레벨 또는 예제 고르기](choose-a-level.md)에서 볼 수 있습니다.

## 답을 파이프로 넘기는 스크립트

`init`은 더 이상 표준 입력에서 답을 읽지 않습니다. 터미널이 없으면 아무것도 묻지 않으며, `--project-name`이 반드시 필요합니다.

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

답 대신 옵션을 지정하거나 `--config`를 사용하세요([스크립트와 설정 파일로 프로젝트 만들기](scripts-and-config.md) 참고).

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive`는 여전히 받아들이지만 아무 효과가 없습니다.

fastkit 1.x에서 저장한 설정 파일도 계속 불러올 수 있지만, 결과 하나가 달라집니다. `minimal` 프리셋을 지정했거나 프리셋이 없는 파일은 이제 `single-file` 프로젝트(템플릿 `fastapi-single-module`)를 만듭니다. [fastkit 1.x에서 저장한 설정 파일](scripts-and-config.md#configurations-saved-by-fastkit-1x)을 참고하세요.

## 생성되는 코드의 변경 사항

아래 차이점은 fastkit 2.0으로 생성하는 프로젝트와 그 프로젝트에서 옮겨 오는 코드에 해당합니다. 1.x로 생성한 프로젝트는 그대로 유지됩니다.

`fastapi-hello`를 제외한 모든 템플릿, `init`이 옵션에 따라 생성하는 코드, `addroute`가 작성하는 코드는 모두 하나의 HTTP 규약을 따릅니다.

- 비즈니스 라우트는 `API_V1_PREFIX`(기본값 `/api/v1`) 아래에 두고, `GET /health`는 루트에 두며, 데이터베이스나 캐시가 있으면 `GET /ready`를 둡니다.
- 목록 엔드포인트는 `limit`과 `offset`을 받고 `{"items", "total", "limit", "offset"}`을 반환합니다.
- 리소스를 만드는 엔드포인트는 `Location` 헤더와 함께 201로 응답합니다. 삭제는 204로 응답하고, PUT은 리소스를 교체하며, PATCH는 보낸 필드만 수정합니다.
- 리소스가 없으면 404 `{"detail": "<Resource> not found"}`로 응답합니다.
- `hello`를 제외한 모든 프로젝트는 `.env`를 불러오는 설정 모듈 하나에서 설정을 읽습니다. `development` 이외의 환경에서는 `SECRET_KEY`가 없거나, 예시 값이거나, 너무 짧으면 시작을 거부합니다.

일부 변경 사항은 특정 템플릿이나 옵션에만 해당합니다.

- `fastapi-mcp`: `POST /api/v1/auth/login`이 제거되었고(`POST /api/v1/auth/token`을 사용하세요), `/auth/me`는 `GET /api/v1/users/me`로 바뀌었으며, `/mcp-routes/*`는 `GET /api/v1/mcp-server`로 대체되었습니다.
- `fastapi-auth-jwt`: 거부된 리프레시 토큰에 401 대신 400 `{"error": "invalid_grant"}`로 응답합니다.
- `fastapi-llm-agent`: 대화 id는 서버가 생성하며, 알 수 없는 `conversation_id`에는 404로 응답합니다.
- WebSocket 옵션: 연결 목록이 `/api/v1/ws/connections`에서 `/api/v1/connections`로 옮겨졌습니다.

나머지 변경 사항은 [변경 로그](../changelog.md)의 "Breaking changes" 섹션에 정리되어 있으며, 그 섹션의 업그레이드 안내에는 `fastapi-auth-jwt`와 `fastapi-sqlmodel` 프로젝트에 필요한 데이터베이스 마이그레이션이 나와 있습니다.

## Docker 이미지

2.0 Dockerfile로 빌드한 이미지는 `ENVIRONMENT=production`을 설정하며, `.env`를 포함하지 않습니다.

실행할 때 32바이트 이상인 `SECRET_KEY`를 포함한 설정을 넘기세요. 그렇지 않으면 앱이 시작을 거부합니다.

`production` 프로젝트에서 생성된 `Dockerfile`에 그 명령이 나와 있습니다.

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

생성된 `.env`는 `ENVIRONMENT=development`를 설정하므로 `-e ENVIRONMENT=production`이 필요합니다.
