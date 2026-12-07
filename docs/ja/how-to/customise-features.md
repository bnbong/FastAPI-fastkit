# 機能をカスタマイズする

`hello` 以外のすべてのレベルで、fastkit はプロジェクトに次の機能を追加できます。

- 認証
- バックグラウンドタスク
- キャッシュ
- モニタリング
- ログ
- テスト
- マイグレーション
- ユーティリティ
- 開発ツール
- デプロイ用ファイル

どの機能にも、そのコード、設定、テストが付いてきます。機能は対話形式の質問で選ぶことも、`--feature` オプションで指定することもできます。

## カスタマイズの手順

レベルとデータベースを選んだあと、`fastkit init` は `Customise features?` と尋ねます。`y` と答えると、機能グループごとに 1 つずつ質問し、続いてパッケージマネージャーとプロジェクト情報を尋ねます。角かっこ内に表示された既定値のままでよければ、Enter キーを押してください。

次のセッションでは、以下を選んでいます。

- `layered` レベル
- SQLite
- JWT 認証
- Alembic によるマイグレーション
- ruff

`--dry-run` を付けると、何も書き込まずに結果だけを表示します。

![fastkit init --no-venv --dry-run を実行したターミナル。Authentication Options の表でオプション 1(JWT)を選び、Project summary の Features 行に選んだ機能が表示されています](../img/2.0/customise-features-dialogue.svg)

```console
$ fastkit init --no-venv --dry-run

⚡ Create a FastAPI project

Project name: shop
...
Select a level [1]: 3
...
Select database [6]: 5

Customise features? [y/N]: y

🔐 Authentication Selection
Choose your authentication strategy

                             Authentication Options
┏━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name          ┃ Description                                         ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ JWT           │ OAuth2 password flow with JWT (recommended for      │
│        │               │ APIs)                                               │
│ 2      │ OAuth2        │ OAuth2 with authlib                                 │
│ 3      │ FastAPI-Users │ Complete user management (JWT; SQL databases only)  │
│ 4      │ Session-based │ Traditional session-based authentication            │
│ 5      │ None          │ No authentication                                   │
└────────┴───────────────┴─────────────────────────────────────────────────────┘

Select authentication method [5]: 1
...
Select migration tool [2]: 1
...
Your choice (or press Enter to skip): 1
...
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
```

テストの質問の既定の答えは Coverage です。そのため、テストに別の選択肢を選ばない限り、Coverage はどの機能の組み合わせにも含まれます。

`hello` レベルでは機能を選べないので、質問は代わりに `Customise package manager and project details?` となります。

## オプションで同じことをする

どの答えにも対応するオプションがあります。`--feature AXIS=VALUE` は機能を 1 つ選び、何度でも指定できます。複数の値を受け付けるグループでは、値をカンマで区切ります(`--feature tooling=ruff,pre-commit`)。

オプションですべての質問に答えている場合、`init` は確認だけを求めます。

次のコマンドは、上のセッションと同じ選択をします。`--dry-run` を付けると、追加されるファイルとパッケージ(この例では認証のパッケージ)も一覧表示し、何も書き込みません。

```console
$ fastkit init --level layered --name shop --database SQLite --feature authentication=JWT --feature migrations=Alembic --feature tooling=ruff --dry-run
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
│   ├── auth/
...
Packages that would be installed (via uv):
...
├── pyjwt[crypto]
...
├── sqlalchemy[asyncio]
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

機能グループの名前と、それぞれの値の一覧は[レベルと機能](../reference/levels-and-features.md#features)にあります。

`--extra-package` は任意のパッケージを追加するオプションで、何度でも指定できます。`--package-manager` では pip、uv、pdm、poetry のいずれかを選びます。指定しない場合、fastkit は uv がインストールされていれば uv を、そうでなければ pip を使います。

`-y` を付けると、オプションで答えていない質問はすべて既定値のままになります。

```console
$ fastkit init --level layered --name shop --database None --feature deployment=docker-compose --extra-package httpx --package-manager pdm --dry-run -y
...
│ Features        │ Testing: Coverage; Deployment: Docker, docker-compose      │
│ Extra packages  │ httpx                                                      │
...
│ Package manager │ pdm                                                        │
...
```

## 機能どうしのルール

一部の機能は、ほかの機能に依存します。

<!-- fastkit:generated rules -->

- 「認証の `FastAPI-Users`」には、「データベースの `PostgreSQL`、`MySQL` または `SQLite`」が必要です。
- 「デプロイの `docker-compose`」を選ぶと、「デプロイの `Docker`」も選択されます。
- 「データベースの `PostgreSQL` または `MySQL`」を選ぶと、開発用の `aiosqlite` が追加されます。
- 「キャッシュの `Redis`」、「バックグラウンドタスクの `Celery` または `Dramatiq`」を選んだ場合、キャッシュとタスクキューの両方で Redis を使います(共有の依存関係)。

<!-- /fastkit:generated -->

fastkit は、何かを書き込む前にこれらのルールを確認します。ルールに反する組み合わせは拒否され、終了ステータス 1 で終了します。

```console
$ fastkit init --level layered --name shop --database MongoDB --feature authentication=FastAPI-Users --dry-run
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Authentication 'FastAPI-Users' needs a SQL database (PostgreSQL,      │
│ MySQL, SQLite), but database 'MongoDB' is selected. Choose one of those  │
│ databases, or the 'JWT' option, which works with every database.         │
╰──────────────────────────────────────────────────────────────────────────╯
```

## 機能を一覧表示する

`fastkit list-features` は、機能グループごとに表を 1 つずつ表示し、各選択肢がインストールするパッケージをエクストラ(`pyjwt[crypto]`)も含めて示します。最後に、すべてのプロジェクトに最初から備わっている機能を表示します。

![fastkit list-features を実行したターミナル。Feature Catalog パネルと、データベースと認証の表がそれぞれのパッケージとともに表示されています](../img/2.0/customise-features-list.svg)

```console
$ fastkit list-features
...
         Container deployment files
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option         ┃ Packages                 ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Docker         │ (No additional packages) │
│ docker-compose │ (No additional packages) │
└────────────────┴──────────────────────────┘

Built into every project: CORS, Pagination.
```

選んだ機能ごとに、生成された `README.md` にセクションが 1 つ作られます。そのセクションには、機能のファイルと設定が書かれ、FastAPI のドキュメントへのリンクが載っています。
