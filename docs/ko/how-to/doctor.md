# 프로젝트 검사하고 고치기

`fastkit doctor`는 생성된 프로젝트에 최신 fastkit 템플릿에서 고쳐진 문제가 남아 있는지 검사합니다. 검사하는 문제의 예는 다음과 같습니다.

- 커밋된 `.env`
- 아직 사용 중인 예시 시크릿
- 줄 끝 문자가 CRLF인 셸 스크립트

안전하게 고칠 수 있는 문제는 요청하면 고쳐 주며, 시크릿 값은 절대 출력하지 않습니다.

fastkit을 업그레이드해도 기존 프로젝트는 바뀌지 않으므로, 업그레이드한 뒤에는 각 프로젝트에서 `doctor`를 실행하세요.

## 실행하기

프로젝트 폴더에서 `fastkit doctor`를 실행하거나, 폴더 경로를 인수로 넘기세요.

`doctor`는 검사 결과를 표로 출력합니다. 새로 만든 프로젝트에서는 모든 검사가 통과하거나 건너뜀으로 표시됩니다.

```console
$ fastkit init --level layered --name shop --no-venv -y
...
$ cd shop
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

검사가 해당되지 않는 프로젝트에서는 그 검사를 건너뜁니다. 예를 들어 `fastapi-mcp` 프로젝트가 아니면 MCP 관련 검사를 건너뜁니다. 모든 검사와 각 검사의 심각도는 [CLI 레퍼런스](../reference/cli.md#fastkit-doctor)에 정리되어 있습니다.

## 발견 사항 읽기

아래 프로젝트는 git 저장소에 넣으면서 실수로 `.env`를 커밋했고(`git add -f .env`), `scripts/test.sh`를 CRLF 줄 끝 문자로 저장했습니다.

`doctor`는 문제마다 관련 파일과 고치는 방법을 알려 주고, 이어서 검사 표와 요약을 출력합니다.

![두 가지 발견 사항이 나온 fastkit doctor 실행 화면: HIGH 아래의 env-tracked, MEDIUM 아래의 crlf-scripts, 그리고 fastkit doctor --fix를 안내하는 경고 패널이 보입니다](../img/2.0/doctor-findings.svg)

```console
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0

HIGH (1) ───────────────────────────────────────────────────────────────────────

[env-tracked] .env is committed to git
  - .env is in the git index and is pushed with every commit.
  How to fix:
    Run `git rm --cached <file>` for each file listed and commit; the file stays
...

MEDIUM (1) ─────────────────────────────────────────────────────────────────────

[crlf-scripts] Shell scripts or Dockerfiles have CRLF line endings
  - scripts/test.sh has CRLF line endings.
  How to fix:
    Convert the files to LF (the fix does) and add .gitattributes so Git keeps
    them that way. With CRLF, `bash` fails with `$'\r': command not found` and
    containers with `env: 'bash\r': No such file or directory`.
  Fixable with `fastkit doctor --fix`.
...
╭──────────────────────────────── Warning ─────────────────────────────────╮
│ ⚠️ 2 problem(s) found (1 high, 1 medium). 1 can be fixed automatically:  │
│ run `fastkit doctor --fix` to review and apply the changes.              │
╰──────────────────────────────────────────────────────────────────────────╯
```

## 안전하게 고칠 수 있는 문제 고치기

`--fix`는 적용할 변경 사항을 나열한 뒤 한 번 확인을 요청합니다. `--dry-run`(또는 `--diff`)은 변경 사항을 나열하기만 하고 아무 파일도 쓰지 않습니다.

수정이 끝나면 `doctor`는 다시 검사해서 남은 문제를 알려 줍니다. 커밋된 `.env`처럼 권고만 하는 문제는 절대 자동으로 바꾸지 않습니다.

```console
$ fastkit doctor --fix
...
Planned changes ────────────────────────────────────────────────────────────────

modify scripts/test.sh  (convert scripts/test.sh from CRLF to LF line endings)

Apply these 1 file change(s)? [y/N]: y
updated scripts/test.sh
...
╭────────────── Warning ───────────────╮
│ ⚠️ 1 problem(s) found (1 high).      │
╰──────────────────────────────────────╯
```

안내된 조치는 다음 순서로 직접 수행하세요.

1. `git rm --cached .env`를 실행합니다.
2. 커밋합니다.
3. 시크릿을 교체합니다.

그러면 다음에 실행하는 `fastkit doctor`는 `No problems found.`로 끝납니다.

## CI에서 사용하기

터미널이 없을 때 `--fix`로 파일을 쓰려면 `--yes`가 필요하고, 미리 보기만 하려면 `--dry-run`이 필요합니다. 둘 다 없으면 아무것도 바꾸지 않고 종료 상태 2로 끝납니다.

`--format json`은 스크립트에서 쓸 수 있도록 JSON 문서 하나를 출력하며, 각 필드는 `fastkit doctor --help`에서 설명합니다. 다음은 `.env`를 커밋한 프로젝트에서 출력한 요약 부분입니다.

```console
$ fastkit doctor --format json
{
  "schema_version": 1,
  "fastkit_version": "2.0.0",
...
  "summary": {
    "problems": 1,
    "fixable": 0,
...
```

CI 작업은 다음 종료 상태로 결과를 알 수 있습니다.

- 문제가 없으면(또는 모두 고쳤으면) 0
- 문제가 남아 있으면 1
- `doctor`를 실행할 수 없었으면 2

## fastkit 메타데이터가 없는 프로젝트

`doctor`는 fastkit이 `pyproject.toml`에 기록하는 `[tool.fastapi-fastkit]` 테이블을 읽습니다.

fastkit 1.4.0 이전에 생성했거나 fastkit으로 만들지 않은 프로젝트에서는 종료 상태 2로 멈추고 `--force`를 사용하라고 안내합니다. `fastkit doctor --force`는 이런 프로젝트를 검사하되, 메타데이터가 필요한 검사는 건너뜁니다.
