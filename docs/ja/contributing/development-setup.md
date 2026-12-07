# 開発環境のセットアップ

このページでは、次の内容について説明します。

- FastAPI-fastkit のリポジトリのセットアップ
- テストとチェックの実行
- コードのルール
- Web ジェネレーターを含むドキュメントのビルド
- リリースの準備

プルリクエストの進め方は、リポジトリにある `CONTRIBUTING.md` を読んでください。

## 必要なもの

- Python 3.12 以降(`requires-python = ">=3.12"`)。
- git。
- CI のワークフローが使う PDM、または uv。pip でも構いません。
- Node.js(CI はバージョン 22 を使います)。Web ジェネレーターとコマンドラインの結果を比較するときだけ必要です。

## インストール

リポジトリをクローンし、開発ツールと一緒に fastkit を編集可能モード(editable)でインストールします。

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

uv の場合は `uv sync --extra dev --group test-runtime` を実行します。

pip の場合は次のようにします。

1. 仮想環境を作成して有効化します。
2. `make dev-setup` を実行します。このコマンドは次の処理を行います。
    - pip をアップグレードする
    - `pip install -e ".[dev]"` で fastkit をインストールする
    - `requirements-docs.txt` からドキュメント用の依存関係をインストールする
    - `pre-commit install` を実行する
3. 実行時のテストには、さらに `pip install --group test-runtime`(pip 25.1 以降)を実行します。

開発ツールのバージョンは、`pyproject.toml` と 2 つのロックファイルで同じです。

- black 26.10.1
- isort 9.0.1
- mypy 2.3.1
- ruff 0.17.6

pre-commit のフックも、black、isort、mypy を同じバージョンに固定しています。

pull した後は、`pdm sync -G dev --clean`(または `uv sync --extra dev`)で環境をそろえてください。

生成したアプリケーションを起動するテストには、FastAPI とほかにいくつかのパッケージが必要です。これらは `test-runtime` 依存関係グループに含まれており、インストールされていない場合、それらのテストはスキップされます。

CI は `pdm install -G dev -G test-runtime` でこのグループをインストールします。ローカルでは次のいずれかを使えます。

- `pdm sync -G dev -G test-runtime --clean`
- `uv sync --extra dev --group test-runtime`
- `pip install --group test-runtime`(pip 25.1 以降)

## テストを実行する

リポジトリのルートで `pytest` を実行すると、テスト全体が実行されます(`testpaths = ["tests"]`)。

`extended` のマークが付いたテストは時間のかかるエンドツーエンドのテストなので、変更と確認を繰り返しているあいだは除外してください。

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` は `pytest` を実行し、`make test-coverage` はカバレッジ付き(`--cov-fail-under=80`)で実行して `htmlcov/` と `coverage.xml` を書き出します。

Test and Coverage ワークフローは、Ubuntu では Python 3.12、3.13、3.14 で、Windows では Python 3.12 と 3.14 でテストを実行します。2 つ目のジョブは、暗黙のテキストエンコーディングをエラーとして扱う設定で実行し、さらに UTF-8 ではない C ロケールでもう一度実行します。

## チェック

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

| コマンド | 内容 |
| --- | --- |
| `make format` | isort で import を並べ替え、black で整形します。 |
| `make format-check` | `make format` が何を変更するかを、実際には変更せずに表示します。 |
| `make lint` | isort と black をチェックモードで実行し、続いて `mypy src`(strict)を実行します。 |
| `make dev-check` | `make format-check`、`make lint`、`make test` を実行します。 |
| `make dev-setup` | pip を使って、開発ツール、ドキュメント用の依存関係、pre-commit のフックと一緒に fastkit をインストールします。 |
| `make help` | すべてのターゲットを一覧表示します。 |

pre-commit のフックは、同じ isort、black、mypy のコマンドに加えて、空白、ファイル末尾、YAML、TOML のチェックを実行します。

## コードのルール

- `src/fastapi_fastkit/` の下のコード(テンプレートを除く)は、テキストファイルの読み書きに `src/fastapi_fastkit/utils/textio.py` を使います。このモジュールは UTF-8 を指定し、改行コードを明示的に保持または設定します。
- `subprocess` の呼び出しには、必ず `encoding="utf-8", errors="replace"` を渡します。
- プラットフォームごとの違い(Windows での仮想環境のパス、実行ファイル、コンソールのエンコーディング、ファイルの削除)は、`src/fastapi_fastkit/utils/platform.py` を通して扱います。
- テストは Windows でも成功する必要があります。`/tmp` をハードコードせず、期待するパスを `/` で連結せず、`chmod` のテストには POSIX 以外でスキップする指定を付けます。Windows 用の分岐をテストするときは、`src/fastapi_fastkit/utils/platform.py` にある判定をパッチしてください。`os.name` は決してパッチしないでください。
- 各ファイルの改行コードはそのまま保ちます。
- 新しいコードには、振る舞いを確かめるテストを付けます。

### オプションと生成されるコード

`fastkit init` が提示するオプション、それぞれのパッケージ、オプション同士のルールは `src/fastapi_fastkit/catalog/catalog.toml` で定義されています。

新しいオプションは、このファイルの該当する機能グループと、`src/fastapi_fastkit/core/settings.py` にある対応するオプションのリストの両方に追加します。両者が一致しない場合は `tests/test_catalog/test_agreement.py` が失敗します。

機能がプロジェクトに追加するファイルは、`src/fastapi_fastkit/fragments/` の下にある Jinja2 テンプレートです。Python で組み立てた文字列は決して使いません。ディレクトリの構成と機能を追加する手順は `src/fastapi_fastkit/fragments/README.md` にまとめてあります。どのフラグメントも改行で終わります。

## ドキュメント

サイトは MkDocs と Material でビルドします。`pdm install -G docs` または `pip install -r requirements-docs.txt` でドキュメント用の依存関係をインストールし、CI と同じ方法でサイトをビルドします。

```console
$ mkdocs build --strict -d site
```

`make serve-docs` を実行すると、編集しているあいだ `http://127.0.0.1:8000/` でサイトを確認できます。`make build-docs` は `--strict` なしでビルドします。

英語のページは `docs/en/` にあり、ほかの言語については[翻訳ガイド](translation-guide.md)で説明しています。

### 生成ブロック

リファレンスの表とヘルプテキストは、ページ内の 2 つのコメント行のあいだに置かれ、カタログと CLI からレンダリングされます。

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

ブロックの中は決して編集しないでください。

カタログ、コマンドのヘルプテキスト、doctor のチェックを変更した後や、ブロック(あいだに何もない 2 つのコメント行)を追加した後は、スクリプトを実行します。

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

1 つ目のコマンドは、古くなったブロックをすべて書き直します。`--check` は古くなったブロックを一覧表示して終了ステータス 1 で終了します。どちらも `--lang ko` を付けると 1 つの言語だけを対象にします。

古くなったブロックがあるあいだは `tests/test_docs` が失敗します。

### ページのルール

`tests/test_docs` は英語のページもチェックします。

- `docs/en/` の下のすべてのページが `mkdocs.yml` の `nav` に含まれ、`nav` のすべての項目に対応するページが存在すること。
- FastAPI のドキュメントへのリンクが、カタログの概念(生成される `concepts` ブロック)のアドレスか、`tests/test_docs/test_site_structure.py` に列挙されたアドレスを使っていること。
- プルリクエストや issue の番号を書かないこと。
- 本文の段落は 50 語以内に収め、それより長い段落は分けるかリストにすること。
- どの言語でも、注記ブロックには引用符で囲んだタイトル(`!!! note "Title"`)を付け、1 ページの注記ブロックは 4 つまでにすること。

```` ```console ```` ブロックでは、各コマンドの前に `$ ` を付け、行を `# ` で始めないでください。コピーボタンはそのような行をコマンドとしてコピーしてしまいます。コメントはコマンドの後ろに書いてください。

### ページを移動または削除するとき

`scripts/mkdocs_hooks/redirects.py` の `REDIRECTS` に古いパスを追加し、値に新しいアドレスを指定します。ビルドのたびに、このフックはすべての言語で古いアドレスにページを書き出し、そのページが読者を新しいアドレスへ案内します。

`tests/test_docs/test_redirects.py` は、古いパスがページとして残っていないこと、そしてすべてのリダイレクト先が存在することをチェックします。

### Web ジェネレーターのページ

`docs/en/start/web-generator.md` のページは、Pyodide を使ってブラウザー上で fastkit を実行します。このページは `scripts/web_generator/build_assets.py` が fastkit の wheel からビルドするファイルを読み込むので、ページをプレビューする前にそれらをビルドしてください。

!!! note "Node.js と仮想環境"
    後で説明する比較には Node.js(CI は 22 を使います)が必要です。また、wheel は編集可能モードのインストールを置き換えるため、fastkit を再インストールしてもよい仮想環境が必要です。

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

続いて、ローカルサーバーで `/start/web-generator/` を開きます。

最初のビルドでは Pyodide を `.cache/web-generator` にダウンロードし、すべてのファイルを固定したチェックサムと照合します(`--no-cache` を付けるとキャッシュを使いません)。`docs/en/assets/fastkit-generator/` と `.cache/web-generator/` は git の管理対象外で、コミットされることはありません。

アセットがない場合、ページにはジェネレーターのファイルがビルドされていないというメッセージが表示されます。

ページがコマンドラインと同じプロジェクトを作成することを確かめるには、フィクスチャファイルのすべてのケースを、Node 上でページのジェネレーターに通し、インストールした wheel の `fastkit` コマンドにも通します。

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

一部のケースだけを実行するには `--only 01-hello,03-layered` を追加し(フィクスチャにある id を使います)、両方の出力を残すには `--keep DIR` を追加します。

ページからダウンロードした zip を 1 つ、その横に表示されたコマンドの結果と比較するには、`compare_with_cli.py --zip demo.zip -- init --project-name demo ...` を使います。

ビルドしたサイトをチェックするには、`mkdocs build --strict -d site` を実行してから `python scripts/web_generator/check_site.py site` を実行します。

各言語のページの文字列は `docs/js/web-generator-strings/<lang>.json` にあり、レベルと機能のテキストは `src/fastapi_fastkit/catalog/i18n/` にあるカタログのオーバーレイから取得します。すべての言語が同じキーとプレースホルダーを持っていることは `tests/test_docs` がチェックします。

CI では、`main` へのプッシュと、次のいずれかを変更するプルリクエストで Web generator ワークフローが実行されます。

- `src/`、`docs/`、`README.md`、`CHANGELOG.md`
- ドキュメントと Web ジェネレーターのスクリプト
- `pyproject.toml`、`mkdocs.yml`

このワークフローは次の処理を行います。

- wheel とアセットをビルドする
- すべてのケースをコマンドラインと比較する
- ドキュメントのサイトを strict モードでビルドする
- 7 言語すべてでページをチェックする

ドキュメントのデプロイでは、`mkdocs gh-deploy --strict` で公開する前に、同じビルドと比較をもう一度実行します。

## プルリクエスト

プルリクエストのタイトルは、`CONTRIBUTING.md` に定められたタグ(`[FEAT]`、`[FIX]`、`[DOCS]`、`[STYLE]`、`[TEST]`、`[REFACTOR]`、`[CHORE]`)で始めます。たとえば `[FIX] Fix virtual environment activation in Windows` のように書きます。

プッシュする前に `make dev-check` を実行してください。

テンプレートを変更するプルリクエストでは、[テンプレートガイド](template-creation-guide.md#checks)で説明しているテンプレートの検査も実行されます。

## リリース

1. `src/fastapi_fastkit/__init__.py` の `__version__` を設定します。パッケージのバージョンはここから読み取られます。
2. `CHANGELOG.md` に、`## vX.Y.Z` の見出しの下にリリースを追加します。各項目は 1〜2 文で書き、プルリクエストの番号や内部の関数名は書きません。
3. GitHub でリリースを公開します。すると Distribute ワークフローがリリースのタグを `src/fastapi_fastkit/__init__.py` に書き込み、PDM でパッケージをビルドして PyPI に公開します。
