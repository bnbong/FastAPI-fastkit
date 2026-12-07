# 最初の FastAPI アプリを生成する

このページでは、次のことを行います。

- `fastkit init` で小さな FastAPI アプリケーションを作成する
- `fastkit runserver` で起動する
- リクエストを送ってみる

その過程で、次のものに触れます。

- FastAPI のアプリケーションオブジェクト
- *パスオペレーション*
- uvicorn サーバー
- FastAPI が自動で用意する対話的な API ドキュメント

`hello` レベルは、`main.py` 1 ファイルで構成される `shop` というプロジェクトを作成します。このプロジェクトには、次のものが含まれます。

- エンドポイント 3 つ
- メモリ上に保持するアイテム
- エンドポイントごとのテスト

「学ぶ」コースの残りのページでもこのプロジェクトを使い続けるので、名前は `shop` のままにしてください。

!!! note "必要なもの"
    fastkit([インストール](../start/installation.md))が必要です。また、このページのコマンドを実行するには [uv](https://docs.astral.sh/uv/) も必要です。

## プロジェクトを作成する
![fastkit init を実行したターミナル。プロジェクト名 shop、Levels の表、Project summary、Next steps パネルが表示されています](../img/2.0/generate-init-dialogue.svg)

1. プロジェクトを置きたいフォルダーで `fastkit init` を実行します。
2. プロジェクト名を聞かれます。`shop` と入力します。
3. 続いて 5 つのレベルの表が表示されます。どの質問でも Enter キーを押して既定値を選んでください。既定値は次のとおりです。
    - `hello` レベルを選ぶ
    - カスタマイズはしない
    - プロジェクトの作成には「はい」と答える

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: shop
...

Select a level [1]:

Customise package manager and project details? [y/N]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
│ Level           │ hello: One main.py: 3 endpoints, in-memory data, tests.    │
│ Template        │ fastapi-hello                                              │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ (not set)                                                  │
│ Package manager │ uv                                                         │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
╭──────────────────────── Success ────────────────────────╮
│ ✨ Created 7 project files in the new folder 'shop'.    │
╰─────────────────────────────────────────────────────────╯
...
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd shop                                                                 │
│ 2. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 3. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 4. Add a resource by imitation: copy the `Item` models, `create_item`,       │
│    `read_item` and their tests, and rename them for `/users`.                │
│ 5. Read `main.py` from top to bottom: each comment links the FastAPI         │
│    tutorial page that explains it.                                           │
│ 6. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

Author 行の値は `git config` から取得されます(この例では git に作成者の名前が設定されていませんでした)。fastkit は `shop/.venv` に仮想環境を作成し、そこにパッケージをインストールしました。

Next steps パネルは、これから行う作業のリストです。プロジェクトの `README.md` には、クローンしたばかりのプロジェクトで実行する手順が書かれています。

`fastkit init --no-venv` を使うと、fastkit はファイルだけを書き出します。その場合は、git からプロジェクトをクローンしたときと同じように、あとからプロジェクトのフォルダーで `uv sync` を実行して `.venv` を作成します。

## fastkit が作成したもの

```text
shop/.gitignore
shop/README.md
shop/main.py
shop/pyproject.toml
shop/requirements-dev.txt
shop/requirements.txt
shop/tests/test_main.py
shop/uv.lock
```

アプリケーション全体が `main.py` に入っており、`tests/test_main.py` がそれをテストします。

`pyproject.toml` にはプロジェクトに必要なパッケージが書かれています。2 つの `requirements` ファイルは同じパッケージを pip 向けに列挙したもので、`uv.lock` には uv がインストールしたパッケージの正確なバージョンが記録されています。

## 実行する

`shop` フォルダーの中で実行してください(`cd shop`)。

```console
$ fastkit runserver
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

サーバーは Ctrl+C を押すまで動き続けます。また、`main.py` の変更を保存すると自動で再起動します。

fastkit を使わない場合は、`uv run uvicorn main:app --reload` で同じサーバーを起動できます。

## 試してみる
![shop アプリの /docs に表示された Swagger UI。GET /、POST /items、GET /items/{item_id} が並び、その下に Schemas セクションが表示されています](../img/2.0/generate-swagger-ui.png)

1. ブラウザーで <http://127.0.0.1:8000/docs> を開きます。このページには 3 つのエンドポイントが一覧表示されます。
2. エンドポイントのどれか 1 つをクリックします。
3. "Try it out"、"Execute" の順に押します。実際にリクエストが送られ、そのレスポンスを確認できます。

<http://127.0.0.1:8000/redoc> では、同じ API をリファレンス形式のページで確認できます。

2 つ目のターミナルからリクエストを送ることもできます。

```console
$ curl -s http://127.0.0.1:8000/
{"message":"Hello, World! Welcome to shop","docs":"/docs"}
$ curl -s "http://127.0.0.1:8000/?name=Ada"
{"message":"Hello, Ada! Welcome to shop","docs":"/docs"}
```

## 何が起きたのか

FastAPI のコードは、アプリケーションオブジェクトから始まります。これは API のすべてのエンドポイントを把握しているオブジェクトです。

`@app.get("/")` のようなデコレーターを付けた関数を *パスオペレーション* と呼びます。FastAPI は、その HTTP メソッド(GET)とパス(`/`)へのリクエストが来るとこの関数を呼び出し、戻り値を JSON に変換します。

```python title="main.py"
# `app` is the application object that uvicorn serves.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(title="shop")
# ...
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

FastAPI 自身はリクエストを待ち受けません。サーバーの役割を担うのは uvicorn です。uvicorn は HTTP 接続を受け付け、各リクエストを ASGI 経由で `app` に渡します。ASGI は、Python の Web サーバーとアプリケーションをつなぐ標準のインターフェースです。

`fastkit runserver` は uvicorn を `main:app` で起動します。これは「`main.py` の中の `app` オブジェクト」という意味です。

FastAPI は、パス、型ヒント、戻り値の型から、API の OpenAPI 定義を書き出します。これは `/openapi.json` で提供される JSON ドキュメントで、各エンドポイントとそのパラメータ、レスポンスが記載されています。

`/docs` と `/redoc` のページは、このドキュメントをもとに作られています。これらのページに表示されるのは、FastAPI がコードから読み取れる内容、つまり宣言したパス、パラメータ、モデル、ステータスコードです。

`read_item` の 404 のように、関数の中で例外として発生させるだけのレスポンスは、宣言しない限り記載されません。

## FastAPI のドキュメント

<!-- fastkit:generated concepts first-steps -->

- [最初のステップ](https://fastapi.tiangolo.com/tutorial/first-steps/)

<!-- /fastkit:generated -->

## 次へ

[コードを理解する](understand.md)では、`main.py` を上から下まで読み、失敗するリクエストも含めて各エンドポイントを試します。
