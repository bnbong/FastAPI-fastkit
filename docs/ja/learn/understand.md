# コードを理解する

このページでは、[アプリを生成する](generate.md)で作成した `shop` プロジェクトの `main.py` を読み、各エンドポイントに正しいリクエストと誤ったリクエストを送ります。

このページでは、次のことを学びます。

- FastAPI がクエリパラメータ、パスパラメータ、JSON のリクエストボディをどのように読み取るのか
- それらをどう検証し、誤りがあるときにどのように 422 を返すのか
- レスポンスモデルとステータスコードがレスポンスをどう形作るのか
- `HTTPException` がどのようにエラーを返すのか
- `async def` をいつ書くべきか

## main.py の読み方

`main.py` は上から下へ順に読んでください。ファイルの中で FastAPI の考え方が初めて使われる箇所には、それを説明する 1〜2 行のコメントがあり、その末尾に FastAPI チュートリアルの該当ページへのリンクがあります。

どの考え方にも、コメントは 1 回しか付けていません。そのため、後に出てくるエンドポイントが同じことをしていても、そこにはコメントがありません。

実際に手を動かすには、次の手順に従ってください。

1. プロジェクトのフォルダーで `fastkit runserver` を実行して、サーバーを起動します。
2. 2 つ目のターミナルから以下のリクエストを送ります。

!!! note "同じ ID にするには再起動する"
    アイテムはメモリ上に保持されるので、すでに `/docs` でアイテムを作成した場合は、先にサーバーを再起動してください。再起動しないと ID が以下の例と異なるため、POST が返した ID を使うことになります。

<http://127.0.0.1:8000/docs> の "Try it out" から同じリクエストを送ることもできます。

## アプリとモデル

pydantic モデルは、JSON オブジェクトのフィールドとその型を属性として宣言するクラスです。FastAPI はこれを使って、リクエストボディを読み取り、検証し、Python オブジェクトに変換します。`Field(...)` は制約を加えます。この例では、名前は 1〜100 文字、価格は 0 より大きい値という制約です。

```python title="main.py"
app = FastAPI(title="shop")


# An argument typed with a pydantic model (`item: Item`) is the validated JSON body.
# https://fastapi.tiangolo.com/tutorial/body/
class Item(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: float = Field(gt=0)
    description: str | None = None


# The return type of an endpoint is its response model: it shapes the output.
# https://fastapi.tiangolo.com/tutorial/response-model/
class StoredItem(Item):
    id: int


items: dict[int, StoredItem] = {}
```

`StoredItem` は、`Item` に `id` を加えたものです。クライアントは `Item` を送り、API は `StoredItem` を返します。

`items` はアイテムをメモリ上に保持するただの辞書なので、サーバーを再起動するとアイテムは消えます。

## クエリパラメータ

クエリパラメータは、`/?name=Ada` のように URL の `?` の後に続く `key=value` の組です。

FastAPI では、`str` や `int` のような単純な型の引数のうち、パスに含まれないものは既定でクエリパラメータになります。一方、型が pydantic モデルの引数は、次のセクションで説明するようにリクエストボディから読み取られます。

`Query(...)` は制約を加え、既定値(`"World"`)があることでこのパラメータは省略可能になります。

```python title="main.py"
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

空の名前は `min_length=1` の制約に違反します。FastAPI は関数を実行する前にリクエストを拒否し、422 Unprocessable Entity を返します。

レスポンスボディの `loc` は問題の場所(クエリパラメータ `name`)を、`msg` は問題の内容を示します。

```console
$ curl -s -i "http://127.0.0.1:8000/?name="
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"string_too_short","loc":["query","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

## リクエストボディとステータスコード

引数の型が pydantic モデルの場合、FastAPI はその引数をリクエストの JSON ボディから読み取ります。

戻り値の型である `StoredItem` は *レスポンスモデル* です。FastAPI はレスポンスモデルを次のことに使います。

- 返されたオブジェクトをレスポンスモデルと照らし合わせて検証する
- そのフィールドだけを送信する
- `/docs` に記載する

`status_code=status.HTTP_201_CREATED` は、既定の 200 を 201 Created に置き換えます。201 は、リクエストによって何かが作成されたときによく使われるステータスです。

```python title="main.py"
# `status_code` sets the status of a successful response: 201 Created.
# https://fastapi.tiangolo.com/tutorial/response-status-code/
@app.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(item: Item) -> StoredItem:
    stored = StoredItem(id=len(items) + 1, **item.model_dump())
    items[stored.id] = stored
    return stored
```

アイテムを作成します。

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Hammer", "price": 9.5}'
HTTP/1.1 201 Created
...
{"name":"Hammer","price":9.5,"description":null,"id":1}
```

リクエストボディに `description` がなかったので、その値はモデルの既定値である `null`(Python の `None`)になります。

負の価格は `Field(gt=0)` に違反し、422 のレスポンスボディはボディ内の `price` を指し示します。

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Saw", "price": -1}'
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"greater_than","loc":["body","price"],"msg":"Input should be greater than 0","input":-1,"ctx":{"gt":0.0}}]}
```

![ボディ {"name": "Hammer", "price": 9.5} で POST /items を実行した後の Swagger UI。curl コマンドと、ID が付いた新しいアイテムを返す 201 レスポンスが表示されています](../img/2.0/understand-post-201.png)

![価格を -1 にして POST /items を実行した後の Swagger UI。価格は 0 より大きくなければならないと detail に書かれた 422 レスポンスが表示されています](../img/2.0/understand-post-422.png)

## パスパラメータとエラー

パスパラメータはパスそのものの一部で、デコレーターの中では `{item_id}` のように書きます。FastAPI はこれを同じ名前の関数の引数に渡し、宣言された型である `int` に変換します。

その ID のアイテムがない場合、関数は `HTTPException` を発生させます。FastAPI はリクエストの処理をそこで打ち切り、指定されたステータスと `detail` を返します。

```python title="main.py"
# `{item_id}` in the path arrives as an argument, converted to `int`.
# https://fastapi.tiangolo.com/tutorial/path-params/
@app.get("/items/{item_id}")
async def read_item(item_id: int) -> StoredItem:
    if item_id not in items:
        # HTTPException stops the request and answers with an error status.
        # https://fastapi.tiangolo.com/tutorial/handling-errors/
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Item not found")
    return items[item_id]
```

続いて、ID を指定してアイテムを読み取ります。

```console
$ curl -s http://127.0.0.1:8000/items/1
{"name":"Hammer","price":9.5,"description":null,"id":1}
$ curl -s -i http://127.0.0.1:8000/items/99
HTTP/1.1 404 Not Found
...
{"detail":"Item not found"}
$ curl -s -i http://127.0.0.1:8000/items/abc
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"int_parsing","loc":["path","item_id"],"msg":"Input should be a valid integer, unable to parse string as an integer","input":"abc"}]}
```

`abc` は整数ではないので、FastAPI は `read_item` を呼び出さずに 422 を返します。`item_id` を自分で変換したり検証したりする必要はまったくありません。

## async def と def

`main.py` のエンドポイントは、すべて `async def` の関数です。`async def` の中では、非同期のデータベースドライバーや HTTP クライアントのような、ほかの非同期コードを `await` できます。あるリクエストが待っている間、サーバーはほかのリクエストを処理します。

ここでのエンドポイントは辞書を読み書きするだけなので、待つことはありません。

ブロッキングするライブラリ(`await` を使わないもの)を呼び出すエンドポイントには、通常の `def` を使ってください。そうすると FastAPI はそのエンドポイントをスレッドプールで実行するので、ほかのリクエストの処理が止まりません。

## FastAPI のドキュメント

<!-- fastkit:generated concepts query-parameters,request-body,response-model,status-codes,path-parameters,handling-errors,async -->

- [クエリパラメータ](https://fastapi.tiangolo.com/tutorial/query-params/)
- [リクエストボディ](https://fastapi.tiangolo.com/tutorial/body/)
- [レスポンスモデル](https://fastapi.tiangolo.com/tutorial/response-model/)
- [レスポンスステータスコード](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [パスパラメータ](https://fastapi.tiangolo.com/tutorial/path-params/)
- [エラーハンドリング](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [並行処理と async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## 次へ

[アプリを拡張する](extend.md)では、`/users` リソースを追加します。最初は手作業で、次に `layered` レベルのプロジェクトと `fastkit addroute` を使って追加します。
