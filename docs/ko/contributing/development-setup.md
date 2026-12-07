# 개발 환경 설정

이 페이지에서는 다음 내용을 설명합니다.

- FastAPI-fastkit 저장소를 설정하는 방법
- 테스트와 검사를 실행하는 방법
- 코드 규칙을 지키는 방법
- 웹 생성기를 포함해 문서를 빌드하는 방법
- 릴리스를 준비하는 방법

풀 리퀘스트 절차는 저장소에 있는 `CONTRIBUTING.md`를 읽어 보세요.

## 요구 사항

- Python 3.12 이상(`requires-python = ">=3.12"`)이 필요합니다.
- git이 필요합니다.
- PDM이나 uv가 필요합니다(CI 워크플로는 PDM을 사용합니다). pip로도 작업할 수 있습니다.
- Node.js(CI는 22 버전을 사용합니다)는 웹 생성기의 결과를 명령줄의 결과와 비교할 때만 필요합니다.

## 설치

저장소를 클론하고, 개발 도구와 함께 fastkit을 편집 가능 모드(editable mode)로 설치합니다.

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

uv를 사용한다면 `uv sync --extra dev --group test-runtime`을 실행합니다.

pip를 사용한다면 다음 단계를 따릅니다.

1. 가상 환경을 만들어 활성화합니다.
2. `make dev-setup`을 실행합니다. 이 명령이 하는 일은 다음과 같습니다.
    - pip를 업그레이드합니다.
    - `pip install -e ".[dev]"`로 fastkit을 설치합니다.
    - `requirements-docs.txt`에 적힌 문서 의존성을 설치합니다.
    - `pre-commit install`을 실행합니다.
3. 런타임 테스트까지 실행하려면 `pip install --group test-runtime`(pip 25.1 이상)도 실행합니다.

개발 도구의 버전은 `pyproject.toml`과 두 잠금 파일에서 모두 같습니다. 각 도구의 버전은 다음과 같습니다.

- black 26.10.1
- isort 9.0.1
- mypy 2.3.1
- ruff 0.17.6

pre-commit 훅도 black, isort, mypy를 같은 버전으로 고정합니다.

최신 변경 사항을 받아 온 뒤에는 `pdm sync -G dev --clean`(또는 `uv sync --extra dev`)으로 내 환경을 저장소와 맞추세요.

생성된 애플리케이션을 실제로 실행하는 테스트에는 FastAPI와 몇 가지 패키지가 더 필요합니다. 이 패키지들은 `test-runtime` 의존성 그룹에 들어 있으며, 설치하지 않으면 해당 테스트는 건너뜁니다.

CI는 `pdm install -G dev -G test-runtime`으로 이 그룹을 설치합니다. 로컬에서는 다음 명령 중 하나를 사용할 수 있습니다.

- `pdm sync -G dev -G test-runtime --clean`
- `uv sync --extra dev --group test-runtime`
- `pip install --group test-runtime`(pip 25.1 이상)

## 테스트 실행

저장소 루트에서 `pytest`를 실행하면 전체 테스트 스위트가 실행됩니다(`testpaths = ["tests"]`).

`extended` 마커가 붙은 테스트는 시간이 오래 걸리는 엔드 투 엔드 테스트이므로, 코드를 고치면서 반복해서 실행할 때는 제외하세요.

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test`는 `pytest`를 실행하고, `make test-coverage`는 커버리지를 측정하면서(`--cov-fail-under=80`) 실행한 다음 `htmlcov/`와 `coverage.xml`을 만듭니다.

Test and Coverage 워크플로는 Ubuntu에서 Python 3.12, 3.13, 3.14로, Windows에서 Python 3.12, 3.14로 테스트 스위트를 실행합니다. 두 번째 작업(job)은 암묵적인 텍스트 인코딩을 오류로 바꾼 상태에서 한 번 실행하고, UTF-8이 아닌 C 로케일에서 한 번 더 실행합니다.

## 검사

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| 명령 | 하는 일 |
| --- | --- |
| `make format` | isort로 import를 정렬하고 black으로 코드를 포맷합니다. |
| `make format-check` | `make format`이 바꿀 내용을 실제로 바꾸지 않고 보여 줍니다. |
| `make lint` | isort와 black을 검사 모드로 실행한 다음 `mypy src`(strict)를 실행합니다. |
| `make dev-check` | `make format-check`, `make lint`, `make test`를 차례로 실행합니다. |
| `make dev-setup` | pip로 fastkit과 개발 도구, 문서 의존성, pre-commit 훅을 설치합니다. |
| `make help` | 모든 타깃을 나열합니다. |

pre-commit 훅은 같은 isort, black, mypy 명령을 실행하고, 그 밖에 공백, 파일 끝, YAML, TOML도 검사합니다.

## 코드 규칙

- `src/fastapi_fastkit/` 아래의 코드(템플릿 제외)는 텍스트 파일을 `src/fastapi_fastkit/utils/textio.py`를 거쳐 읽고 씁니다. 이 모듈은 UTF-8을 지정하고, 줄 끝 문자를 명시적으로 유지하거나 설정합니다.
- 모든 `subprocess` 호출에는 `encoding="utf-8", errors="replace"`를 전달합니다.
- 플랫폼 간 차이(가상 환경의 Windows 경로, 실행 파일, 콘솔 인코딩, 파일 삭제)는 `src/fastapi_fastkit/utils/platform.py`를 거쳐 처리합니다.
- 테스트는 Windows에서도 통과해야 합니다. `/tmp`를 하드코딩하지 말고, 기대하는 경로를 `/`로 이어 붙이지 말고, `chmod` 테스트는 POSIX에서만 실행되도록 건너뛰기 조건을 붙이세요. Windows 분기를 테스트하려면 `src/fastapi_fastkit/utils/platform.py`의 검사 함수를 패치하고, `os.name`은 절대 패치하지 마세요.
- 각 파일의 줄 끝 문자를 바꾸지 말고 그대로 유지하세요.
- 새 코드에는 동작을 검증하는 테스트를 함께 추가합니다.

### 옵션과 생성 코드

`fastkit init`이 제공하는 옵션과 그 패키지, 옵션 사이의 규칙은 `src/fastapi_fastkit/catalog/catalog.toml`에서 가져옵니다.

새 옵션은 이 파일에서 해당 기능 그룹에 추가하고, `src/fastapi_fastkit/core/settings.py`의 대응하는 옵션 목록에도 추가합니다. 두 곳이 서로 다르면 `tests/test_catalog/test_agreement.py`가 실패합니다.

기능이 프로젝트에 추가하는 파일은 `src/fastapi_fastkit/fragments/` 아래의 Jinja2 템플릿이며, Python 코드에서 문자열을 조립해 만들지 않습니다. 디렉터리 구성과 기능을 추가하는 단계는 `src/fastapi_fastkit/fragments/README.md`에 정리되어 있습니다. 모든 프래그먼트는 줄바꿈 문자로 끝나야 합니다.

## 문서

이 사이트는 MkDocs와 Material로 빌드합니다. `pdm install -G docs` 또는 `pip install -r requirements-docs.txt`로 문서 의존성을 설치한 다음, CI와 같은 방식으로 사이트를 빌드합니다.

```console
$ mkdocs build --strict -d site
```

문서를 편집하는 동안에는 `make serve-docs`가 `http://127.0.0.1:8000/`에서 사이트를 제공합니다. `make build-docs`는 `--strict` 없이 빌드합니다.

영어 페이지는 `docs/en/`에 있으며, 다른 언어는 [번역 가이드](translation-guide.md)에서 다룹니다.

### 생성 블록

레퍼런스 표와 도움말 텍스트는 페이지 안에서 두 주석 줄 사이에 들어 있으며, 카탈로그와 CLI를 바탕으로 렌더링됩니다.

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

블록 안의 내용은 절대 직접 수정하지 마세요.

카탈로그나 명령의 도움말 텍스트, doctor 검사를 바꾼 뒤에, 또는 블록을 새로 추가한 뒤에(두 주석 줄만 쓰고 그 사이는 비워 둡니다) 스크립트를 실행합니다.

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

첫 번째 명령은 최신 상태가 아닌 블록을 모두 다시 씁니다. `--check`는 그런 블록을 나열하고 상태 코드 1로 종료합니다. 두 명령 모두 `--lang ko`를 붙이면 한 언어만 처리합니다.

최신 상태가 아닌 블록이 남아 있으면 `tests/test_docs`가 실패합니다.

### 페이지 규칙

`tests/test_docs`는 영어 페이지도 검사합니다.

- `docs/en/` 아래의 모든 페이지가 `mkdocs.yml`의 `nav`에 들어 있고, `nav`의 모든 항목에 해당하는 페이지가 있어야 합니다.
- FastAPI 문서로 가는 링크는 카탈로그 개념의 주소(생성된 `concepts` 블록)나 `tests/test_docs/test_site_structure.py`에 나열된 주소를 사용해야 합니다.
- 풀 리퀘스트 번호나 이슈 번호를 적지 않습니다.
- 본문 문단은 50단어를 넘지 않아야 하며, 더 긴 문단은 나누거나 목록으로 바꿔야 합니다.
- 모든 언어에서 각 안내 상자에는 따옴표로 감싼 제목(`!!! note "Title"`)이 있어야 하고, 한 페이지에는 안내 상자를 네 개까지만 둘 수 있습니다.

각 ```` ```console ```` 블록에서는 명령 앞에 `$ `를 붙이고, 줄을 `# `로 시작하지 마세요. 복사 버튼은 그런 줄을 명령으로 복사합니다. 주석은 명령 뒤에 적으세요.

### 페이지를 옮기거나 삭제할 때

`scripts/mkdocs_hooks/redirects.py`의 `REDIRECTS`에 이전 경로를 추가하고, 새 주소를 값으로 지정합니다. 빌드할 때마다 이 훅은 모든 언어에서 이전 주소에 페이지를 하나씩 만들고, 그 페이지는 독자를 새 주소로 보냅니다.

`tests/test_docs/test_redirects.py`는 이전 경로에 페이지가 남아 있지 않은지, 그리고 모든 대상 주소가 실제로 있는지 검사합니다.

### 웹 생성기 페이지

`docs/en/start/web-generator.md` 페이지는 Pyodide로 브라우저에서 fastkit을 실행합니다. 이 페이지는 `scripts/web_generator/build_assets.py`가 fastkit 휠로 빌드한 파일을 불러오므로, 페이지를 미리 보기 전에 이 파일들을 빌드해야 합니다.

!!! note "Node.js와 가상 환경"
    아래의 비교 작업에는 Node.js(CI는 22 버전을 사용합니다)가 필요합니다. 또한 휠이 편집 가능 모드 설치를 대체하므로, fastkit을 다시 설치해도 되는 가상 환경이 필요합니다.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

그런 다음 로컬 서버에서 `/start/web-generator/`를 엽니다.

처음 빌드할 때는 Pyodide를 `.cache/web-generator`에 내려받고, 모든 파일을 고정된 체크섬과 대조합니다(`--no-cache`를 붙이면 캐시를 사용하지 않습니다). `docs/en/assets/fastkit-generator/`와 `.cache/web-generator/`는 git이 무시하는 경로이므로 커밋하지 않습니다.

에셋이 없으면 페이지에는 생성기 파일이 빌드되지 않았다는 메시지가 표시됩니다.

페이지가 명령줄과 같은 프로젝트를 만드는지 확인하려면, 픽스처 파일의 모든 케이스를 Node에서 페이지의 생성기로 한 번, 설치한 휠의 `fastkit` 명령으로 한 번 실행합니다.

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

일부 케이스만 실행하려면 `--only 01-hello,03-layered`를 추가하고(픽스처에 있는 id를 사용합니다), 두 출력을 모두 남기려면 `--keep DIR`을 추가합니다.

페이지에서 내려받은 zip 하나를 그 옆에 표시된 명령과 비교하려면 `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`를 사용합니다.

빌드한 사이트를 검사하려면 `mkdocs build --strict -d site`를 실행한 다음 `python scripts/web_generator/check_site.py site`를 실행합니다.

언어별 페이지 문자열은 `docs/js/web-generator-strings/<lang>.json`에 있고, 레벨과 기능의 텍스트는 `src/fastapi_fastkit/catalog/i18n/`의 카탈로그 오버레이에서 가져옵니다. `tests/test_docs`는 모든 언어의 키와 플레이스홀더가 같은지 검사합니다.

CI의 Web generator 워크플로는 `main`에 대한 푸시와, 다음 중 하나를 바꾸는 풀 리퀘스트에서 실행됩니다.

- `src/`, `docs/`, `README.md` 또는 `CHANGELOG.md`
- 문서 스크립트와 웹 생성기 스크립트
- `pyproject.toml` 또는 `mkdocs.yml`

이 워크플로가 하는 일은 다음과 같습니다.

- 휠과 에셋을 빌드합니다.
- 모든 케이스를 명령줄의 결과와 비교합니다.
- 문서 사이트를 strict 모드로 빌드합니다.
- 일곱 개 언어의 페이지를 모두 검사합니다.

문서 배포 작업도 빌드와 비교를 다시 실행한 뒤에 `mkdocs gh-deploy --strict`로 사이트를 게시합니다.

## 풀 리퀘스트

풀 리퀘스트 제목은 `CONTRIBUTING.md`에 정한 태그 중 하나로 시작합니다. 태그는 `[FEAT]`, `[FIX]`, `[DOCS]`, `[STYLE]`, `[TEST]`, `[REFACTOR]`, `[CHORE]`이며, 예를 들면 `[FIX] Fix virtual environment activation in Windows`와 같이 씁니다.

푸시하기 전에 `make dev-check`를 실행하세요.

템플릿을 바꾸는 풀 리퀘스트에서는 [템플릿 가이드](template-creation-guide.md#checks)에서 설명하는 템플릿 검사도 실행됩니다.

## 릴리스

1. `src/fastapi_fastkit/__init__.py`에서 `__version__`을 설정합니다. 패키지 버전은 이 값에서 읽습니다.
2. `CHANGELOG.md`에 `## vX.Y.Z` 제목을 달아 릴리스를 추가합니다. 각 항목은 한두 문장으로 쓰고, 풀 리퀘스트 번호와 내부 함수 이름은 적지 않습니다.
3. GitHub 릴리스를 게시합니다. 그러면 Distribute 워크플로가 릴리스 태그를 `src/fastapi_fastkit/__init__.py`에 기록하고, PDM으로 패키지를 빌드해 PyPI에 게시합니다.
