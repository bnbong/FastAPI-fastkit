# Den Code verstehen

Auf dieser Seite liest du die `main.py` des Projekts `shop`, das du auf der Seite [Deine erste FastAPI-Anwendung erzeugen](generate.md) angelegt hast, und sendest jedem Endpunkt gültige und ungültige Requests.

Du lernst:

- wie FastAPI Query-Parameter, Pfad-Parameter und einen JSON-Requestbody liest
- wie es sie validiert und mit 422 antwortet, wenn sie falsch sind
- wie ein Responsemodell und ein Statuscode die Response formen
- wie `HTTPException` einen Fehler zurückgibt
- wann du `async def` schreibst

## So liest du main.py

Lies `main.py` von oben nach unten. Wenn die Datei ein Konzept von FastAPI zum ersten Mal verwendet, erklärt es ein Kommentar von ein bis zwei Zeilen, der mit dem Link auf die passende Seite des FastAPI-Tutorials endet.

Jedes Konzept wird nur einmal kommentiert, daher hat ein späterer Endpunkt, der dasselbe tut, keinen Kommentar.

So machst du mit:

1. Starte den Server im Projektordner mit `fastkit runserver`.
2. Sende die folgenden Requests aus einem zweiten Terminal.

!!! note "Neu starten, um dieselben IDs zu erhalten"
    Die Items liegen im Arbeitsspeicher. Falls du in `/docs` schon Items angelegt hast, starte den Server deshalb zuerst neu. Tust du das nicht, weichen deine IDs von den hier gezeigten ab, und du verwendest die ID, die dein POST zurückgegeben hat.

Dieselben Requests kannst du auch unter <http://127.0.0.1:8000/docs> mit „Try it out“ senden.

## Die Anwendung und die Modelle

Ein Pydantic-Modell ist eine Klasse, deren Attribute die Felder eines JSON-Objekts und deren Typen deklarieren. FastAPI verwendet es, um einen Requestbody zu lesen, zu prüfen und in ein Python-Objekt umzuwandeln. `Field(...)` fügt Grenzen hinzu: hier einen Namen mit 1 bis 100 Zeichen und einen Preis über 0.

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

`StoredItem` ist ein `Item` mit einer `id`: Der Client sendet ein `Item`, und die API antwortet mit einem `StoredItem`.

`items` ist ein gewöhnliches Dictionary, das die Items im Arbeitsspeicher hält. Deshalb sind sie nach einem Neustart des Servers verschwunden.

## Query-Parameter

Ein Query-Parameter ist ein Paar `key=value` nach dem `?` einer URL, wie in `/?name=Ada`.

In FastAPI ist ein Argument mit einem einfachen Typ wie `str` oder `int`, das nicht zum Pfad gehört, standardmäßig ein Query-Parameter. Ein Argument, dessen Typ ein Pydantic-Modell ist, wird dagegen aus dem Requestbody gelesen, wie der nächste Abschnitt zeigt.

`Query(...)` fügt Grenzen hinzu, und der Defaultwert (`"World"`) macht den Parameter optional.

```python title="main.py"
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

Ein leerer Name verletzt die Grenze `min_length=1`. FastAPI lehnt den Request ab, bevor deine Funktion läuft, und antwortet mit 422 Unprocessable Entity.

Der Body sagt, wo das Problem liegt (`loc`: der Query-Parameter `name`), und was falsch ist (`msg`):

```console
$ curl -s -i "http://127.0.0.1:8000/?name="
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"string_too_short","loc":["query","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

## Requestbody und Statuscodes

Ist der Typ eines Arguments ein Pydantic-Modell, liest FastAPI es aus dem JSON-Body des Requests.

Der Rückgabetyp `StoredItem` ist das *Responsemodell*. FastAPI verwendet es, um:

- das zurückgegebene Objekt dagegen zu prüfen
- nur dessen Felder zu senden
- es unter `/docs` zu dokumentieren

`status_code=status.HTTP_201_CREATED` ersetzt den Default-Statuscode 200 durch 201 Created, den üblichen Status, wenn ein Request etwas anlegt.

```python title="main.py"
# `status_code` sets the status of a successful response: 201 Created.
# https://fastapi.tiangolo.com/tutorial/response-status-code/
@app.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(item: Item) -> StoredItem:
    stored = StoredItem(id=len(items) + 1, **item.model_dump())
    items[stored.id] = stored
    return stored
```

Lege ein Item an:

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Hammer", "price": 9.5}'
HTTP/1.1 201 Created
...
{"name":"Hammer","price":9.5,"description":null,"id":1}
```

Der Body hat `description` weggelassen, daher ist das Feld `null` (in Python `None`), der Defaultwert im Modell.

Ein negativer Preis verletzt `Field(gt=0)`, und der Body der Response mit Status 422 verweist auf das Feld `price` im Requestbody:

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Saw", "price": -1}'
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"greater_than","loc":["body","price"],"msg":"Input should be greater than 0","input":-1,"ctx":{"gt":0.0}}]}
```

![Swagger UI nach dem Ausführen von POST /items mit dem Body {"name": "Hammer", "price": 9.5}: der curl-Befehl und die Response mit Status 201, dem neuen Item und seiner ID](../img/2.0/understand-post-201.png)

![Swagger UI nach dem Ausführen von POST /items mit einem Preis von -1: die Response mit Status 422, deren detail besagt, dass der Preis größer als 0 sein muss](../img/2.0/understand-post-422.png)

## Pfad-Parameter und Fehler

Ein Pfad-Parameter ist ein Teil des Pfades selbst und wird im Dekorator als `{item_id}` geschrieben. FastAPI übergibt ihn an das gleichnamige Argument der Funktion und wandelt ihn in den deklarierten Typ `int` um.

Hat kein Item diese ID, löst die Funktion `HTTPException` aus: FastAPI bricht den Request an dieser Stelle ab und antwortet mit dem Status und dem `detail`, die du angegeben hast.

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

Lies danach Items über ihre ID:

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

`abc` ist keine ganze Zahl, daher antwortet FastAPI mit 422, ohne `read_item` aufzurufen. Du musst `item_id` nie selbst umwandeln oder prüfen.

## async def oder def

Jeder Endpunkt in `main.py` ist eine `async def`-Funktion. Innerhalb von `async def` kannst du mit `await` auf anderen asynchronen Code warten, etwa auf einen asynchronen Datenbanktreiber oder HTTP-Client, und der Server bearbeitet andere Requests, während einer wartet.

Diese Endpunkte lesen und schreiben nur ein Dictionary, sie warten also nie.

Verwende ein einfaches `def`, wenn ein Endpunkt eine blockierende Bibliothek aufruft (eine ohne `await`): FastAPI führt ihn dann in einem Threadpool aus, damit er die anderen Requests nicht aufhält.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts query-parameters,request-body,response-model,status-codes,path-parameters,handling-errors,async -->

- [Query-Parameter](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Requestbody](https://fastapi.tiangolo.com/tutorial/body/)
- [Responsemodell – Rückgabetyp](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Response-Statuscode](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Pfad-Parameter](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Fehler behandeln](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Nebenläufigkeit und async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## Weiter

Auf der Seite [Die Anwendung erweitern](extend.md) fügst du eine Ressource `/users` hinzu, zuerst von Hand und dann mit einem Projekt der Stufe `layered` und `fastkit addroute`.
