# 스크립트와 설정 파일로 프로젝트 만들기

스크립트나 CI 작업처럼 터미널이 없는 환경에서는 `fastkit init`이 질문 없이 실행됩니다. 또한 프로젝트를 만들 때 고른 선택 사항을 파일로 저장해 두고, 그 파일로 같은 프로젝트를 다시 만들 수 있습니다.

## 터미널이 없을 때

터미널이 없으면 `init`은 아무것도 묻지 않습니다. 이때는 프로젝트 이름이 반드시 필요하며, 이름이 없으면 실행을 거부합니다.

```console
$ fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

`--project-name`과 필요한 옵션을 지정하세요. 나머지 선택 사항은 모두 기본값을 따릅니다. 표준 입력으로 파이프한 답은 읽지 않습니다.

터미널에서는 `-y`가 같은 역할을 합니다. 옵션으로 답하지 않은 질문은 모두 기본값으로 처리하고, 묻지 않고 프로젝트를 만듭니다.

## 설정 저장하기

`--save-config PATH`는 실행할 때 고른 선택 사항을 파일에 기록합니다. `--dry-run`을 제외한 모든 `init` 실행에서 사용할 수 있습니다.

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT --no-venv --save-config shop.toml
...
╭──────────────────── Success ─────────────────────╮
│ ✨ Saved project configuration to 'shop.toml'    │
╰──────────────────────────────────────────────────╯
...
$ cat shop.toml
async_tasks = "None"
authentication = "JWT"
author = ""
author_email = ""
caching = "None"
custom_packages = []
database = "SQLite"
deployment = []
description = ""
level = "domain"
logging = "None"
migrations = "None"
monitoring = "None"
package_manager = "uv"
project_name = "shop"
testing = "Coverage"
tooling = []
utilities = []
```

파일 형식은 확장자에 따라 정해집니다. `.json`과 `.toml`은 항상 사용할 수 있고, `.yaml`은 PyYAML이 설치되어 있을 때 사용할 수 있습니다. 필수 키는 `project_name` 하나뿐입니다. 한 파일에는 `level`과 `template` 중 하나만 지정합니다.

## 설정 파일로 프로젝트 만들기

`--config PATH`는 아무것도 묻지 않고 파일의 내용대로 프로젝트를 만듭니다. `--project-name`, `--author`, `--author-email`, `--description`을 지정하면 파일에 적힌 값 대신 이 옵션의 값을 사용합니다.

```console
$ fastkit init --config shop.toml --project-name shop2 --no-venv
╭─────────────────────── Info ────────────────────────╮
│ ℹ Loaded project configuration from 'shop.toml'     │
╰─────────────────────────────────────────────────────╯

...
│ Project name    │ shop2                                                      │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage                     │
...
```

## 프로젝트 버전 지정하기

설정 파일에 `version`을 지정할 수 있습니다. 값은 `1.2.0`과 같은 PEP 440 버전이어야 하며, YAML에서는 따옴표로 감싸야 합니다. 이렇게 하면 생성된 프로젝트가 `0.1.0` 대신 지정한 버전으로 시작합니다.

아래의 `release.toml`은 `shop.toml`에 `version = "1.2.0"` 한 줄을 추가한 파일입니다.

```console
$ fastkit init --config release.toml --project-name shop3 --no-venv
...
$ head -4 shop3/pyproject.toml
[project]
name = "shop3"
version = "1.2.0"
description = "[FastAPI-fastkit templated]"
```

값이 올바르지 않으면 오류를 알리고(`Config key 'version' must be a PEP 440 version such as 1.0.0, got 'one'`) 아무 파일도 쓰지 않습니다.

## fastkit 1.x에서 저장한 설정 파일 {#configurations-saved-by-fastkit-1x}

fastkit 1.x가 작성한 파일도 계속 사용할 수 있습니다. `minimal` 프리셋을 지정했거나 프리셋이 없는 파일은 `fastapi-single-module` 프로젝트를 만듭니다. 또한 이제 모든 프로젝트에 기본으로 들어 있는 CORS와 Pagination 유틸리티도 그대로 받아들입니다.

`"architecture_preset": "minimal"`과 `"utilities": ["CORS", "Pagination"]`이 들어 있는 1.x 파일 `old.json`으로 실행하면 다음과 같습니다.

```console
$ fastkit init --config old.json --no-venv --dry-run
...
│ Template        │ fastapi-single-module                                      │
│ Database        │ None                                                       │
│ Features        │ Utilities: CORS, Pagination                                │
...
```

## 예시: CI 작업

아래 작업은 예시일 뿐이며, fastkit이 함께 제공하는 파일은 아닙니다. 이 작업은 저장소에 커밋된 설정 파일로 프로젝트를 만들고, 그 프로젝트의 테스트를 실행합니다.

```yaml
name: generate
on: workflow_dispatch
jobs:
  generate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install fastapi-fastkit
      - run: fastkit init --config shop.toml --no-venv
      - run: cd shop && uv sync && uv run pytest
```
