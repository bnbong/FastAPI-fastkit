# レベルまたはサンプルを選ぶ

`fastkit init` は、`main.py` 1 ファイルから本番向けの構成まで、5 つのレベルのいずれかでプロジェクトを作成します。`fastkit init --template` を使うと、代わりに 5 つのサンプルプロジェクトのいずれかをコピーします。このページでは、どれを選べばよいかを説明します。

## 目的から選ぶ

| やりたいこと | 実行するコマンド |
|---|---|
| 1 つのファイルで FastAPI を学ぶ | `fastkit init`(レベル `hello`、既定) |
| 設定を備えた小さなサービスやプロトタイプを書く | `fastkit init --level single-file` |
| ルート、CRUD、スキーマのようにレイヤーごとにコードを分ける | `fastkit init --level layered` |
| 業務領域ごとに API を拡張していく | `fastkit init --level domain` |
| データベース、アカウント、CI、Docker を備えてデプロイする | `fastkit init --level production` |
| エラーも含め、すべての応答を共通のレスポンスのエンベロープで返す例を見る | `fastkit init --template fastapi-custom-response` |
| アクセストークンとリフレッシュトークンを使う本格的なアカウント機能から始める | `fastkit init --template fastapi-auth-jwt` |
| SQLModel と Alembic をベースに作る | `fastkit init --template fastapi-sqlmodel` |
| API を MCP ツールとして AI クライアントに公開する | `fastkit init --template fastapi-mcp` |
| ツール呼び出しループを使い、Claude のチャット応答をストリーミングする | `fastkit init --template fastapi-llm-agent` |

各レベルの詳細は次のとおりです。

<!-- fastkit:generated levels -->

| レベル | 説明 | テンプレート | データベースの質問 | 最初に読むファイル |
| --- | --- | --- | --- | --- |
| `hello` | main.py 1 ファイルにエンドポイント 3 つとメモリ上のデータをまとめ、テストも付いています。 | `fastapi-hello` | なし | `main.py` を上から下まで読んでみましょう。各コメントに、その部分を説明する FastAPI チュートリアルのページへのリンクがあります。 |
| `single-file` | アプリ全体を 1 つのモジュールにまとめた構成で、設定とテストも用意しています。 | `fastapi-single-module`(プリセット `single-module`) | あり(既定値: None) | `src/main.py` を読みましょう。設定、アプリ、ルートが 1 つのモジュールにまとまっています。 |
| `layered` | ルート、CRUD、スキーマ、コア設定がレイヤーごとに分かれています。 | `fastapi-default`(プリセット `classic-layered`) | あり(既定値: None) | `src/main.py` を読み、続いて `src/api/routes/items.py`、`src/crud/items.py`、`src/schemas/items.py` を読みましょう。 |
| `domain` | ドメインごとにパッケージを 1 つ置き、その中にルーター、サービス、リポジトリを持たせます。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: None) | `src/app/main.py` を読み、続いて `src/app/domains/items/` の `router.py`、`service.py`、`repository.py` を読みましょう。 |
| `production` | ドメイン型に PostgreSQL、Alembic、JWT、CI、Docker を加えた構成です。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: PostgreSQL) | `src/app/main.py` を読み、続いて `src/app/domains/items/` を読みましょう。README.md には、選択した機能が 1 つずつ説明されています。 |

<!-- /fastkit:generated -->

5 つのサンプルの説明は[サンプルプロジェクトから始める](example-projects.md)にあります。

## レベルか `--template` か

レベルとは、出発点となるテンプレートに、その上で行う選択を加えたものです。選択できるのは、`hello` 以外のすべてのレベルでのデータベースと、カスタマイズの手順で選ぶ機能です([機能をカスタマイズする](customise-features.md))。fastkit は、選択ごとのコードをプロジェクトに書き込みます。

`--template` はテンプレートをそのままコピーします。データベースや機能のオプションは受け付けません。

```console
$ fastkit init --template fastapi-default --level layered --project-name orders
╭────────────────── Error ───────────────────╮
│ ❌ Use --template or --level, not both.    │
╰────────────────────────────────────────────╯
$ fastkit init --template fastapi-default --feature authentication=JWT --project-name orders
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ --template copies the template as it is; --feature applies to levels. │
╰──────────────────────────────────────────────────────────────────────────╯
```

`fastkit list-templates` は、すべてのテンプレートを最もシンプルなものから最も複雑なものの順に一覧表示します。最初の 4 つは、各レベルのもとになっているテンプレートです。

## 各レベルで追加されるもの

以下の一覧は、`fastkit init --level <level> --no-venv -y` だけを実行し、ほかのオプションを付けずに作成したプロジェクトをもとにしています。

- **`hello`**: `main.py`、`tests/test_main.py`、`pyproject.toml`、`requirements.txt`、`requirements-dev.txt`、`README.md`、`.gitignore` が作成されます。設定モジュールやシークレットはありません。
- **`single-file`**: アプリが `src/main.py` に移り、このファイルが設定も持ちます。`.env`(固有の `SECRET_KEY` 入り)と `.env.example`、`.gitattributes`、`tests/conftest.py` と `tests/test_config.py` が加わります。このレベル以降では、`pyproject.toml` が pytest とカバレッジの設定を持ち、開発用の依存関係に pytest-cov と ruff が含まれます。
- **`layered`**: `src/` の下にレイヤーごとのパッケージができます。`api/`(`api.py`、`deps.py`、`routes/items.py`)、`core/`(`config.py`、`pagination.py`、`responses.py`)、`crud/items.py`、`schemas/items.py` です。アイテムは `src/mocks/mock_items.json` に保存されます。`scripts/`(`format.sh`、`lint.sh`、`run-server.sh`、`test.sh`)と、アイテム API およびそのストアのテストが加わります。
- **`domain`**: コードが `src/app/` に移ります。各業務領域は `src/app/domains/` の下のパッケージになり、サンプルの `items/` には `router.py`、`service.py`、`repository.py`、`schemas.py`、`models.py` が入っています。`src/app/api/health.py` が `/health` を提供し、`src/app/db/memory.py` がアイテムをメモリ上に保持します。
- **`production`**: `domain` の構成に、PostgreSQL(`src/app/core/database.py`)、Alembic(`alembic.ini`、`alembic/`、`scripts/migrate.sh`)、JWT によるアカウント機能(`src/app/domains/auth/`)、レディネスプローブ(`src/app/features/readiness.py`)、構造化ログ(`src/app/logging_config.py`)、`Dockerfile`、`docker-compose.yml`、`.dockerignore`、`.github/workflows/test.yml` を加えたものです。

`hello` 以外のレベルのプロジェクトに共通する内容は、[生成されるプロジェクト](../reference/generated-projects.md)で説明しています。

## あとで上のレベルに移る

fastkit は、既存のプロジェクトを別のレベルに変換しません。もっと構造が欲しくなったら、次のレベルで新しいプロジェクトを作成し、そこにコードを移してください。

どのレベルでも、Next steps パネルにそのためのコマンドが表示されます。たとえば `hello` プロジェクトでは次のようになります。

```console
...
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
...
```

このような移行の一例は、[ドメイン構成とデータベースへ移行する](../learn/migrate.md)で順を追って説明しています。
