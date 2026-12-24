<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>: Python과 FastAPI를 처음 접하는 분들을 위한 빠르고 쓰기 쉬운 스타터 키트</em>
</p>
<p align="center">
<a href="https://pypi.org/project/fastapi-fastkit" target="_blank">
    <img src="https://img.shields.io/pypi/v/fastapi-fastkit" alt="PyPI - Version">
</a>
<a href="https://github.com/bnbong/FastAPI-fastkit/releases" target="_blank">
    <img src="https://img.shields.io/github/v/release/bnbong/FastAPI-fastkit" alt="GitHub Release">
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

FastAPI-fastkit은 동작하는 코드와 테스트를 갖춘 [FastAPI](https://github.com/fastapi/fastapi) 프로젝트를 생성합니다. 다섯 가지 레벨이 엔드포인트 3개로 된 `main.py` 파일 하나부터 데이터베이스, 인증, CI, Docker를 갖춘 프로덕션 구조까지 이어지며, 각 레벨은 바로 앞 레벨을 바탕으로 만들어집니다.

모든 레벨의 코드에는 코드를 이해하는 데 필요한 설명이 함께 들어 있습니다. 주석마다 해당 개념을 설명하는 FastAPI 문서 페이지의 링크가 있고, 어떤 프로젝트를 만들든 마지막에는 다음 단계를 정리한 목록이 제공됩니다.

## 어디서 시작할까요 {#where-to-start}

- **브라우저에서 사용해 보기**: [웹 생성기](start/web-generator.md)는 아무것도 설치하지 않은 상태에서 프로젝트를 만들어 zip 파일로 내려받게 해 줍니다.
- **fastkit을 설치하고 프로젝트 만들기**: [설치](start/installation.md) 페이지를 따라 설치한 다음 `fastkit init`을 실행하세요.
- **FastAPI를 단계별로 배우기**: 배우기 과정은 [첫 FastAPI 앱 생성하기](learn/generate.md)에서 시작하며, 프로젝트 하나가 프로덕션에 이르기까지의 과정을 따라가며 설명합니다.
- **필요한 내용 찾아보기**: [실전 가이드](how-to/choose-a-level.md)의 각 페이지는 작업 하나를 해결하는 방법을 다루고, [레퍼런스](reference/cli.md)는 모든 명령, 옵션, 레벨, 기능을 설명합니다.
- **fastkit 1.x에서 업그레이드하기**: [fastkit 1.x에서 업그레이드하기](how-to/upgrade-from-1x.md) 페이지에는 명령과 스크립트에서 바꿔야 할 내용이 정리되어 있습니다. 이미 만든 프로젝트는 그대로 계속 동작합니다.

## 브라우저에서 {#in-your-browser}

[웹 생성기](start/web-generator.md)는 Spring Initializr처럼 동작합니다:

1. 레벨, 데이터베이스, 기능을 고릅니다.
2. 파일 목록이 바뀌는 모습을 확인합니다.
3. 완성된 프로젝트를 zip 파일로 내려받습니다.

웹 생성기는 [Pyodide](https://pyodide.org/)를 이용해 fastkit 생성기 자체를 브라우저 안에서 실행하므로, 입력한 내용은 어디에도 전송되지 않습니다.

zip 파일에는 페이지가 입력 양식 옆에 보여 주는 `fastkit init ... --no-venv` 명령을 실행했을 때와 같은 파일이 들어 있습니다.

![layered 레벨과 SQLite를 선택한 웹 생성기 페이지: 입력 양식, 파일 목록, 선택에 맞는 fastkit init 명령, Generate and download 버튼이 보입니다](img/2.0/index-web-generator.png)

내려받기가 끝나면 페이지에 이 프로젝트에서 이어서 할 다음 단계가 표시되고, 선택한 기능마다 그 기능이 추가한 파일과 설정, 관련 문서의 링크가 표시됩니다.

![내려받기를 마친 뒤의 웹 생성기: 파일 52개가 담긴 shop.zip을 내려받았다는 안내, cd shop부터 fastkit init --level production까지 번호를 매긴 Next steps, SQLite 데이터베이스에 대한 Selected features 섹션이 보입니다](img/2.0/web-generator-result.png)

## 터미널에서 {#in-your-terminal}

`fastkit init`은 다음 단계를 차례로 진행합니다:

1. 프로젝트 이름과 레벨을 묻습니다.
2. 요약을 보여 줍니다.
3. 프로젝트를 만듭니다.
4. 프로젝트의 의존성을 설치합니다.

프로젝트 이름을 입력하고 나머지 모든 질문에서 Enter 키를 누르면 `hello` 레벨의 프로젝트가 만들어집니다.

실행이 끝나면 Next steps 패널이 표시되며, 프로젝트의 `README.md`에는 프로젝트를 새로 클론했을 때 따라야 할 단계가 정리되어 있습니다.

![fastkit init을 실행한 터미널: 프로젝트 이름 shop, Levels 표, Project summary, Next steps 패널](img/2.0/generate-init-dialogue.svg)

스크립트나 CI에서는 모든 선택 사항을 옵션으로 지정하면 fastkit이 아무것도 묻지 않습니다:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

프로젝트 안에서는 다음 명령을 사용할 수 있습니다:

- `fastkit runserver`는 앱을 실행합니다.
- `fastkit addroute`는 리소스 하나를 그 리소스의 라우트, 스키마, 데이터 계층, 테스트와 함께 추가합니다(`hello`를 제외한 모든 레벨에서 사용할 수 있습니다).
- `fastkit doctor`는 프로젝트에 알려진 문제가 있는지 검사합니다.

fastkit을 사용하려면 Python 3.12 이상이 필요하며, uv, pip, pdm, Poetry와 함께 사용할 수 있습니다.

## 레벨 {#levels}

각 레벨은 바로 앞 레벨에 구조를 더한 형태입니다. fastkit은 프로젝트를 다른 레벨로 변환하지 않습니다. 코드를 다음 레벨의 구조로 옮기는 방법은 배우기 과정에서 설명합니다.

`hello` 다음의 모든 레벨에서는 데이터베이스를 고를 수 있고, 다음과 같은 기능도 선택할 수 있습니다:

- 인증
- 백그라운드 작업
- 캐싱
- 마이그레이션
- 개발자 도구
- Docker

자세한 내용은 [기능 커스터마이즈하기](how-to/customise-features.md)를 참고하세요.

<!-- fastkit:generated levels -->

| 레벨 | 설명 | 템플릿 | 데이터베이스 질문 | 먼저 읽을 파일 |
| --- | --- | --- | --- | --- |
| `hello` | main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다. | `fastapi-hello` | 아니요 | `main.py`를 위에서 아래로 읽어 보세요. 각 주석에는 해당 코드를 설명하는 FastAPI 튜토리얼 페이지의 링크가 있습니다. |
| `single-file` | 앱 전체를 모듈 하나에 담은 구조이며, 설정과 테스트도 함께 제공됩니다. | `fastapi-single-module`(프리셋 `single-module`) | 예(기본값: None) | `src/main.py`를 읽어 보세요. 설정, 앱, 라우트가 모듈 하나에 모여 있습니다. |
| `layered` | 라우트, CRUD, 스키마, 코어 설정이 계층별로 나뉘어 있습니다. | `fastapi-default`(프리셋 `classic-layered`) | 예(기본값: None) | `src/main.py`를 읽은 다음 `src/api/routes/items.py`, `src/crud/items.py`, `src/schemas/items.py`를 읽어 보세요. |
| `domain` | 도메인마다 라우터, 서비스, 리포지토리를 담은 패키지가 하나씩 있습니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: None) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`의 `router.py`, `service.py`, `repository.py`를 읽어 보세요. |
| `production` | 도메인형에 PostgreSQL, Alembic, JWT, CI, Docker를 더한 구성입니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: PostgreSQL) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`를 읽어 보세요. README.md에 선택한 기능이 하나씩 설명되어 있습니다. |

<!-- /fastkit:generated -->

## 프로젝트 하나로 FastAPI 배우기 {#learn-fastapi}

모든 레벨에서 FastAPI의 각 개념은 생성된 코드에서 그 개념이 처음 등장하는 자리에 짧은 주석으로 설명되어 있으며, 주석 끝에는 공식 튜토리얼 페이지의 링크가 있습니다.

배우기 과정은 `shop`이라는 프로젝트 하나를 `hello` 레벨부터 `production` 레벨까지 따라갑니다:

1. [첫 FastAPI 앱 생성하기](learn/generate.md)
2. [코드 이해하기](learn/understand.md)
3. [앱 확장하기](learn/extend.md)
4. [앱 테스트하기](learn/test.md)
5. [도메인 구조와 데이터베이스로 옮기기](learn/migrate.md)
6. [프로덕션에 배포하기](learn/deploy.md)

## 예제 프로젝트 {#example-projects}

`fastkit init --template <name>`은 레벨 대신 완성된 예제 프로젝트를 복사합니다. 각 예제는 [예제 프로젝트로 시작하기](how-to/example-projects.md)에서 설명합니다.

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

## 문서 안내 {#documentation-map}

- [실전 가이드](how-to/choose-a-level.md): 레벨 고르기, 기능 커스터마이즈하기, 스크립트에서 `fastkit init` 실행하기, 프로젝트 검사하기, fastkit 1.x에서 업그레이드하기처럼 작업 단위로 정리한 페이지가 있습니다.
- [레퍼런스](reference/cli.md): 모든 명령과 옵션, 레벨과 기능, 생성된 프로젝트에 들어 있는 내용을 설명합니다.
- [기여하기](contributing/development-setup.md): 저장소를 설정하는 방법, 템플릿을 작성하는 방법, 문서를 번역하는 방법을 안내합니다.
- 이 문서는 English, 한국어, 日本語, 中文, Español, Français, Deutsch로 제공됩니다. 페이지 상단의 언어 메뉴에서 원하는 언어를 고르세요.

## FastAPI-fastkit이 지향하는 것

FastAPI-fastkit은 Python과 FastAPI를 처음 접하는 사용자에게 빠르고 쓰기 쉬운 스타터 키트를 제공하는 것을 목표로 합니다.

이 아이디어는 FastAPI 입문자가 처음부터 차근차근 학습할 수 있도록 돕자는 취지에서 출발했으며, [FastAPI 0.111.0 버전 업데이트](https://github.com/fastapi/fastapi/releases/tag/0.111.0)에서 추가된 FastAPI-cli 패키지가 지닌 실전적 의미와도 맥락을 같이합니다.

오랫동안 FastAPI를 사용해 온 사람으로서, FastAPI 개발자 [tiangolo](https://github.com/tiangolo)가 밝힌 [멋진 동기](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417)를 조금이나마 현실로 옮기는 데 도움이 되는 프로젝트를 만들고 싶었습니다.

FastAPI-fastkit은 다음과 같은 가치를 제공해 "첫 시작"과 "실전에 쓸 수 있는 애플리케이션" 사이의 간극을 메우고자 합니다:

- **즉각적인 생산성** — 초기 설정의 복잡성에 압도될 수 있는 신규 사용자에게 즉시 생산성을 제공
- **모범 사례** — 모든 템플릿에 모범 사례가 내장되어 있어, 사용자가 올바른 FastAPI 패턴을 학습하는 데 도움
- **확장 가능한 기반** — 초보자에서 전문가로 성장함에 따라 함께 확장되는 기반
- **커뮤니티 주도 템플릿** — 실제 FastAPI 사용 패턴을 반영한 커뮤니티 중심 템플릿

## 라이선스

이 프로젝트는 MIT 라이선스로 배포됩니다. 자세한 내용은 [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) 파일을 참고하세요.
