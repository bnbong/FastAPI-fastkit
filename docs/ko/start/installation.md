# 설치

fastkit은 Python으로 작성된 명령줄 도구입니다. 한 번 설치해 두면 `fastkit` 명령으로 컴퓨터 어디에서나 FastAPI 프로젝트를 만들고, 실행하고, 검사할 수 있습니다.

## 요구 사항

- **Python 3.12 이상.** `python3 --version`으로 버전을 확인하세요(Windows에서는 `py -3.12 --version`).
- **uv(선택 사항).** [uv](https://docs.astral.sh/uv/)가 설치되어 있으면 fastkit은 uv로 각 프로젝트의 가상 환경을 만들고 패키지를 설치합니다. uv가 없으면 pip을 사용합니다. `fastkit init --package-manager`로 pdm이나 Poetry(버전 2 이상)를 고를 수도 있습니다.

## pip으로 설치하기

가상 환경은 자체 Python과 패키지를 가진 폴더입니다. 그래서 가상 환경에 설치한 도구는 시스템의 다른 부분과 섞이지 않습니다.

가상 환경을 만들고 활성화한 다음, 그 안에 fastkit을 설치하세요.

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

이 가상 환경이 활성화되어 있는 동안 `fastkit` 명령을 사용할 수 있습니다.

나중에 업그레이드하려면 같은 가상 환경에서 `pip install -U fastapi-fastkit`을 실행하세요.

## uv로 설치하기

`uv tool install`은 fastkit을 전용 환경에 설치하고 `fastkit` 명령을 `PATH`에 추가합니다. 따라서 따로 활성화할 필요가 없습니다.

```console
$ uv tool install fastapi-fastkit
```

uv가 도구 디렉터리가 `PATH`에 없다는 경고를 출력하면 `uv tool update-shell`을 실행하고 터미널을 새로 여세요.

나중에 업그레이드하려면 `uv tool upgrade fastapi-fastkit`을 실행합니다.

## 설치 확인하기

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help`는 모든 명령을 나열하고, 마지막에 처음 사용할 명령들을 보여 줍니다.

```console
$ fastkit --help
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.
...
  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

각 명령과 옵션은 [CLI 레퍼런스](../reference/cli.md)에서 설명합니다.

## 설치하지 않고 사용하기

[웹 생성기](web-generator.md)는 같은 프로젝트 생성기를 브라우저에서 실행하고, 만든 프로젝트를 zip 파일로 내려받게 해 줍니다. 다만 프로젝트를 실행하려면 여전히 컴퓨터에 Python이 있어야 합니다.

## 다음 단계

[첫 FastAPI 앱 생성하기](../learn/generate.md)에서 프로젝트를 만들고 실행해 봅니다.
