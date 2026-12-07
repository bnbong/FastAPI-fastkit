# 번역 가이드

이 문서는 영어(`en`), 한국어(`ko`), 일본어(`ja`), 중국어(`zh`), 스페인어(`es`), 프랑스어(`fr`), 독일어(`de`)의 일곱 개 언어로 게시됩니다.

이 페이지에서는 다음 내용을 설명합니다.

- 무엇을 번역하는지
- 무엇을 영어로 남기는지
- 생성된 표와 카탈로그 텍스트와 웹 생성기 페이지는 어떻게 번역하는지
- 테스트가 번역을 어떻게 검사하는지

## 원본은 영어입니다

모든 페이지는 `docs/en/`에 영어로 먼저 작성합니다. 각 언어에는 `docs/<lang>/` 아래의 같은 경로에 같은 페이지가 있습니다. 예를 들어 `docs/en/learn/generate.md`에 대응하는 페이지는 `docs/ko/learn/generate.md`입니다.

모든 페이지는 일곱 개 언어로 모두 존재해야 합니다. 영어 페이지를 추가하거나 수정하면, 같은 풀 리퀘스트나 바로 다음 풀 리퀘스트에서 여섯 개 번역도 함께 맞춥니다.

어떤 언어에 특정 페이지의 파일이 없으면, 사이트는 그 언어의 메뉴에 영어 페이지를 보여 줍니다. 이 상태를 정상으로 여기지 말고, 번역을 채워야 할 부분으로 보세요.

`CHANGELOG.md`는 영어로만 작성합니다. 각 `docs/<lang>/changelog.md`에는 영어 파일을 포함하는 `\{!CHANGELOG.md!}`만 들어 있습니다.

## 영어로 남기는 것

- 명령줄이 출력하거나 묻는 모든 내용을 영어로 남깁니다. 프롬프트, 메시지, 표, 도움말 텍스트와 그 밖의 출력이 여기에 해당합니다. 독자는 페이지를 자신의 터미널 화면과 비교하기 때문입니다.
- 명령, 옵션, 파일 이름, 경로, 코드, 설정 키, 패키지 이름은 코드 블록 안팎 어디에서든 영어로 남깁니다.
- 코드 블록을 영어로 남깁니다. 모든 펜스 코드 블록은 주석과 출력 예시까지 포함해 영어 페이지와 정확히 같아야 합니다.
- `cli` 생성 블록(CLI 레퍼런스 페이지의 `--help` 텍스트)과 `doctor-checks` 표의 검사 제목을 영어로 남깁니다. 스크립트는 모든 언어에서 이 내용을 영어로 렌더링합니다.
- 이미지 안의 텍스트를 영어로 남깁니다. 이미지는 `docs/img/`에 있는 공유 파일이며 모든 언어가 같은 이미지를 사용하므로, 이미지에 링크만 걸고 번역한 사본은 절대 만들지 마세요.
- 링크 대상과 제목 id를 영어로 남깁니다. 일부 제목은 `{#features}` 같은 id로 끝나는데, 다른 페이지와 리디렉션이 이 id로 링크하기 때문입니다. 제목 텍스트는 번역하고 id는 그대로 두세요. 예제 프로젝트 페이지에 있는 템플릿 id 제목(`## fastapi-auth-jwt {#fastapi-auth-jwt}` 등)은 그대로 둡니다.

이런 요소를 둘러싼 본문, 제목, 안내 상자(admonition)의 텍스트, 링크 텍스트, 모든 이미지의 대체 텍스트는 번역합니다. 상대 링크는 모든 언어에서 경로가 같으므로 그대로 두세요.

## 생성 블록

일부 표는 카탈로그와 CLI를 바탕으로 생성됩니다. 이런 표는 페이지 안에서 두 주석 줄 사이에 들어 있습니다.

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. 두 주석 줄은 영어 페이지에서 그대로 복사하고, 그 사이의 내용은 절대 번역하거나 수정하지 마세요.
2. 해당 언어의 블록을 렌더링합니다.

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

카탈로그 블록(`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`)은 페이지 언어의 카탈로그 오버레이에서 텍스트를 가져옵니다. 오버레이는 아래에서 설명합니다.

표에 들어가는 고정 문구는 `scripts/docs_blocks.py` 맨 위에 있는 `HEADINGS` 표에서 가져옵니다. 이 표에는 다음 내용이 들어 있습니다.

- 열 제목
- `{when} needs {require}.` 같은 짧은 문장
- 일본어처럼 연결어 앞뒤의 공백을 없애야 하는 언어도 자연스럽게 표현할 수 있도록 따로 정의한 목록의 구두점과 연결 방식(`separator`, `join_or`, `join_and`)

번역된 언어에는 `en`의 모든 키와 같은 `{placeholders}`를 갖춘 항목이 있어야 합니다. 항목이 없는 언어에는 영어 문구가 사용됩니다.

`cli` 블록과 `doctor-checks` 표의 검사 제목은 명령줄 자체의 텍스트이므로 영어로 남습니다.

## 카탈로그 오버레이 {#catalog-overlays}

다음 텍스트는 카탈로그에서 가져옵니다.

- 레벨 설명
- 기능 레이블과 요약
- 규칙 메시지
- 개념 제목
- 다음 단계(Next steps) 텍스트

영어 텍스트는 `src/fastapi_fastkit/catalog/catalog.toml`에 있습니다. 각 언어에는 같은 키를 갖춘 오버레이가 `src/fastapi_fastkit/catalog/i18n/<lang>.toml`에 있습니다.

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

오버레이는 생성 블록과 웹 생성기 페이지에 텍스트를 제공합니다.

번역해야 할 모든 키를 보려면 영어 골격(skeleton)을 출력하세요.

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

`tests/test_catalog`는 다음 규칙을 검사합니다.

- 오버레이는 골격에 있는 모든 텍스트를 번역해야 하며, 카탈로그에 없는 키를 가지면 안 됩니다.
- id, 패키지 이름, URL은 절대 번역하지 않으며, 백틱으로 감싼 코드 부분은 영어와 정확히 같아야 합니다.
- `{services}` 같은 플레이스홀더는 같은 이름으로 남겨야 합니다.
- 영어와 같은 텍스트는 `tests/test_catalog/test_overlays.py`에 나열된 몇 가지 이름(예: `Hello` 레벨 레이블)에만 허용됩니다.

## 웹 생성기 페이지

`docs/<lang>/start/web-generator.md`는 영어 페이지의 사본이며, 다음 부분만 번역합니다.

- H1과 소개 문단을 번역합니다(Pyodide 링크와 `fastkit init ... --no-venv` 코드 부분은 그대로 둡니다).
- `<noscript>` 텍스트를 번역합니다. `<code>fastkit init</code>`과 링크의 `href`는 그대로 두고, 링크 텍스트는 번역합니다.
- `fkg-static` 문단의 텍스트를 번역합니다.
- 숨겨진 `fkg-static-failed` 문단의 문장과 링크 텍스트를 번역합니다. `hidden`, 클래스, `<code>fastkit init</code>`, `href`는 그대로 둡니다.

front matter, `<div id="fastkit-generator" class="fkg" data-fkg-schema="1">` 줄, 모든 태그, `<script>` 줄은 바이트 단위까지 그대로 두고, `<div>` 안에는 빈 줄을 남기지 마세요.

페이지 자체의 문자열은 `docs/js/web-generator-strings/<lang>.json`에 있습니다. 이 파일은 UTF-8과 LF 줄 끝 문자, 두 칸 들여쓰기를 사용하며, 중첩 없이 `{"key": "text"}` 쌍만 담습니다. 각 언어 파일은 다음 규칙을 따릅니다.

- `en.json`과 정확히 같은 키가 같은 순서로 들어 있어야 합니다.
- 각 텍스트는 영어 텍스트의 `{placeholder}` 이름(`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`)을 그대로 유지해야 합니다.
- 텍스트에는 HTML을 넣지 않습니다.

다음 항목은 번역하지 마세요.

- `fastkit`, `fastkit init`, `--author`, `--author-email`, `git config`
- `Pyodide`, `MPL-2.0`, `PyPI`, `PowerShell`
- `Ctrl+C` / `⌘C`
- 예시 `orjson, httpx>=0.28`
- `(_)` / `(-)`

키와 플레이스홀더는 `tests/test_docs/test_web_generator_page.py`가 검사합니다.

## 메뉴 레이블

메뉴 레이블은 `mkdocs.yml`의 `nav`에서 가져옵니다. 각 언어는 번역한 레이블을 `nav_translations` 아래에 나열합니다.

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

여기에 나열하지 않은 레이블은 영어로 표시되므로, 번역된 언어는 `nav`에 있는 모든 섹션 레이블과 페이지 레이블을 나열합니다. 이 내용은 `tests/test_docs/test_locale_parity.py`가 검사합니다.

영어 `nav`에 새 레이블이 생기면 번역된 모든 언어에 추가하세요. `mkdocs.yml`의 줄 끝 문자는 바꾸지 말고 그대로 유지하세요.

## 기계 번역

`scripts/translate.py`는 영어 페이지를 OpenAI API로 보내고, 그 결과를 `docs/<lang>/`의 같은 경로에 씁니다. OpenAI와 호환되는 다른 API도 사용할 수 있으며, 그 주소는 `--api-base-url`로 전달합니다.

이 스크립트에는 `translation` 의존성 그룹(`pdm install -G translation`)과, `--api-key` 또는 `TRANSLATION_API_KEY`로 전달하는 API 키가 필요합니다.

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG] [--api-provider {openai}]
                    [--api-key API_KEY] [--api-base-url API_BASE_URL]
                    [--model MODEL] [--no-pr] [--files FILES [FILES ...]]
                    [--docs-dir DOCS_DIR] [--max-retries MAX_RETRIES]
                    [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

다음 사항에 주의해서 사용하세요.

- `--files`를 지정하지 않으면 `docs/en/` 아래의 모든 `.md` 파일을 번역하고 기존 번역을 덮어씁니다. 번역할 페이지를 `--files`로 지정하세요(경로는 `docs/en/` 기준의 상대 경로입니다).
- `start/web-generator.md`(번역 규칙은 위에서 설명했습니다)와 `changelog.md`는 절대 번역하지 않습니다.
- 코드 블록, 생성 블록, front matter는 API로 보내지 않으며, 파일의 줄 끝 문자를 유지한 채 바뀌지 않고 그대로 돌아옵니다. 번역한 뒤에는 `python scripts/docs_blocks.py --lang <lang>`을 실행해 생성 블록을 해당 언어로 렌더링하세요.
- 번역할 수 없는 페이지가 있으면(예를 들어 응답에서 코드를 대신하는 플레이스홀더 줄 하나가 사라진 경우), 스크립트는 나머지 페이지를 쓴 다음 상태 코드 1로 종료합니다.
- `--no-pr`를 지정하지 않으면 스크립트는 브랜치를 만들고, 커밋하고, 푸시한 다음 `gh`로 풀 리퀘스트를 열고 `main`으로 전환합니다. 파일을 로컬에서 먼저 검토하려면 `--no-pr`를 지정하세요.
- 모든 기계 번역은 병합하기 전에 해당 언어에 능숙한 사람이 검토합니다.

`make translate LANG=ko MODEL=gpt-4o-mini`도 같은 스크립트를 실행합니다. GitHub의 "Translate Documentation" 워크플로는 이 스크립트를 실행하고, 생성 블록을 렌더링한 다음 풀 리퀘스트를 엽니다.

## 언어 하나 번역하기

각 언어는 이전 1.x 페이지가 남아 있는 번역 대기 상태이거나, 번역이 끝난 상태입니다. 번역 대기 중인 언어는 `tests/test_docs/docs_support.py`의 `PENDING_LOCALES`에 나열되어 있습니다.

언어 하나를 번역하는 풀 리퀘스트는 다음 작업을 합니다.

1. `docs/en/`의 모든 페이지를 `docs/<lang>/`의 같은 경로로 번역합니다. 모든 이미지의 대체 텍스트도 번역합니다.
2. `docs/<lang>/`에서 대응하는 영어 페이지가 없는 페이지를 삭제합니다. 이 페이지들의 이전 주소는 새 페이지로 리디렉션됩니다.
3. `scripts/docs_blocks.py`의 `HEADINGS`에 `en`의 모든 키를 갖춘 해당 언어 항목을 추가합니다.
4. `python scripts/docs_blocks.py --lang <lang>`으로 생성 블록을 렌더링합니다.
5. `PENDING_LOCALES`에서 해당 언어를 제거해 아래의 검사가 그 언어에도 실행되도록 합니다.

## 번역 검사하기

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

번역 대기 중이 아닌 모든 언어에 대해 `tests/test_docs/test_locale_parity.py`는 각 페이지를 영어 페이지와 비교하고, 문제가 있으면 페이지와 문제를 알려 줍니다.

- `docs/en/`과 정확히 같은 페이지 집합이 있어야 하고, `changelog.md`는 영어 파일과 같아야 합니다.
- 같은 생성 블록이 같은 순서로 있어야 하고, 각 블록은 해당 언어로 렌더링되어 있어야 합니다. front matter도 같아야 합니다.
- 같은 코드 블록이 있어야 하고, 내용도 같아야 합니다.
- 같은 수준의 제목이 같은 순서로 있어야 하고, 제목 id가 같아야 합니다. 안내 상자와 탭(`!!!`, `???`, `===`)도 종류까지 같아야 합니다.
- 페이지의 문단 수와 목록 항목 수가 같아야 하고, 표는 행이 같고 각 행의 셀 수도 같아야 합니다.
- 같은 이미지가 같은 순서로 있어야 하고, 이미지마다 대체 텍스트가 있어야 합니다. 링크 대상도 같아야 합니다.
- `#fragment`로 가는 모든 링크는 해당 언어 페이지에 있는 제목으로 연결되어야 합니다.
- 본문이 번역되어 있어야 합니다. 영어 텍스트를 그대로 둔 페이지는 실패하며, 네 단어 이상의 영어 문장이 남아 있어도 실패합니다(표 안의 문장은 제외).

strict 빌드는 해당 언어에도 영어에도 없는 페이지로 가는 링크가 있으면 실패합니다.

빌드한 해당 언어의 페이지를 열어 다음 항목을 확인하세요.

- 메뉴 레이블
- 생성된 표
- 웹 생성기 페이지
