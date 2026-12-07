# Entiende el código

Esta página lee el `main.py` del proyecto `shop` de [Genera tu primera aplicación FastAPI](generate.md) y envía a cada endpoint requests correctos e incorrectos.

Aprendes:

- cómo lee FastAPI los parámetros de query, los parámetros de path y un request body en JSON
- cómo los valida y responde con un 422 cuando son incorrectos
- cómo dan forma al response un modelo de response y un código de estado
- cómo devuelve un error `HTTPException`
- cuándo conviene escribir `async def`

## Cómo leer main.py

Lee `main.py` de principio a fin. La primera vez que el archivo usa una idea de FastAPI, un comentario de una o dos líneas la explica y termina con el enlace a la página del tutorial de FastAPI que trata esa idea.

Cada idea se comenta una sola vez, así que un endpoint posterior que hace lo mismo no lleva comentario.

Para seguir los pasos:

1. Inicia el servidor en la carpeta del proyecto con `fastkit runserver`.
2. Envía los requests de abajo desde una segunda terminal.

!!! note "Reinicia para obtener los mismos ids"
    Los ítems viven en memoria, así que, si ya creaste ítems en `/docs`, reinicia primero el servidor. Si no lo reinicias, tus ids serán distintos de los de abajo y tendrás que usar el id que devolvió tu POST.

También puedes enviar los mismos requests desde <http://127.0.0.1:8000/docs> con «Try it out».

## La aplicación y los modelos

Un modelo de pydantic es una clase cuyos atributos declaran los campos de un objeto JSON y sus tipos. FastAPI lo usa para leer el body de un request, comprobarlo y convertirlo en un objeto de Python. `Field(...)` añade límites: aquí, un nombre de 1 a 100 caracteres y un precio mayor que 0.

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

`StoredItem` es un `Item` con un `id`: el cliente envía un `Item` y la API responde con un `StoredItem`.

`items` es un diccionario normal que guarda los ítems en memoria, así que desaparecen cuando el servidor se reinicia.

## Parámetros de query

Un parámetro de query es un par `key=value` que va después del `?` en una URL, como en `/?name=Ada`.

En FastAPI, un argumento con un tipo simple como `str` o `int` que no forma parte del path es, por defecto, un parámetro de query. En cambio, un argumento cuyo tipo es un modelo de pydantic se lee del request body, como muestra la siguiente sección.

`Query(...)` añade límites, y el valor por defecto (`"World"`) hace que el parámetro sea opcional.

```python title="main.py"
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

Un nombre vacío incumple el límite `min_length=1`. FastAPI rechaza el request antes de que se ejecute tu función y responde con un 422 Unprocessable Entity.

El cuerpo indica dónde está el problema (`loc`: el parámetro de query `name`) y qué está mal (`msg`):

```console
$ curl -s -i "http://127.0.0.1:8000/?name="
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"string_too_short","loc":["query","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

## Request body y códigos de estado

Cuando el tipo de un argumento es un modelo de pydantic, FastAPI lo lee del body JSON del request.

El tipo de retorno, `StoredItem`, es el *modelo de response*. FastAPI lo usa para:

- comprobar el objeto devuelto contra él
- enviar solo sus campos
- documentarlo en `/docs`

`status_code=status.HTTP_201_CREATED` sustituye el 200 por defecto por un 201 Created, el código habitual cuando un request crea algo.

```python title="main.py"
# `status_code` sets the status of a successful response: 201 Created.
# https://fastapi.tiangolo.com/tutorial/response-status-code/
@app.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(item: Item) -> StoredItem:
    stored = StoredItem(id=len(items) + 1, **item.model_dump())
    items[stored.id] = stored
    return stored
```

Crea un ítem:

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Hammer", "price": 9.5}'
HTTP/1.1 201 Created
...
{"name":"Hammer","price":9.5,"description":null,"id":1}
```

El cuerpo no incluía `description`, así que vale `null` (el `None` de Python), el valor por defecto del modelo.

Un precio negativo incumple `Field(gt=0)`, y el cuerpo del 422 señala `price` dentro del request body:

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Saw", "price": -1}'
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"greater_than","loc":["body","price"],"msg":"Input should be greater than 0","input":-1,"ctx":{"gt":0.0}}]}
```

![Swagger UI después de ejecutar POST /items con el cuerpo {"name": "Hammer", "price": 9.5}: el comando curl y el response 201 con el nuevo ítem y su id](../img/2.0/understand-post-201.png)

![Swagger UI después de ejecutar POST /items con un precio de -1: el response 422, cuyo detail indica que el precio debe ser mayor que 0](../img/2.0/understand-post-422.png)

## Parámetros de path y errores

Un parámetro de path es una parte del propio path, que se escribe `{item_id}` en el decorador. FastAPI lo pasa al argumento de la función que tiene el mismo nombre y lo convierte al tipo declarado, `int`.

Cuando ningún ítem tiene ese id, la función lanza `HTTPException`: FastAPI detiene el request en ese punto y responde con el código de estado y el `detail` que le pasaste.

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

Después, lee ítems por id:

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

`abc` no es un número entero, así que FastAPI responde con un 422 sin llamar a `read_item`. Nunca tienes que convertir ni comprobar `item_id` por tu cuenta.

## async def o def

Todos los endpoints de `main.py` son funciones `async def`. Dentro de `async def` puedes usar `await` con otro código asíncrono, como un driver de base de datos asíncrono o un cliente HTTP asíncrono, y el servidor atiende otros requests mientras uno espera.

Estos endpoints solo leen y escriben en un diccionario, así que nunca esperan.

Usa un `def` normal cuando un endpoint llama a una biblioteca que bloquea (una que no se usa con `await`): FastAPI lo ejecuta entonces en un pool de hilos, de modo que no retiene los demás requests.

## Documentación de FastAPI

<!-- fastkit:generated concepts query-parameters,request-body,response-model,status-codes,path-parameters,handling-errors,async -->

- [Parámetros de query](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Request body](https://fastapi.tiangolo.com/tutorial/body/)
- [Modelo de response - tipo de retorno](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Código de estado del response](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Parámetros de path](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Manejo de errores](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Concurrencia y async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## Siguiente

[Amplía la aplicación](extend.md) añade un recurso `/users`, primero a mano y después con un proyecto `layered` y `fastkit addroute`.
