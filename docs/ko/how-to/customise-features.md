# 기능 커스터마이즈하기

`hello`를 제외한 모든 레벨에서 fastkit은 프로젝트에 다음 기능을 추가할 수 있습니다.

- 인증
- 백그라운드 작업
- 캐싱
- 모니터링
- 로깅
- 테스트
- 마이그레이션
- 유틸리티
- 개발자 도구
- 배포 파일

각 기능에는 해당 코드, 설정, 테스트가 함께 들어 있습니다. 기능은 대화형 질문에 답하거나 `--feature` 옵션을 지정해서 고릅니다.

## 기능 커스터마이즈 단계

레벨과 데이터베이스를 고르고 나면 `fastkit init`은 `Customise features?`라고 묻습니다. `y`로 답하면 기능 그룹마다 질문을 하나씩 하고, 이어서 패키지 관리자와 프로젝트 정보를 묻습니다. 대괄호 안에 표시된 기본값을 그대로 쓰려면 Enter 키를 누르세요.

아래 세션에서는 다음 항목을 선택합니다.

- `layered` 레벨
- SQLite
- JWT 인증
- Alembic 마이그레이션
- ruff

`--dry-run`을 붙이면 아무 파일도 쓰지 않고 결과만 보여 줍니다.

![fastkit init --no-venv --dry-run을 실행한 터미널: 1번 옵션(JWT)을 고른 Authentication Options 표와, Features 행이 들어 있는 Project summary 표가 보입니다](../img/2.0/customise-features-dialogue.svg)

```console
$ fastkit init --no-venv --dry-run

⚡ Create a FastAPI project

Project name: shop
...
Select a level [1]: 3
...
Select database [6]: 5

Customise features? [y/N]: y

🔐 Authentication Selection
Choose your authentication strategy

                             Authentication Options
┏━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name          ┃ Description                                         ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ JWT           │ OAuth2 password flow with JWT (recommended for      │
│        │               │ APIs)                                               │
│ 2      │ OAuth2        │ OAuth2 with authlib                                 │
│ 3      │ FastAPI-Users │ Complete user management (JWT; SQL databases only)  │
│ 4      │ Session-based │ Traditional session-based authentication            │
│ 5      │ None          │ No authentication                                   │
└────────┴───────────────┴─────────────────────────────────────────────────────┘

Select authentication method [5]: 1
...
Select migration tool [2]: 1
...
Your choice (or press Enter to skip): 1
...
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
```

테스트 질문의 기본 답은 Coverage입니다. 따라서 다른 테스트 옵션을 고르지 않는 한, 어떤 기능 조합을 선택하든 Coverage가 포함됩니다.

`hello` 레벨은 기능을 받지 않으므로, 이 레벨에서는 질문이 `Customise package manager and project details?`로 바뀝니다.

## 옵션으로 같은 선택하기

모든 답에는 대응하는 옵션이 있습니다. `--feature AXIS=VALUE`는 기능 하나를 선택하며, 여러 번 지정할 수 있습니다. 값을 여러 개 받는 그룹은 값을 쉼표로 구분합니다(`--feature tooling=ruff,pre-commit`).

옵션이 모든 질문에 답하면 `init`은 확인만 요청합니다.

아래 명령은 위 세션과 같은 선택을 합니다. `--dry-run`을 붙였으므로 추가될 파일과 패키지(여기서는 인증 패키지)도 나열하고, 아무 파일도 쓰지 않습니다.

```console
$ fastkit init --level layered --name shop --database SQLite --feature authentication=JWT --feature migrations=Alembic --feature tooling=ruff --dry-run
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
│   ├── auth/
...
Packages that would be installed (via uv):
...
├── pyjwt[crypto]
...
├── sqlalchemy[asyncio]
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

축 이름과 각 축에서 쓸 수 있는 값은 [레벨과 기능](../reference/levels-and-features.md#features)에 정리되어 있습니다.

`--extra-package`는 원하는 패키지를 추가하며, 여러 번 지정할 수 있습니다. `--package-manager`는 pip, uv, pdm, poetry 중 하나를 고릅니다. 이 옵션이 없으면 fastkit은 uv가 설치되어 있을 때 uv를, 그렇지 않을 때 pip을 사용합니다.

`-y`를 지정하면 옵션으로 답하지 않은 질문은 모두 기본값으로 처리합니다.

```console
$ fastkit init --level layered --name shop --database None --feature deployment=docker-compose --extra-package httpx --package-manager pdm --dry-run -y
...
│ Features        │ Testing: Coverage; Deployment: Docker, docker-compose      │
│ Extra packages  │ httpx                                                      │
...
│ Package manager │ pdm                                                        │
...
```

## 기능 사이의 규칙

일부 기능은 다른 기능에 의존합니다.

<!-- fastkit:generated rules -->

- 인증 `FastAPI-Users` 옵션을 사용하려면 데이터베이스 `PostgreSQL`, `MySQL` 또는 `SQLite` 옵션이 필요합니다.
- 배포 `docker-compose` 옵션을 선택하면 배포 `Docker` 옵션도 함께 선택됩니다.
- 데이터베이스 `PostgreSQL` 또는 `MySQL` 옵션을 선택하면 `aiosqlite`(개발용) 패키지가 추가됩니다.
- 캐싱 `Redis` 및 백그라운드 작업 `Celery` 또는 `Dramatiq` 옵션을 선택한 경우: 캐싱과 작업 큐에서 Redis를 함께 사용합니다(공유 의존성).

<!-- /fastkit:generated -->

fastkit은 파일을 쓰기 전에 이 규칙을 먼저 검사합니다. 규칙을 어기는 조합은 거부되고, 종료 상태 1로 끝납니다.

```console
$ fastkit init --level layered --name shop --database MongoDB --feature authentication=FastAPI-Users --dry-run
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Authentication 'FastAPI-Users' needs a SQL database (PostgreSQL,      │
│ MySQL, SQLite), but database 'MongoDB' is selected. Choose one of those  │
│ databases, or the 'JWT' option, which works with every database.         │
╰──────────────────────────────────────────────────────────────────────────╯
```

## 기능 목록 보기

`fastkit list-features`는 기능 그룹마다 표를 하나씩 출력하며, 각 옵션이 설치하는 패키지를 extras까지 포함해 보여 줍니다(`pyjwt[crypto]`). 마지막에는 모든 프로젝트에 이미 들어 있는 기능을 알려 줍니다.

![fastkit list-features를 실행한 터미널: Feature Catalog 패널과, 패키지 목록이 들어 있는 데이터베이스 표와 인증 표가 보입니다](../img/2.0/customise-features-list.svg)

```console
$ fastkit list-features
...
         Container deployment files
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option         ┃ Packages                 ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Docker         │ (No additional packages) │
│ docker-compose │ (No additional packages) │
└────────────────┴──────────────────────────┘

Built into every project: CORS, Pagination.
```

선택한 기능마다 생성된 `README.md`에 섹션이 하나씩 생깁니다. 이 섹션은 해당 기능의 파일과 설정을 알려 주고, 관련 FastAPI 문서로 연결되는 링크를 제공합니다.
