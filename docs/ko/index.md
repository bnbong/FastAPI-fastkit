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

FastAPI-fastkit은 `main.py` 파일 하나로 된 프로젝트부터 데이터베이스, 인증, 테스트, Docker를 갖춘 프로덕션 구조의 프로젝트까지 [FastAPI](https://github.com/fastapi/fastapi) 프로젝트를 생성합니다. 프로젝트를 만든 뒤에는 같은 `fastkit` 명령으로 프로젝트를 실행하고, 라우트를 추가하고, 알려진 문제가 있는지 검사할 수 있습니다.

## 여기서 시작하세요

- **fastkit 설치하기**: [설치](start/installation.md) 페이지를 따라 설치한 다음 `fastkit init`을 실행하세요.
- **설치하지 않고 사용해 보기**: [웹 생성기](start/web-generator.md)는 브라우저 안에서 프로젝트를 만들고 zip 파일로 내려받게 해 줍니다.
- **FastAPI가 처음이라면**: 배우기 과정은 [첫 FastAPI 앱 생성하기](learn/generate.md)에서 시작하며, 프로젝트 하나를 파일 하나짜리 상태에서 프로덕션 단계까지 따라가며 설명합니다.

![layered 레벨과 SQLite를 선택한 웹 생성기 페이지: 입력 양식, 파일 목록, 선택에 맞는 fastkit init 명령, Generate and download 버튼이 보입니다](img/2.0/index-web-generator.png)

## 레벨

`fastkit init`은 먼저 레벨을 묻습니다. 각 레벨은 바로 앞 레벨에 구조를 더한 형태이며, 기본값은 `hello`입니다.

<!-- fastkit:generated levels -->

| 레벨 | 설명 | 템플릿 | 데이터베이스 질문 | 먼저 읽을 파일 |
| --- | --- | --- | --- | --- |
| `hello` | main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다. | `fastapi-hello` | 아니요 | `main.py`를 위에서 아래로 읽어 보세요. 각 주석에는 해당 코드를 설명하는 FastAPI 튜토리얼 페이지의 링크가 있습니다. |
| `single-file` | 앱 전체를 모듈 하나에 담은 구조이며, 설정과 테스트도 함께 제공됩니다. | `fastapi-single-module`(프리셋 `single-module`) | 예(기본값: None) | `src/main.py`를 읽어 보세요. 설정, 앱, 라우트가 모듈 하나에 모여 있습니다. |
| `layered` | 라우트, CRUD, 스키마, 코어 설정이 계층별로 나뉘어 있습니다. | `fastapi-default`(프리셋 `classic-layered`) | 예(기본값: None) | `src/main.py`를 읽은 다음 `src/api/routes/items.py`, `src/crud/items.py`, `src/schemas/items.py`를 읽어 보세요. |
| `domain` | 도메인마다 라우터, 서비스, 리포지토리를 담은 패키지가 하나씩 있습니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: None) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`의 `router.py`, `service.py`, `repository.py`를 읽어 보세요. |
| `production` | 도메인형에 PostgreSQL, Alembic, JWT, CI, Docker를 더한 구성입니다. | `fastapi-domain-starter`(프리셋 `domain-starter`) | 예(기본값: PostgreSQL) | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`를 읽어 보세요. README.md에 선택한 기능이 하나씩 설명되어 있습니다. |

<!-- /fastkit:generated -->

## 예제 프로젝트

`fastkit init --template <name>`은 레벨 대신 완성된 예제 프로젝트를 복사합니다. 각 예제는 [예제 프로젝트로 시작하기](how-to/example-projects.md)에서 설명합니다.

<!-- fastkit:generated examples -->

| 템플릿 | 설명 | 먼저 읽을 파일 |
| --- | --- | --- |
| `fastapi-custom-response` | 커스텀 응답 시스템을 갖춘 비동기 아이템 관리 API입니다. | `src/main.py`를 읽은 다음 `src/helper/responses.py`와 `src/api/routes/items.py`를 읽으면 응답 envelope의 구조를 볼 수 있습니다. |
| `fastapi-auth-jwt` | JWT 인증을 갖춘 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/domains/auth/`와 `src/app/core/security.py`를 읽어 보세요. |
| `fastapi-sqlmodel` | SQLModel을 사용하는 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/domains/items/`와 `src/app/db/session.py`를 읽어 보세요. PostgreSQL이나 MySQL로 바꾸는 방법은 README에 설명되어 있습니다. |
| `fastapi-mcp` | MCP를 사용하는 FastAPI 프로젝트입니다. | `src/main.py`를 읽은 다음 `src/mcp_server/router.py`와 `src/auth/`를 읽어 보세요. |
| `fastapi-llm-agent` | LLM 에이전트를 사용하는 FastAPI 프로젝트입니다. | `src/app/main.py`를 읽은 다음 `src/app/api/chat.py`와 `src/app/llm/agent.py`를 읽어 보세요. |

<!-- /fastkit:generated -->

## 문서 안내

- [실전 가이드](how-to/choose-a-level.md): 레벨 고르기, 기능 커스터마이즈하기, 스크립트에서 `fastkit init` 실행하기, 프로젝트 검사하기, fastkit 1.x에서 업그레이드하기처럼 작업 단위로 정리한 페이지가 있습니다.
- [레퍼런스](reference/cli.md): 모든 명령과 옵션, 레벨과 기능, 생성된 프로젝트에 들어 있는 내용을 설명합니다.
- [기여하기](contributing/development-setup.md): 저장소를 설정하는 방법, 템플릿을 작성하는 방법, 문서를 번역하는 방법을 안내합니다.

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
