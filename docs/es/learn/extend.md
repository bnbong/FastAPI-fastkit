# Amplía la aplicación

En esta página añades un recurso `/users` a `shop`: primero a mano en el único `main.py` y después en un proyecto `layered` con `fastkit addroute`.

Aprendes:

- cómo FastAPI divide una aplicación en routers (`APIRouter` e `include_router`)
- cómo las dependencias (`Depends`) entregan objetos a los endpoints
- cómo la configuración se toma de las variables de entorno y de `.env`
- qué hace el middleware de CORS

## Añade /users a mano

La forma más rápida de añadir un endpoint es copiar uno que ya funciona.

En el proyecto `hello` de [Genera tu primera aplicación FastAPI](generate.md), copia los modelos `Item` y los dos endpoints de ítems al final de `main.py`, y cámbiales el nombre para los usuarios:

```python title="main.py"
class User(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)


class StoredUser(User):
    id: int


users: dict[int, StoredUser] = {}


@app.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(user: User) -> StoredUser:
    stored = StoredUser(id=len(users) + 1, **user.model_dump())
    users[stored.id] = stored
    return stored


@app.get("/users/{user_id}")
async def read_user(user_id: int) -> StoredUser:
    if user_id not in users:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return users[user_id]
```

En `tests/test_main.py`:

1. Cambia la importación por `from main import app, items, users`.
2. Añade `users.clear()` después de cada `items.clear()` en el fixture `empty_store`.
3. Añade dos pruebas al final:

    ```python title="tests/test_main.py"
    ADA = {"name": "Ada", "email": "ada@example.com"}


    def test_create_user_returns_it_with_a_new_id() -> None:
        response = client.post("/users", json=ADA)
        assert response.status_code == 201
        assert response.json() == {**ADA, "id": 1}


    def test_read_user_that_does_not_exist() -> None:
        response = client.get("/users/42")
        assert response.status_code == 404
        assert response.json() == {"detail": "User not found"}
    ```

4. Ejecuta las pruebas:

    ```console
    $ uv run pytest -q
    ............                                                             [100%]
    12 passed in 0.31s
    ```

## Cuando un solo archivo no basta

`fastkit addroute` añade un recurso por ti, pero necesita paquetes donde colocar los nuevos módulos. En el proyecto `hello` se niega a añadir el recurso y te explica por qué:

```console
$ fastkit addroute users .
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ This project keeps its whole application in main.py, so there is no   │
│ package to add route modules to. Add the endpoint to main.py by hand,    │
│ next to the existing ones (copy one endpoint and its test), or create a  │
│ project at a later level with `fastkit init --level layered` (`fastkit   │
│ list-templates` lists the templates).                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

El nivel `layered` divide la aplicación en paquetes:

- rutas
- acceso a datos (`crud`)
- esquemas
- configuración central (core)

fastkit no convierte un proyecto a otro nivel, así que crea uno nuevo fuera de la carpeta del proyecto `hello` (todavía no debe existir ninguna carpeta `shop`). `-y` acepta todos los valores por defecto sin preguntar:

```console
$ fastkit init --level layered --name shop -y
...
$ cd shop
$ find src -name '*.py' -not -name '__init__.py' | sort
src/api/api.py
src/api/deps.py
src/api/routes/items.py
src/core/config.py
src/core/pagination.py
src/core/responses.py
src/crud/items.py
src/main.py
src/schemas/items.py
```

Ahora los ítems se guardan en el archivo `src/mocks/mock_items.json`, así que sobreviven a un reinicio, y todos los endpoints están bajo `/api/v1`, como en `/api/v1/items`.

## Routers y dependencias

Un `APIRouter` es un grupo de *path operations* que escribes en su propio módulo, con `@router.get(...)` en lugar de `@app.get(...)`.

`src/api/routes/items.py` crea uno con `APIRouter(prefix="/items", tags=["items"])`. El prefijo y la etiqueta se aplican a cada uno de sus endpoints.

`include_router` añade los endpoints de un router a otro router o a la aplicación. `src/api/api.py` reúne el router de cada recurso:

```python title="src/api/api.py"
# One APIRouter collects the routers of every module; main.py mounts it once.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items.router)
# fastkit:routes
```

Después, `src/main.py` lo monta una sola vez con `app.include_router(api_router, prefix=settings.API_V1_PREFIX)`.

!!! note "Conserva los comentarios marcadores"
    Los comentarios `# fastkit:imports` y `# fastkit:routes` de ambos archivos marcan dónde añade sus líneas `fastkit addroute`. No los borres.

Una dependencia es una función a la que FastAPI llama antes que a tu endpoint. El endpoint recibe lo que ella devuelve.

La declaras con `Depends(...)`, y un alias con `Annotated` permite que todos los endpoints la reutilicen:

```python title="src/api/deps.py"
def get_item_store() -> ItemStore:
    """Return the item store (tests override this dependency)."""
    return item_store
# ...
ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]
```

Cada endpoint de ítems declara `store: ItemStoreDep`, como en `def get_item(item_id: int, store: ItemStoreDep) -> ItemRead`.

Como ningún endpoint crea el almacén por sí mismo, las pruebas pueden sustituir `get_item_store` por un almacén propio ([Prueba la aplicación](test.md) muestra cómo).

## Configuración y CORS

La configuración son valores que cambian de una máquina a otra, como una clave secreta o los orígenes permitidos. Una clase `BaseSettings` de pydantic-settings lee cada campo de una variable de entorno con el mismo nombre o del archivo `.env`, y si no lo encuentra usa el valor por defecto:

```python title="src/core/config.py"
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )
```

fastkit escribió `.env` con una `SECRET_KEY` única. Git ignora `.env`, y `.env.example` enumera todas las opciones de configuración para la siguiente persona que use el proyecto.

Una de ellas es `BACKEND_CORS_ORIGINS`. Cuando una página web de otro origen (esquema, host y puerto) llama a la API, el navegador lee las cabeceras CORS de la API y decide si la página puede leer el response.

El middleware de CORS envía esas cabeceras para los orígenes que enumeras, por ejemplo `BACKEND_CORS_ORIGINS=http://localhost:3000` en `.env`. `src/main.py` solo lo instala cuando la lista no está vacía.

!!! warning "CORS no es autenticación"
    CORS no es autenticación: no impide que otros clientes, como `curl` u otro servidor, llamen a la API.

## Añade los usuarios con fastkit

`--dry-run` enumera lo que escribiría `fastkit addroute`; `--diff` además muestra cada cambio:

```console
$ fastkit addroute users . --dry-run
...
Files to create (4):
  + src/api/routes/users.py
  + src/crud/users.py
  + src/schemas/users.py
  + tests/test_users.py
Files to modify (2):
  ~ src/api/deps.py
  ~ src/api/api.py
...
```

Vuelve a ejecutarlo sin `--dry-run` y confirma.

Bajo `/api/v1/users`, el nuevo recurso tiene estos endpoints, y pruebas para cada uno:

- un listado paginado
- creación (201)
- lectura
- reemplazo (PUT)
- actualización (PATCH)
- borrado (204)

Sus esquemas empiezan con un `name` y una `description`. Edita `src/schemas/users.py` para usar tus propios campos.

`src/api/api.py` recibe la importación del router y la línea `include_router` debajo de los dos marcadores.

`src/api/deps.py` recibe el nuevo alias de dependencia, que `src/api/routes/users.py` importa:

```python title="src/api/deps.py"
from src.crud.users import UserRepository, get_user_repository
# ...
UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
```

Ahora `uv run pytest -q` informa de `91 passed`: las 74 pruebas que ya traía el proyecto y 17 nuevas en `tests/test_users.py`.

Entre `hello` y `layered` está el nivel `single-file`: toda la aplicación está en un solo `src/main.py`, y el proyecto incluye además configuración y pruebas. En ese nivel, `fastkit addroute` añade los paquetes `api`, `crud`, `schemas` y `core` alrededor de `src/main.py` la primera vez que lo usas.

## Documentación de FastAPI

<!-- fastkit:generated concepts bigger-applications,dependencies,settings,cors -->

- [Aplicaciones más grandes - múltiples archivos](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Dependencias](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Configuraciones y variables de entorno](https://fastapi.tiangolo.com/advanced/settings/)
- [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/)

<!-- /fastkit:generated -->

## Siguiente

[Prueba la aplicación](test.md) lee las pruebas del proyecto por capas y escribe una nueva.
