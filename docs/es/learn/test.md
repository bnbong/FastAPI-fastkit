# Prueba la aplicación

En esta página:

- ejecutas las pruebas del proyecto `shop` por capas de [Amplía la aplicación](extend.md)
- lees cómo están construidas
- escribes una propia

Aprendes:

- cómo el `TestClient` de FastAPI llama a tu aplicación sin un servidor
- cómo los fixtures de pytest preparan cada prueba
- cómo `app.dependency_overrides` sustituye una dependencia por una versión de prueba
- cómo comprobar la validación y los responses de error

También ves qué pruebas incluye fastkit y cómo la opción de pruebas Coverage mide cuánto código cubren.

## Ejecuta las pruebas

Todos los niveles de fastkit incluyen pruebas, y `fastkit addroute` escribe pruebas para cada recurso que añade.

En `shop`, ejecútalas con pytest:

```console
$ uv run pytest -q
...
tests/test_config.py ......................................              [ 41%]
tests/test_item_store.py .....                                           [ 47%]
tests/test_items.py .........................                            [ 74%]
tests/test_main.py ......                                                [ 81%]
tests/test_users.py .................                                    [100%]

============================= 91 passed in 10.42s ==============================
```

pytest recoge todos los archivos `test_*.py` de `tests/` y ejecuta cada función cuyo nombre empieza por `test_`. Cada punto es una prueba que pasa.

Los archivos de pruebas:

- `test_config.py` comprueba las reglas de la configuración (por ejemplo, las comprobaciones de `SECRET_KEY` fuera del entorno de desarrollo).
- `test_item_store.py` comprueba el almacén de ítems basado en un archivo.
- `test_items.py` y `test_main.py` comprueban los endpoints HTTP.
- `test_users.py` es el archivo que escribió `fastkit addroute users`.

## Cómo se construye el cliente de pruebas

Un `TestClient` envía los requests directamente al objeto de la aplicación, sin iniciar uvicorn. Llamas a `client.get(...)` o a `client.post(..., json=...)` y obtienes un response con `status_code`, `headers` y `json()`.

Un fixture de pytest es una función marcada con `@pytest.fixture`. Una prueba que nombra un fixture como argumento recibe su valor. Cuando el fixture usa `yield`, el código que va después de `yield` se ejecuta en cuanto la prueba termina.

`tests/conftest.py` contiene los fixtures que comparten todos los archivos de pruebas:

```python title="tests/conftest.py"
@pytest.fixture
def store(tmp_path: Path) -> ItemStore:
    """Item store on a temporary file, so tests never touch src/mocks."""
    path = tmp_path / "items.json"
    path.write_text(json.dumps(SEED_ITEMS), encoding="utf-8")
    return ItemStore(path)


@pytest.fixture
def client(store: ItemStore) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_item_store] = lambda: store
    # TestClient sends requests straight to the app, without starting a server.
    # https://fastapi.tiangolo.com/tutorial/testing/
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

Los endpoints obtienen su almacén de ítems de la dependencia `get_item_store` (consulta [Amplía la aplicación](extend.md)). `app.dependency_overrides` es un diccionario de la aplicación: sus claves son funciones de dependencia, y sus valores, las funciones a las que FastAPI llama en su lugar.

Aquí, cada request de una prueba recibe un almacén basado en un archivo temporal con dos ítems iniciales, así que las pruebas nunca modifican `src/mocks/mock_items.json`. `tmp_path` es un fixture incluido en pytest: un directorio temporal nuevo para cada prueba.

Después de la prueba, `clear()` elimina el override. La guía de FastAPI [Probando dependencias con overrides](https://fastapi.tiangolo.com/advanced/testing-dependencies/) explica la técnica.

## Lee una prueba

Una prueba envía un request y comprueba el response con `assert`. Esta, de `tests/test_items.py`, comprueba el response 404 para un id desconocido:

```python title="tests/test_items.py"
def test_get_item_not_found(client: TestClient) -> None:
    response = client.get(f"{ITEMS_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
```

`ITEMS_URL` es `/api/v1/items`, construido a partir de la configuración en `conftest.py`.

Las demás pruebas siguen el mismo patrón:

- `test_create_item_returns_201_and_location` comprueba el código 201 y que la cabecera `Location` lleva de vuelta al nuevo ítem.
- `test_create_item_validates_input` envía cuerpos no válidos (un nombre vacío, un precio negativo, sin precio) y espera un 422. FastAPI responde con el 422 antes de que se ejecute el endpoint, porque el cuerpo no coincide con el modelo `ItemCreate`.

## Escribe una prueba

El recurso `users` que añadió `fastkit addroute` guarda sus registros en memoria, en un `UserRepository`. Los endpoints lo obtienen de la dependencia `get_user_repository` de `src/crud/users.py`, y `src/api/deps.py` envuelve esa dependencia como `UserRepositoryDep`.

Crea `tests/test_users_override.py`. Su fixture da a los endpoints un repositorio que ya contiene un usuario:

```python title="tests/test_users_override.py"
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.crud.users import UserRepository, get_user_repository
from src.main import app

USERS_URL = app.url_path_for("list_users")


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = UserRepository()
    repository.add({"name": "Ada"})
    app.dependency_overrides[get_user_repository] = lambda: repository
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_lists_the_users_of_the_test_repository(client: TestClient) -> None:
    response = client.get(USERS_URL)

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": 1, "name": "Ada", "description": None}]


def test_rejects_an_empty_name(client: TestClient) -> None:
    response = client.post(USERS_URL, json={"name": ""})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
```

`app.url_path_for("list_users")` busca el path de la función de endpoint `list_users`, así que la prueba sigue funcionando aunque cambie el prefijo.

La segunda prueba lee el body de un response 422: `detail` es una lista de errores, y `loc` indica dónde estaba el valor no válido (el campo `name` del request body).

Vuelve a ejecutar las pruebas. Con las dos nuevas, el total llega a 93:

```console
$ uv run pytest -q
...
============================== 93 passed in 0.90s ==============================
```

## Mide la cobertura

La cobertura te dice qué líneas de tu código ejecutaron las pruebas.

Todos los niveles posteriores a `hello` incluyen `pytest-cov`, y `pyproject.toml` define qué se mide (`[tool.coverage.run]`, `source = ["src"]`). En `shop`:

```console
$ uv run pytest --cov
...
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
...
src/api/deps.py                  8      1    88%   14
...
src/main.py                     11      1    91%   24
...
----------------------------------------------------------
TOTAL                          350      4    99%
============================== 93 passed in 1.25s ==============================
```

`Miss` cuenta las líneas que ninguna prueba ejecutó, y `Missing` indica cuáles son.

La línea 14 de `src/api/deps.py` es el cuerpo de `get_item_store`, que las pruebas siempre sustituyen con un override.

## Documentación de FastAPI

<!-- fastkit:generated concepts testing -->

- [Pruebas](https://fastapi.tiangolo.com/tutorial/testing/)

<!-- /fastkit:generated -->

## Siguiente

[Pasa a una estructura por dominios y a una base de datos](migrate.md) lleva `shop` al nivel `domain`, donde los ítems se guardan en una base de datos SQL.
