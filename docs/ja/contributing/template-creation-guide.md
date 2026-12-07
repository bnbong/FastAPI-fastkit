# テンプレートガイド

このページでは、次の内容について説明します。

- 同梱のテンプレートの構成
- カタログへの登録方法
- すべてのテンプレートが従う規約
- テンプレートに対して実行されるチェック

先に[開発環境のセットアップ](development-setup.md)に従ってリポジトリを準備してください。

## テンプレートの構成

各テンプレートは `src/fastapi_fastkit/fastapi_project_template/` の下にあるフォルダーで、テンプレート id(`fastapi-<purpose>`、たとえば `fastapi-auth-jwt`)がフォルダー名になります。

同じ場所にある `modules/` はテンプレートではありません。このフォルダーには `fastkit addroute` が書き出すファイルが入っています。

名前が `-tpl` で終わるファイルは、fastkit がテンプレートをコピーするときにこの接尾辞が取り除かれます。`src/main.py-tpl` は `src/main.py` に、`.env.example-tpl` は `.env.example` になります。

Python のファイルはすべて `.py-tpl` で終わる必要があり、`-tpl` の付かない `.py` ファイルがあると検査は失敗します。

生成時には、コピーしたファイルの中の次の 4 つのプレースホルダーが置き換えられます。

- `<project_name>`
- `<author>`
- `<author_email>`
- `<description>`

テンプレートには、少なくとも次のものが必要です。

- `README.md-tpl` と、`FastAPI` アプリケーションを作成する `main.py-tpl`(テンプレートのルート、`src/`、`src/app/` のいずれかに置きます)。
- `[project].dependencies` に `fastapi` を含む `pyproject.toml-tpl`。
- `test_*.py-tpl` のモジュールを 1 つ以上含む `tests/` フォルダー。

ほとんどのテンプレートには次のファイルも含まれています。`fastapi-default` からコピーして、テンプレートに合わせて変更してください。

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

`template-config.yml-tpl` は省略でき、検査のときにだけ読み込まれます。たとえば `requires_docker: true` を指定するとテンプレートのテストをその Docker Compose 環境の中で実行し、`app_module` はスモークテストで使うアプリケーションを指定します。このファイルが生成されたプロジェクトにコピーされることはありません。

## テンプレートをカタログに登録する

`src/fastapi_fastkit/catalog/catalog.toml` に `[[templates]]` のエントリーを追加します。エントリーの順序が、`fastkit list-templates` で表示される順序になります。

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| キー | 意味 |
| --- | --- |
| `id` | フォルダー名です。エントリーとフォルダーは過不足なく一致している必要があります。 |
| `kind` | `level`(レベルから使われる)、`example`(`fastkit init --template` で使われる)、`internal`(同梱されているが選択肢には出さない)のいずれかです。新しいサンプルプロジェクトには `example` を使います。 |
| `description` | `README.md-tpl` の最初の見出しから `# ` を除いたテキストです。 |
| `read_first` | Next steps のリストにある「最初に読む」ステップのテキストです。`level` と `example` では必須です。バッククォートで囲んだパスはすべてテンプレート内に存在する必要があります。 |
| `extend` | 「拡張する」ステップのテキストで、省略できます。 |
| `concepts` | テンプレートがコメントとして持つ `[[concepts]]` エントリーの id です。該当するものがなければ省略します。 |
| `addroute` | Next steps のリストで `fastkit addroute` を提案してはいけない場合に `false` にします。既定値は `true` です。 |

カタログのローダーは、未知のキーと未知の概念 id を受け付けません。エントリーとそのフォルダー、または README の見出しが一致しない場合は `tests/test_catalog/test_agreement.py` が失敗します。

翻訳した `description`、`read_first`、`extend` も、各言語の `src/fastapi_fastkit/catalog/i18n/<lang>.toml` オーバーレイに追加してください。すべての言語にそろうまで、オーバーレイのテストは失敗します([翻訳ガイド](translation-guide.md#catalog-overlays)を参照してください)。

## 規約

### HTTP API

業務用のルートを持つテンプレートは、[生成されるプロジェクト](../reference/generated-projects.md#http-api)で説明している API に従います。

- ルートは `settings.API_V1_PREFIX` の下に置きます。
- ルートパス直下にある `GET /health` は `{"status": "ok"}` を返します。
- リストは `limit` と `offset` を受け取って `Page[XRead]` を返します。
- 作成時は `Location` 付きの 201 を返します。
- 削除時は 204 を返します。
- `PUT` は置き換え、`PATCH` は部分更新を行います。
- 見つからない場合は 404 と `{"detail": "<Resource> not found"}` を返します。
- スキーマ名は `XCreate`、`XUpdate`、`XRead` です。

ルーターが持つのは自分のリソースのプレフィックスだけです(`APIRouter(prefix="/items", tags=["items"])`)。

テンプレートに `core/pagination.py-tpl` と `core/responses.py-tpl` を含める場合、それらは `fastapi_project_template/modules/core/` にあるファイルとまったく同じでなければなりません。リポジトリのテストがすべてのコピーを比較します。

### 設定とシークレット

- pydantic-settings を使った 1 つの設定モジュールが、環境変数と `.env` を読み込みます。`SECRET_KEY` のチェックと、公開されているサンプルのキーの一覧は `fastapi-default/src/core/config.py-tpl` からコピーしてください。`ENVIRONMENT=staging` または `production` のとき、アプリケーションは `SECRET_KEY` が未設定、公開済みのキー、または短すぎる(32 バイト未満)場合に起動を拒否します。
- プレースホルダーの値を入れた `.env.example-tpl` を含め、`.env-tpl` は決して含めません。fastkit はこのファイルから、固有の `SECRET_KEY` を入れた `.env` を作成します。
- `.gitignore-tpl` は `.env` と `.env.*` を無視し、`!.env.example` で例外として含め直します。
- `.gitattributes-tpl` は、シェルスクリプト、Docker 関連のファイル、`Makefile`、env ファイルの改行コードを LF に固定します。
- CORS のオリジンは `BACKEND_CORS_ORIGINS` からだけ取得し、`*` の場合は認証情報(credentials)を無効にします。

### 依存関係とツール

- どこでも Python 3.12 を対象にします。`requires-python = ">=3.12"`、black の `target-version = ["py312"]`、mypy の `python_version = "3.12"`、Docker のベースイメージには `python:3.12-slim` を使います。検査では最初の 3 つをチェックします。
- 実行時のパッケージは `[project].dependencies` と `requirements.txt-tpl` に、テストとリントのツールは `dev` 依存関係グループと `requirements-dev.txt-tpl` に入れます。`requirements-dev.txt-tpl` は `-r requirements.txt` で始めます。`Dockerfile-tpl` がインストールするのは `requirements.txt` だけです。`[project].dependencies` のパッケージが `requirements.txt-tpl` に欠けていると、検査は失敗します。
- `FastAPI-fastkit` を生成されたプロジェクトの依存関係に含めてはいけません。
- `managed = true` を持つ `[tool.fastapi-fastkit]` テーブルと、`description` の先頭にある `[FastAPI-fastkit templated]` は残してください。ブロックの残りの部分は、生成時に fastkit が埋めます。
- ツールの設定はすべて `pyproject.toml-tpl` に書きます(`[tool.pytest.ini_options]`、`[tool.coverage.*]`、`[tool.black]`、`[tool.isort]`、`[tool.mypy]`、`[tool.ruff]`)。`setup.cfg-tpl` や `pytest.ini-tpl` を含むテンプレートはありません。
- `fastapi-hello` 以外のすべてのテンプレートは、`fastkit init --feature tooling=ruff` が書き出すものと同じ `[tool.ruff]` ブロックを含み、生成されたプロジェクトは black、isort、`ruff check`、`ruff format --check` のすべてに通る必要があります。
- `fastapi-hello` より後のレベルのテンプレートは、`dev` グループに pytest-cov、black、isort、mypy、ruff も含み、カバレッジの設定も持っています。そのため、これらから作成したどのプロジェクトでも `pytest --cov` が動きます。

### コメント行と README のマーカー

- `main.py-tpl` と、リソースのルーターをまとめるモジュールには、`# fastkit:imports` と `# fastkit:routes` のコメント行を残します。`fastkit init` と `fastkit addroute` がその位置にコードを挿入します。
- `README.md-tpl` には、`<!-- fastkit:next-steps -->` の行をちょうど 1 つ、導入部の後で次の `##` 見出しより前に置き、前後に空行を入れます。生成時に、この行は Next steps のリストに置き換えられます。

### 概念コメント

概念コメントは、テンプレートの中で FastAPI の構成要素が最初に登場する場所で、それを説明するコメントです。コードの直前に 2 行で書きます。

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- 1 行目は 1 文で、fastkit には触れません。2 行目は URL だけを書き、その URL はカタログにある `[[concepts]]` エントリーの URL でなければなりません。どちらの行も 88 桁に収めます。
- 1 つのテンプレートが同じ概念にリンクするのは 1 回までです。`level` テンプレートでは、コメントの id がカタログの `concepts` のリストと一致する必要があります。`example` テンプレートでは、コメントの id がそのリストに含まれている必要があります。
- このブロックはコードのすぐ上に置きます。import のブロックの中や、デコレーターとその関数のあいだには置きません。
- `modules/` の下のファイルには概念コメントを書きません。

このセクションのルールはすべて `tests/test_templates/test_concept_comments.py` がチェックします。

## チェック {#checks}

### ローカルでテンプレートを検査する

`scripts/inspect-templates.py` は、テンプレートから実際のプロジェクトを(仮想環境なしで)作成し、そのプロジェクトに対して一連のチェックを実行して、最初に失敗したところで止まります。

| ステップ | チェックする内容 |
| --- | --- |
| File structure | `tests/`、`README.md-tpl`、`pyproject.toml-tpl` が存在すること。 |
| File extensions | `-tpl` の付かない `.py` ファイルがないこと。 |
| Test suite presence | `tests/` の下に `test_*.py-tpl` が 1 つ以上あること。 |
| Junk files | `.DS_Store`、`__pycache__`、`.venv`、`.pyc` などの不要なファイルがないこと。 |
| Dependencies | `fastapi` が宣言されていること。 |
| Configuration consistency | Python 3.12 への固定があること、`[project].dependencies` のパッケージが `requirements.txt-tpl` に欠けていないこと、`FastAPI-fastkit` への依存がないこと。 |
| FastAPI implementation | 生成されたプロジェクトのルート、`src/`、`src/app/` のいずれかに `main.py` があり、それが `FastAPI(...)` アプリケーションを作成すること。 |
| Placeholder substitution | 生成されたプロジェクトに `<placeholder>` が残っていないこと。 |
| Compile check | すべての Python ファイルがコンパイルできること。 |
| Template tests | 仮想環境を作成し、依存関係をインストールして `scripts/test.sh` を実行します。このスクリプトがない場合は `pytest tests/ -v` を実行します。 |
| Type check | 生成されたプロジェクトで、テンプレートの mypy の設定を使い、テストも含めて `mypy .` を実行します(`--mypy` を指定した場合のみ)。 |
| Smoke test | uvicorn でアプリケーションを起動します。`/docs` が 200 を返し、`/health` があればそれも 200 を返す必要があります。 |
| Dependency freshness | 固定されたバージョンが PyPI の最新リリースより古い場合に警告します(`--offline` を指定するとスキップします)。 |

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

テンプレートのテストには、`PATH` 上に uv が必要です。`--output` を指定しない場合、結果は `template_inspection_results.json` に書き出されます。

1 つのテンプレートで実行した例を示します。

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

`make` を使う場合は次のとおりです。

- `make inspect-templates` はすべてのテンプレートを検査します。
- `make inspect-templates-verbose` はそれに `--verbose` を加えます。
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` は指定したテンプレートだけを検査します。

変更と確認を繰り返しているあいだは、`--offline --no-smoke` を付けるとネットワークへのアクセスと最も時間のかかるステップを省けます。

!!! note "--mypy はプロジェクト自身のチェックより厳格"
    `--mypy` は、生成されたプロジェクト自身が実行するチェックより厳格です。プロジェクトの `scripts/lint.sh` は `mypy src` だけをチェックしますが、`--mypy` はテストの型もチェックします。`fastapi-domain-starter` はほかのステップにはすべて通りますが、テストに型アノテーションがないため `--mypy` では失敗します。

### リポジトリのテスト

`pytest` はテンプレートも対象にしています。`tests/test_templates/` のテストは、次のことを行います。

- すべてのテンプレートからプロジェクトを作成する
- 生成されたプロジェクトにリンターを実行する
- requirements ファイルを `pyproject.toml-tpl` と比較する
- 概念コメントと README のマーカーをチェックする

新しいテンプレートのフォルダーは、これらのテストのほとんどで自動的に対象になります。ただし、`tests/test_templates/test_template_requirements_split.py` はすべてのテンプレートを名前で列挙しているので、ここには自分のテンプレートを追加してください。

### CI では

- Template PR Inspection ワークフローは、`src/fastapi_fastkit/fastapi_project_template/` の下のファイルを変更するすべてのプルリクエストで `scripts/inspect-changed-templates.py --offline` を実行し、結果をプルリクエストにコメントします。
- Weekly Template Inspection ワークフローは、毎週水曜日の 00:00 UTC に、依存関係の鮮度チェックも含めてすべてのテンプレートを検査し、失敗したテンプレートがあれば issue を作成します。テンプレートを選んで手動で実行することもできます。
