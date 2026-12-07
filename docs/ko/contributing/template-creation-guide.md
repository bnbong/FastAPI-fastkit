# 템플릿 가이드

이 페이지에서는 다음 내용을 설명합니다.

- 번들 템플릿의 구성
- 카탈로그에 템플릿을 등록하는 방법
- 모든 템플릿이 따르는 규칙
- 템플릿에 대해 실행되는 검사

먼저 [개발 환경 설정](development-setup.md)을 따라 저장소를 설정하세요.

## 템플릿 구성

각 템플릿은 `src/fastapi_fastkit/fastapi_project_template/` 아래의 폴더 하나이며, 폴더 이름은 템플릿 id(`fastapi-<purpose>` 형식, 예: `fastapi-auth-jwt`)와 같습니다.

같은 폴더에 있는 `modules/`는 템플릿이 아닙니다. 이 폴더에는 `fastkit addroute`가 쓰는 파일이 들어 있습니다.

이름이 `-tpl`로 끝나는 파일은 fastkit이 템플릿을 복사할 때 이 접미사가 빠집니다. 예를 들어 `src/main.py-tpl`은 `src/main.py`가 되고, `.env.example-tpl`은 `.env.example`이 됩니다.

모든 Python 파일은 이름이 `.py-tpl`로 끝나야 하며, `-tpl` 접미사가 없는 `.py` 파일이 있으면 템플릿 검사가 실패합니다.

프로젝트를 생성할 때는 복사된 파일에서 다음 플레이스홀더 네 개를 실제 값으로 바꿉니다.

- `<project_name>`
- `<author>`
- `<author_email>`
- `<description>`

템플릿에는 최소한 다음 파일이 있어야 합니다.

- `README.md-tpl`과, 템플릿 루트나 `src/` 또는 `src/app/`에 있으면서 `FastAPI` 애플리케이션을 만드는 `main.py-tpl`이 있어야 합니다.
- `[project].dependencies`에 `fastapi`가 들어 있는 `pyproject.toml-tpl`이 있어야 합니다.
- `test_*.py-tpl` 모듈이 하나 이상 들어 있는 `tests/` 폴더가 있어야 합니다.

대부분의 템플릿에는 다음 파일도 들어 있습니다. `fastapi-default`에서 복사한 다음 템플릿에 맞게 고치세요.

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl`은 선택 사항이며 템플릿 검사에서만 읽습니다. 예를 들어 `requires_docker: true`를 지정하면 템플릿의 테스트를 템플릿의 Docker Compose 스택 안에서 실행하고, `app_module`은 스모크 테스트에서 실행할 애플리케이션을 지정합니다. 이 파일은 생성된 프로젝트에 복사되지 않습니다.

## 카탈로그에 템플릿 등록하기

`src/fastapi_fastkit/catalog/catalog.toml`에 `[[templates]]` 항목을 추가합니다. 항목의 순서가 곧 `fastkit list-templates`에 표시되는 순서입니다.

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| 키 | 의미 |
| --- | --- |
| `id` | 폴더 이름입니다. 카탈로그 항목과 폴더는 정확히 같은 집합이어야 합니다. |
| `kind` | `level`(레벨을 통해 사용), `example`(`fastkit init --template`으로 사용), `internal`(번들에는 들어 있지만 선택지로 제공하지 않음) 중 하나입니다. 새 예제 프로젝트는 `example`을 사용합니다. |
| `description` | `README.md-tpl`의 첫 번째 제목에서 `# `를 뺀 텍스트입니다. |
| `read_first` | Next steps 목록의 "먼저 읽기" 단계에 들어가는 텍스트입니다. `level`과 `example`에서는 필수입니다. 백틱으로 감싼 모든 경로가 템플릿 안에 실제로 있어야 합니다. |
| `extend` | "확장하기" 단계에 들어가는 텍스트이며, 선택 사항입니다. |
| `concepts` | 템플릿에 개념 주석으로 들어 있는 `[[concepts]]` 항목의 id 목록입니다. 해당하는 개념이 없으면 생략합니다. |
| `addroute` | Next steps 목록에서 `fastkit addroute`를 제안하지 않아야 할 때 `false`로 지정합니다. 기본값은 `true`입니다. |

카탈로그 로더는 알 수 없는 키와 알 수 없는 개념 id를 거부합니다. 항목이 폴더나 README 제목과 일치하지 않으면 `tests/test_catalog/test_agreement.py`가 실패합니다.

번역한 `description`, `read_first`, `extend`도 각 `src/fastapi_fastkit/catalog/i18n/<lang>.toml` 오버레이에 추가하세요. 모든 언어에 이 텍스트가 들어갈 때까지 오버레이 테스트가 실패합니다([번역 가이드](translation-guide.md#catalog-overlays) 참고).

## 규칙

### HTTP API

비즈니스 라우트가 있는 템플릿은 [생성된 프로젝트](../reference/generated-projects.md#http-api)에서 설명하는 API를 따르며, 그 내용은 다음과 같습니다.

- 라우트는 `settings.API_V1_PREFIX` 아래에 둡니다.
- 루트의 `GET /health`는 `{"status": "ok"}`를 반환합니다.
- 목록 조회는 `limit`과 `offset`을 받아 `Page[XRead]`를 반환합니다.
- 생성은 201과 `Location`을 반환합니다.
- 삭제는 204를 반환합니다.
- `PUT`은 리소스를 교체하고 `PATCH`는 리소스를 수정합니다.
- 리소스가 없으면 404와 `{"detail": "<Resource> not found"}`를 반환합니다.
- 스키마 이름은 `XCreate`, `XUpdate`, `XRead`를 사용합니다.

라우터에는 자신의 리소스 접두사만 지정합니다(`APIRouter(prefix="/items", tags=["items"])`).

템플릿에 `core/pagination.py-tpl`과 `core/responses.py-tpl`이 있다면, 이 파일들은 `fastapi_project_template/modules/core/`에 있는 파일과 완전히 같아야 합니다. 저장소의 테스트가 모든 사본을 비교합니다.

### 설정과 시크릿

- pydantic-settings로 만든 설정 모듈 하나가 환경 변수와 `.env`를 읽습니다. `SECRET_KEY` 검사와 공개된 예제 키 목록은 `fastapi-default/src/core/config.py-tpl`에서 복사하세요. `ENVIRONMENT=staging`이나 `production`에서는 `SECRET_KEY`가 없거나, 공개된 값이거나, 너무 짧으면(32바이트 미만) 애플리케이션이 시작을 거부합니다.
- 플레이스홀더 값을 담은 `.env.example-tpl`을 제공하고, `.env-tpl`은 절대 제공하지 마세요. fastkit은 이 파일을 바탕으로 고유한 `SECRET_KEY`를 넣은 `.env`를 만듭니다.
- `.gitignore-tpl`은 `.env`와 `.env.*`를 무시하고, `!.env.example`로 예제 파일만 다시 포함합니다.
- `.gitattributes-tpl`은 셸 스크립트, Docker 파일, `Makefile`, env 파일의 줄 끝 문자를 LF로 고정합니다.
- CORS 출처는 `BACKEND_CORS_ORIGINS`에서만 가져오며, `*`를 지정하면 자격 증명(credentials)을 끕니다.

### 의존성과 도구

- 모든 곳에서 Python 3.12를 대상으로 합니다. `requires-python = ">=3.12"`, black의 `target-version = ["py312"]`, mypy의 `python_version = "3.12"`를 지정하고, Docker 베이스 이미지로는 `python:3.12-slim`을 사용합니다. 템플릿 검사는 앞의 세 가지를 확인합니다.
- 런타임 패키지는 `[project].dependencies`와 `requirements.txt-tpl`에 넣습니다. 테스트 도구와 린트 도구는 `dev` 의존성 그룹과 `requirements-dev.txt-tpl`에 넣으며, `requirements-dev.txt-tpl`은 `-r requirements.txt`로 시작합니다. `Dockerfile-tpl`은 `requirements.txt`만 설치합니다. `[project].dependencies`의 패키지가 `requirements.txt-tpl`에 빠져 있으면 템플릿 검사가 실패합니다.
- 생성된 프로젝트의 의존성에 `FastAPI-fastkit`을 넣지 마세요.
- `managed = true`가 들어 있는 `[tool.fastapi-fastkit]` 테이블과 `description`의 `[FastAPI-fastkit templated]` 접두사를 그대로 두세요. 이 블록의 나머지 내용은 프로젝트를 생성할 때 fastkit이 채웁니다.
- 모든 도구 설정은 `pyproject.toml-tpl`에 넣습니다(`[tool.pytest.ini_options]`, `[tool.coverage.*]`, `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`). `setup.cfg-tpl`이나 `pytest.ini-tpl`을 제공하는 템플릿은 없습니다.
- `fastapi-hello`를 제외한 모든 템플릿에는 `fastkit init --feature tooling=ruff`가 쓰는 것과 같은 `[tool.ruff]` 블록이 들어 있으며, 생성된 프로젝트는 black, isort, `ruff check`, `ruff format --check`를 통과해야 합니다.
- `fastapi-hello` 다음 레벨의 템플릿들은 `dev` 그룹에 pytest-cov, black, isort, mypy, ruff도 넣고 커버리지 설정도 갖추고 있으므로, 이 템플릿들로 만든 모든 프로젝트에서 `pytest --cov`가 동작합니다.

### 주석 줄과 README 마커

- `main.py-tpl`과 리소스 라우터를 모으는 모듈에는 `# fastkit:imports`와 `# fastkit:routes` 주석 줄을 그대로 두세요. `fastkit init`과 `fastkit addroute`가 그 위치에 코드를 삽입합니다.
- `README.md-tpl`에는 `<!-- fastkit:next-steps -->` 줄이 정확히 하나 있어야 합니다. 이 줄은 소개 문단 뒤, 다음 `##` 제목 앞에 두고, 위아래에 빈 줄을 하나씩 둡니다. 프로젝트를 생성할 때 이 줄은 Next steps 목록으로 바뀝니다.

### 개념 주석

개념 주석은 FastAPI의 구성 요소가 템플릿에 처음 나오는 곳에서 그 구성 요소를 설명하며, 해당 코드 바로 위에 두 줄로 적습니다.

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- 첫 번째 줄은 한 문장으로 쓰고 fastkit을 언급하지 않습니다. 두 번째 줄에는 URL만 적으며, 이 URL은 카탈로그에 있는 `[[concepts]]` 항목의 URL이어야 합니다. 두 줄 모두 88열 안에 들어가야 합니다.
- 한 템플릿에서 각 개념은 최대 한 번만 링크합니다. `level` 템플릿의 주석에 들어 있는 id는 카탈로그의 `concepts` 목록과 정확히 같아야 하고, `example` 템플릿의 주석에 들어 있는 id는 그 목록에 포함되어야 합니다.
- 주석 블록은 코드 바로 위에 둡니다. import 블록 안이나 데코레이터와 함수 사이에는 두지 않습니다.
- `modules/` 아래의 파일에는 개념 주석을 넣지 않습니다.

`tests/test_templates/test_concept_comments.py`가 이 절의 모든 규칙을 검사합니다.

## 검사 {#checks}

### 로컬에서 템플릿 검사하기

`scripts/inspect-templates.py`는 템플릿으로 실제 프로젝트를 만들고(가상 환경 없이), 그 프로젝트에 여러 검사를 차례로 실행하다가 처음 실패한 검사에서 멈춥니다.

| 단계 | 검사 내용 |
| --- | --- |
| File structure | `tests/`, `README.md-tpl`, `pyproject.toml-tpl`이 있는지 확인합니다. |
| File extensions | `-tpl`이 붙지 않은 `.py` 파일이 없는지 확인합니다. |
| Test suite presence | `tests/` 아래에 `test_*.py-tpl`이 하나 이상 있는지 확인합니다. |
| Junk files | `.DS_Store`, `__pycache__`, `.venv`, `.pyc` 같은 불필요한 파일이 없는지 확인합니다. |
| Dependencies | `fastapi`가 의존성으로 선언되어 있는지 확인합니다. |
| Configuration consistency | Python 3.12 고정 설정이 있는지, `[project].dependencies`의 패키지가 `requirements.txt-tpl`에 빠짐없이 있는지, `FastAPI-fastkit` 의존성이 없는지 확인합니다. |
| FastAPI implementation | 생성된 프로젝트의 루트나 `src/` 또는 `src/app/`에 `main.py`가 있는지, 그리고 프로젝트가 `FastAPI(...)` 애플리케이션을 만드는지 확인합니다. |
| Placeholder substitution | 생성된 프로젝트에 `<placeholder>`가 남아 있지 않은지 확인합니다. |
| Compile check | 모든 Python 파일이 컴파일되는지 확인합니다. |
| Template tests | 가상 환경을 만들고 의존성을 설치한 다음 `scripts/test.sh`를 실행합니다. 이 스크립트가 없으면 `pytest tests/ -v`를 실행합니다. |
| Type check | 생성된 프로젝트에서 템플릿의 mypy 설정으로 테스트까지 포함해 `mypy .`를 실행합니다(`--mypy`를 지정했을 때만). |
| Smoke test | uvicorn으로 애플리케이션을 시작합니다. `/docs`는 200으로 응답해야 하고, `/health`가 있다면 `/health`도 200으로 응답해야 합니다. |
| Dependency freshness | 고정된 버전이 PyPI의 최신 릴리스보다 뒤처져 있으면 경고합니다(`--offline`을 지정하면 건너뜁니다). |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

템플릿 테스트를 실행하려면 `PATH`에 uv가 있어야 합니다. `--output`을 지정하지 않으면 결과는 `template_inspection_results.json`에 저장됩니다.

템플릿 하나를 검사한 예는 다음과 같습니다.

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

`make`로는 다음 명령을 사용할 수 있습니다.

- `make inspect-templates`는 모든 템플릿을 검사합니다.
- `make inspect-templates-verbose`는 여기에 `--verbose`를 더합니다.
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"`는 지정한 템플릿만 검사합니다.

코드를 고치면서 반복해서 검사할 때는 `--offline --no-smoke`를 지정하면 네트워크 조회와 가장 느린 단계를 건너뜁니다.

!!! note "--mypy는 생성된 프로젝트의 자체 검사보다 엄격합니다"
    `--mypy`는 생성된 프로젝트가 스스로 실행하는 검사보다 엄격합니다. 생성된 프로젝트의 `scripts/lint.sh`는 `mypy src`만 검사하지만, `--mypy`는 테스트의 타입도 검사합니다. `fastapi-domain-starter`는 다른 단계를 모두 통과하지만, 테스트에 타입 어노테이션이 없어서 `--mypy`에서는 실패합니다.

### 저장소 테스트

`pytest`는 템플릿도 검사합니다. `tests/test_templates/`의 테스트가 하는 일은 다음과 같습니다.

- 모든 템플릿으로 프로젝트를 만듭니다.
- 생성된 프로젝트에 린터를 실행합니다.
- requirements 파일을 `pyproject.toml-tpl`과 비교합니다.
- 개념 주석과 README 마커를 검사합니다.

새 템플릿 폴더는 대부분의 테스트가 자동으로 찾아냅니다. 다만 `tests/test_templates/test_template_requirements_split.py`는 모든 템플릿을 이름으로 나열하므로, 새 템플릿의 이름을 이 파일에 직접 추가하세요.

### CI

- Template PR Inspection 워크플로는 `src/fastapi_fastkit/fastapi_project_template/` 아래의 파일을 바꾸는 모든 풀 리퀘스트에서 `scripts/inspect-changed-templates.py --offline`을 실행하고, 그 결과를 풀 리퀘스트에 댓글로 남깁니다.
- Weekly Template Inspection 워크플로는 매주 수요일 00:00 UTC에 의존성 최신 여부 검사를 포함해 모든 템플릿을 검사하고, 실패한 템플릿이 있으면 이슈를 엽니다. 원하는 템플릿을 골라 수동으로 실행할 수도 있습니다.
