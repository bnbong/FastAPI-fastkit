# 프로덕션에 배포하기

이 페이지에서는 다음 작업을 해 봅니다:

- `production` 레벨로 `shop` 만들기
- 컨테이너에서 실행하기
- 출시하기 전에 점검하기

이 페이지에서 배우는 내용은 다음과 같습니다:

- FastAPI가 환경별로 설정을 읽는 방법
- JWT 토큰을 사용하는 OAuth2 패스워드 플로우가 엔드포인트를 보호하는 방법
- 미들웨어가 하는 일(이 페이지에서는 요청 ID와 구조화된 로그)
- FastAPI가 `/health`와 `/ready` 프로브를 갖추고 컨테이너에서 실행되는 방식

또한 다음 요소도 살펴봅니다:

- fastkit의 `production` 번들
- Docker Compose 파일에 들어 있는 `migrate` 서비스
- `fastkit doctor`

## 프로젝트 만들기

`production` 레벨은 `domain` 레벨에 여러 기능을 묶어 더한 구성입니다. 이전 페이지와 마찬가지로 `shop`이 아직 없는 폴더에서 진행합니다.

```console
$ fastkit init --level production --name shop --no-venv -y
...
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff, github-actions; Logging: │
│                 │ structured; Deployment: Docker, docker-compose             │
...
$ cd shop
$ ls -A
.dockerignore		Dockerfile		pyproject.toml
.env			README.md		requirements-dev.txt
.env.example		alembic			requirements.txt
.gitattributes		alembic.ini		scripts
.github			conftest.py		src
.gitignore		docker-compose.yml	tests
```

`src/app/domains/`에는 `items` 도메인 옆에 `auth` 도메인이 있고, `src/app/logging_config.py`가 로그를 설정합니다. `README.md`의 "Selected features" 아래에 각 기능이 설명되어 있습니다.

## 설정과 시크릿

`src/app/core/config.py`는 환경 변수와 `.env`에서 설정을 읽습니다. 같은 이름이 양쪽에 있으면 환경 변수가 우선합니다.

fastkit은 고유한 키(`SECRET_KEY=...`)를 넣어 `.env`를 작성했고, Git은 `.env`를 무시합니다. 이 키는 아래에서 다룰 액세스 토큰에 서명하는 데 쓰이므로 반드시 비밀로 유지해야 합니다.

`ENVIRONMENT` 설정의 값은 `development`, `staging`, `production` 중 하나이며, 개발 환경이 아닐 때 키가 약하면 앱이 시작을 거부합니다.

```console
$ uv sync -q
$ env ENVIRONMENT=production SECRET_KEY=too-short uv run uvicorn src.app.main:app
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti...ECRET_KEY': 'too-short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## 컨테이너에서 실행하기

컨테이너 이미지에는 앱과 함께 Python과 앱이 사용하는 패키지가 들어 있으므로, Docker가 실행되는 곳이라면 어디서든 똑같이 동작합니다. 이미지의 구성은 `Dockerfile`에 정의되어 있습니다.

```dockerfile title="Dockerfile"
# The image starts from the official slim Python image and adds the app on top.
# https://fastapi.tiangolo.com/deployment/docker/
FROM python:3.12-slim
# ...
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# ...
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`docker-compose.yml`은 다음 서비스 세 개를 실행합니다:

- `postgres`(데이터베이스)
- `migrate`(`alembic upgrade head`를 한 번 실행한 뒤 종료합니다)
- `app`(데이터베이스가 정상 상태가 되고 마이그레이션이 성공한 다음에야 시작됩니다)

따라서 `alembic/versions/`에 있는 모든 리비전이 이 데이터베이스에 적용됩니다. 자동 생성된 리비전은 이 단계에 이르기 전에 읽어 보고 테스트하세요. 예를 들어 Alembic은 이름이 바뀐 열을 기존 열의 삭제와 새 열의 추가로 인식합니다.

컨테이너를 빌드해서 시작한 다음, 프로브를 호출합니다.

```console
$ docker compose up --build -d
...
 ✔ Container shop-postgres-1    Healthy6.7s
 ✔ Container shop-migrate-1     Exited7.6s
 ✔ Container shop-app-1         Started7.7s
$ curl -s http://127.0.0.1:8000/health
{"status":"ok"}
$ curl -s http://127.0.0.1:8000/ready
{"status":"ok"}
```

`/health`는 프로세스가 실행되는 동안 항상 응답합니다. 이미지의 `HEALTHCHECK`가 이 엔드포인트를 호출합니다.

`/ready`는 데이터베이스까지 확인하고, 데이터베이스에 연결할 수 없으면 503으로 응답합니다. 그래서 컨테이너를 실행하는 플랫폼은 준비된 컨테이너에만 트래픽을 보낼 수 있습니다.

!!! note "Compose는 앱을 개발 모드로 실행합니다"
    컨테이너도 `.env`를 읽습니다. `.env`에는 `ENVIRONMENT=development`가 설정되어 있고 이 값이 이미지의 `ENVIRONMENT=production`보다 우선하므로, `docker compose up`은 앱을 개발 모드로 실행합니다. 이 사실은 README와 `docker-compose.yml`의 주석에도 적혀 있습니다.

프로덕션 모드로 실행하려면 다음과 같이 합니다:

1. `app` 서비스의 `environment:` 아래에 `ENVIRONMENT=production`을 추가합니다(이곳의 항목은 `.env`보다 우선합니다).

    ```yaml title="docker-compose.yml"
        environment:
          - DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}@postgres:5432/${POSTGRES_DB:-dbname}
          - ENVIRONMENT=production
    ```

2. 앱 컨테이너를 다시 만듭니다.

    ```console
    $ docker compose up -d
    ...
    $ docker compose exec app printenv ENVIRONMENT
    production
    ```

!!! warning "처음 시작하기 전에 데이터베이스 계정을 설정하세요"
    데이터베이스의 사용자, 비밀번호, 이름은 기본값이 각각 `user`, `password`, `dbname`입니다. `docker-compose.yml`은 이 값들을 셸이나 `.env`에서 `${POSTGRES_USER:-user}`, `${POSTGRES_PASSWORD:-password}`, `${POSTGRES_DB:-dbname}` 형태로 읽으며, `postgres` 서비스와 `app`, `migrate`의 `DATABASE_URL`에 모두 사용합니다.

    이 값들은 처음 `docker compose up`을 실행하기 전에 설정하세요. PostgreSQL은 볼륨이 비어 있을 때만 계정을 만들기 때문입니다.

    나중에 값을 바꾸면 앱이 보내는 값만 바뀌므로 앱이 더 이상 데이터베이스에 연결하지 못합니다. 이때는 PostgreSQL 안에서 계정을 변경하거나, `docker compose down -v`로 볼륨을 삭제해야 합니다. 볼륨을 삭제하면 데이터도 함께 삭제됩니다.

!!! warning "프로덕션 모드가 HTTPS를 추가하지는 않습니다"
    `ENVIRONMENT=production`을 설정해도 트래픽이 암호화되지는 않으며, 아래 요청들은 비밀번호와 토큰을 전송합니다. 앱을 외부에 공개하기 전에 HTTPS를 종료하는 프록시나 플랫폼을 앱 앞에 두세요. 자세한 내용은 [HTTPS에 대하여](https://fastapi.tiangolo.com/deployment/https/)를 참고하세요.

## 엔드포인트 보호하기

OAuth2 패스워드 플로우에서는 클라이언트가 이메일 주소와 비밀번호를 토큰 엔드포인트에 보내고 액세스 토큰을 받습니다.

이 플로우는 애플리케이션 자체의 웹 페이지나 모바일 앱처럼 애플리케이션이 직접 운영하는 클라이언트에 적합합니다. 제삼자의 클라이언트에는 인가 코드 플로우 같은 다른 플로우를 사용합니다.

JWT 액세스 토큰은 사용자와 만료 시각을 담아 서명한 문자열입니다. 클라이언트는 이 토큰을 `Authorization: Bearer <token>` 헤더에 담아 다시 보내고, 서버는 `SECRET_KEY`로 서명을 확인합니다.

`src/app/domains/auth/dependencies.py`에서는 의존성 하나가 이 헤더를 로그인한 사용자로 바꿉니다.

```python title="src/app/domains/auth/dependencies.py"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
# ...
async def get_current_user(token: TokenDep, users: UserRepositoryDep) -> User:
    """Resolve the bearer token into a live, active account."""
# ...
CurrentUser = Annotated[User, Depends(get_current_user)]
```

`OAuth2PasswordBearer`는 헤더에서 토큰을 읽고, 토큰이 없으면 401로 응답합니다. 또한 `/docs`의 Swagger UI에 Authorize 버튼을 만들어 줍니다.

`get_current_user`는 토큰을 확인하고 계정을 불러오며, 확인에 실패하면 401로 응답합니다.

`GET /api/v1/users/me`처럼 `current_user: CurrentUser`를 선언한 엔드포인트는 로그인한 사용자의 요청에만 실행됩니다.

직접 해 봅니다:

1. 회원 가입을 합니다.
2. 토큰을 발급받습니다. 토큰 엔드포인트는 JSON이 아니라 폼 데이터를 읽으며, `username`에 이메일을 담습니다.
3. `access_token` 값을 `TOKEN=...`처럼 셸 변수에 넣어 둡니다.
4. 토큰 없이 한 번, 토큰을 넣어 한 번 엔드포인트를 호출합니다. 마지막 요청은 직접 지정한 요청 ID도 함께 보냅니다.

```console
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"email": "ada@example.com", "password": "correct-horse-battery"}'
{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token -d "username=ada@example.com" -d "password=correct-horse-battery"
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc5NjMxNzM5NiwiZXhwIjoxNzk2MzE5MTk2fQ.Jkd-gVyg3b9HxgmWbR3-BdraUWRhw826EzDFjlEfifg","token_type":"bearer","expires_in":1800}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me
HTTP/1.1 401 Unauthorized
...
x-request-id: b6354ce0dfad4b76acb25d2f128f2cb2

{"detail":"Not authenticated"}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me -H "Authorization: Bearer $TOKEN" -H "X-Request-ID: ada-1"
HTTP/1.1 200 OK
...
x-request-id: ada-1

{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
```

![프로덕션 shop의 Swagger UI: OAuth2PasswordBearer의 Authorize 대화 상자가 열려 있고 username과 password가 입력되어 있으며, 그 뒤에 GET /api/v1/users/me가 보이는 화면](../img/2.0/deploy-swagger-authorize.png)

## 로그와 미들웨어

미들웨어는 모든 요청을 감싸서 실행되는 코드로, 엔드포인트가 실행되기 전과 응답이 만들어진 뒤에 동작합니다.

`src/app/logging_config.py`가 추가하는 미들웨어는 각 요청에 ID(클라이언트가 직접 보낸 `X-Request-ID`, 또는 새로 만든 무작위 값)를 부여하고, 위의 응답에서 본 것처럼 그 ID를 `X-Request-ID` 헤더에 담아 돌려줍니다.

```python title="src/app/logging_config.py"
# A middleware runs around every request: this one tags it and its logs with an id.
# https://fastapi.tiangolo.com/tutorial/middleware/
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach an id to every request and expose it on the response."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        # ...
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
```

그 사이에서는 `await call_next(request)`가 엔드포인트를 실행해 응답을 받고, 미들웨어는 그다음에 해당 요청의 액세스 로그를 한 줄 기록합니다.

같은 파일은 모든 로그 줄을 JSON 객체 하나로 기록하므로, 로그 도구에서 필드별로 검색할 수 있습니다.

```console
$ docker compose logs app
...
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 401", "request_id": "b6354ce0dfad4b76acb25d2f128f2cb2", "method": "GET", "path": "/api/v1/users/me", "status_code": 401, "duration_ms": 0.51, "client": "192.168.176.1"}
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 200", "request_id": "ada-1", "method": "GET", "path": "/api/v1/users/me", "status_code": 200, "duration_ms": 3.51, "client": "192.168.176.1"}
```

미들웨어는 `call_next`를 호출하기 전에 ID를 설정하고, 액세스 로그를 기록한 뒤에 ID를 지웁니다. 그 사이에 엔드포인트와 의존성이 남긴 로그 줄에는 이 ID가 들어가고, 액세스 로그에도 같은 ID가 들어갑니다. 따라서 클라이언트가 알려 준 `X-Request-ID`로 한 요청에 해당하는 로그 줄을 찾을 수 있습니다.

처리되지 않은 예외가 발생했을 때 uvicorn이 출력하는 트레이스백은 그 이후에 기록되므로 `"request_id": "-"`로 표시됩니다. 이 경우에도 해당 요청의 액세스 로그(상태 코드 500)에는 ID가 들어 있습니다.

## 지속적 통합

`.github/workflows/test.yml`은 GitHub에서 `main`에 푸시할 때마다, 그리고 풀 리퀘스트가 올라올 때마다 실행됩니다. 이 워크플로는 `requirements-dev.txt`를 설치한 다음 아래 명령을 실행합니다.

푸시하기 전에 `uv run bash scripts/lint.sh`를 실행하면 black, isort, mypy, `ruff check`가 실행되고, `uv run pytest`를 실행하면 테스트가 실행됩니다. 생성된 프로젝트는 이 검사를 모두 통과하며, `ruff format --check .`도 통과합니다(테스트 101개).

```yaml title=".github/workflows/test.yml"
      - name: Lint
        run: |
          ruff check .
          ruff format --check .

      - name: Run tests
        run: pytest
```

## 출시하기 전에

`fastkit doctor`는 Git에 커밋된 `.env`나 예시용 `SECRET_KEY`처럼 생성된 프로젝트의 알려진 문제를 검사합니다. 일부 검사 항목은 Git 저장소가 있어야 실행됩니다.

```console
$ git init -q
$ git add .
$ fastkit doctor
...
┃Check                 ┃ Status  ┃ Severity ┃ Details                          ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│env-tracked           │ ok      │ -        │ No .env file is committed to git │
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

문제가 남아 있으면 이 명령은 종료 상태 1로 끝나므로, CI 작업에서도 실행할 수 있습니다. 발견한 문제를 고치는 방법은 [프로젝트 검사하고 고치기](../how-to/doctor.md)에서 설명합니다.

작업이 끝나면 `docker compose down -v --rmi local`로 컨테이너를 멈추고, 컨테이너와 데이터베이스 볼륨, 앱 이미지를 삭제합니다.

## FastAPI 문서

<!-- fastkit:generated concepts security-jwt,middleware,deployment-docker -->

- [패스워드와 JWT 토큰을 사용하는 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [미들웨어](https://fastapi.tiangolo.com/tutorial/middleware/)
- [컨테이너 환경의 FastAPI(Docker)](https://fastapi.tiangolo.com/deployment/docker/)

<!-- /fastkit:generated -->

## 다음 단계

배우기 과정은 여기서 마칩니다. 실전 가이드에서는 개별 작업을 하나씩 다루며, 첫 번째 가이드는 [레벨 또는 예제 고르기](../how-to/choose-a-level.md)입니다. [CLI 레퍼런스](../reference/cli.md)에는 모든 명령과 옵션이 정리되어 있습니다.
