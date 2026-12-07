# Genera tu primera aplicación FastAPI

En esta página:

- creas una pequeña aplicación FastAPI con `fastkit init`
- la inicias con `fastkit runserver`
- le envías requests

Por el camino conoces:

- el objeto de la aplicación de FastAPI
- las *path operations*
- el servidor uvicorn
- la documentación interactiva de la API que FastAPI genera por ti

El nivel `hello` crea un proyecto llamado `shop` con un solo `main.py`:

- tres endpoints
- los ítems guardados en memoria
- una prueba para cada endpoint

El resto de la sección «Aprender» sigue este proyecto, así que conserva el nombre `shop`.

!!! note "Qué necesitas"
    Necesitas fastkit ([Instalación](../start/installation.md)) y, para los comandos de esta página, [uv](https://docs.astral.sh/uv/).

## Crea el proyecto
![Terminal que ejecuta fastkit init: el nombre de proyecto shop, la tabla «Levels», el resumen «Project summary» y el panel «Next steps»](../img/2.0/generate-init-dialogue.svg)

1. Ejecuta `fastkit init` en la carpeta donde quieras crear el proyecto.
2. Te pide el nombre del proyecto. Escribe `shop`.
3. Después muestra una tabla con los cinco niveles. Pulsa Enter en cada pregunta para quedarte con el valor por defecto:
    - el nivel `hello`
    - sin personalización
    - sí a crear el proyecto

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

La fila «Author» se toma de `git config` (en este ejemplo, git no tenía configurado ningún nombre de autor). fastkit creó un entorno virtual en `shop/.venv` e instaló en él los paquetes.

El panel «Next steps» es tu lista de tareas. El `README.md` del proyecto indica los pasos para una copia recién clonada del proyecto.

Con `fastkit init --no-venv`, fastkit solo escribe los archivos; después, `uv sync` en la carpeta del proyecto crea `.venv`, igual que cuando clonas el proyecto desde git.

## Qué ha creado fastkit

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

`main.py` contiene toda la aplicación, y `tests/test_main.py` la prueba.

`pyproject.toml` enumera los paquetes que necesita el proyecto. Los dos archivos `requirements` los enumeran para pip, y `uv.lock` registra las versiones exactas que instaló uv.

## Ejecútala

Ejecuta el comando dentro de la carpeta `shop` (`cd shop`):

```console
$ fastkit runserver
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

El servidor sigue en marcha hasta que pulsas Ctrl+C. Además, se reinicia solo cada vez que guardas un cambio en `main.py`.

Sin fastkit, `uv run uvicorn main:app --reload` inicia el mismo servidor.

## Pruébala
![Swagger UI en /docs de la aplicación shop, con GET /, POST /items y GET /items/{item_id} y, debajo, la sección «Schemas»](../img/2.0/generate-swagger-ui.png)

1. Abre <http://127.0.0.1:8000/docs> en tu navegador. Esta página muestra los tres endpoints.
2. Haz clic en uno de los endpoints.
3. Haz clic en «Try it out» y luego en «Execute» para enviar un request real y ver el response.

<http://127.0.0.1:8000/redoc> muestra la misma API como página de referencia.

También puedes enviar requests desde una segunda terminal:

```console
$ curl -s http://127.0.0.1:8000/
{"message":"Hello, World! Welcome to shop","docs":"/docs"}
$ curl -s "http://127.0.0.1:8000/?name=Ada"
{"message":"Hello, Ada! Welcome to shop","docs":"/docs"}
```

## Qué acaba de pasar

El código de FastAPI empieza con un objeto de la aplicación, el objeto que conoce todos los endpoints de tu API.

Una función con un decorador como `@app.get("/")` es una *path operation*: FastAPI la llama para los requests con ese método HTTP (GET) y ese path (`/`), y convierte su valor de retorno en JSON.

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

FastAPI no escucha los requests por sí mismo. El servidor es uvicorn: acepta las conexiones HTTP y pasa cada request a `app` mediante ASGI, la interfaz estándar entre los servidores web de Python y las aplicaciones.

`fastkit runserver` inicia uvicorn con `main:app`, que significa «el objeto `app` de `main.py`».

A partir de los paths, las anotaciones de tipos y los tipos de retorno, FastAPI escribe una descripción OpenAPI de tu API: un documento JSON en `/openapi.json` que enumera cada endpoint, sus parámetros y sus responses.

Las páginas de `/docs` y `/redoc` se construyen a partir de ese documento. Muestran lo que FastAPI puede leer del código: los paths, los parámetros, los modelos y los códigos de estado que declaras.

Un response que solo produces al lanzar una excepción dentro de una función, como el 404 de `read_item`, no aparece a menos que lo declares.

## Documentación de FastAPI

<!-- fastkit:generated concepts first-steps -->

- [Primeros pasos](https://fastapi.tiangolo.com/tutorial/first-steps/)

<!-- /fastkit:generated -->

## Siguiente

[Entiende el código](understand.md) lee `main.py` de principio a fin y prueba cada endpoint, incluidos los requests que fallan.
