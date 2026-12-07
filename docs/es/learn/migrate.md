# Pasa a una estructura por dominios y a una base de datos

En esta página llevas `shop` al nivel `domain`, donde los ítems se guardan en una base de datos SQL.

Aprendes:

- cómo trabaja FastAPI con una base de datos SQL asíncrona mediante SQLAlchemy
- cómo una dependencia con `yield` da a cada request una sesión de base de datos y hace la limpieza después
- qué son los eventos de lifespan
- cómo un paquete de dominio divide un recurso en router, servicio y repositorio

También usas:

- la opción `--database` de fastkit
- la opción de migraciones con Alembic
- las secciones «Selected features» del README generado
- `fastkit addroute` en un proyecto por dominios

## Un proyecto nuevo en el siguiente nivel

fastkit no convierte un proyecto a otro nivel. Creas un proyecto nuevo y trasladas a él tu propio código.

Hazlo en una carpeta distinta de la del `shop` por capas, porque el nuevo proyecto también se llama `shop`:

```console
$ fastkit init --level domain --name shop --database SQLite --feature migrations=Alembic --no-venv -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage; Migrations: Alembic                     │
...
```

SQLite guarda toda la base de datos en un solo archivo y no necesita servidor, así que es adecuado para el desarrollo.

La opción Alembic añade migraciones de base de datos. `Testing: Coverage` es la configuración de pruebas con `pytest-cov` que tienen todos los niveles posteriores a `hello`.

`README.md` tiene una sección para cada una de ellas bajo «Selected features»:

- qué hace
- qué archivos añadió
- qué opciones de configuración lee

Los archivos nuevos:

```console
$ cd shop
$ find src alembic -type f -not -name '__init__.py' | sort
alembic/env.py
alembic/script.py.mako
alembic/versions/182fb3ba8f64_initial.py
...
src/app/core/database.py
...
src/app/domains/items/models.py
src/app/domains/items/repository.py
src/app/domains/items/router.py
src/app/domains/items/schemas.py
src/app/domains/items/service.py
src/app/features/readiness.py
src/app/main.py
```

## Un dominio: items

Un paquete de dominio reúne en una carpeta todo lo relativo a un recurso. En `src/app/domains/items/`:

- `router.py` se ocupa de HTTP
- `service.py` contiene las reglas
- `repository.py` ejecuta el SQL
- `models.py` describe la tabla
- `schemas.py` describe el JSON

El router obtiene el servicio de una dependencia, `get_item_service(session: SessionDep)`, que envuelve la sesión de base de datos del request en un `ItemRepository` y ese repositorio en un `ItemService`.

El servicio lanza su propio error cuando falta un ítem, y el router lo convierte en un 404.

Las funciones de los endpoints son `async def` y usan `await` con la base de datos: mientras un request espera a la base de datos, el servidor atiende otros requests.

El repositorio es el único lugar que contiene SQL:

```python title="src/app/domains/items/repository.py"
    async def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        """Store a new item and commit; the database hands out its id."""
        item = Item(name=name, price=price, in_stock=in_stock)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item
```

## La sesión de base de datos

El motor de SQLAlchemy mantiene un pool de conexiones a la base de datos. Una sesión toma prestada una conexión para una unidad de trabajo.

`src/app/core/database.py` crea el motor y la fábrica de sesiones (`SessionLocal`) y entrega una sesión a cada request:

```python title="src/app/core/database.py"
# A dependency with `yield` gives the endpoint a session and closes it afterwards.
# https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield one session per request and roll it back if the request fails."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


#: ``session: SessionDep`` in an endpoint or service dependency signature.
SessionDep = Annotated[AsyncSession, Depends(get_db)]


# A lifespan runs its code after `yield` once, when the application shuts down.
# https://fastapi.tiangolo.com/advanced/events/
@asynccontextmanager
async def engine_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Dispose of the connection pool when the application shuts down."""
    try:
        yield
    finally:
        await engine.dispose()
```

FastAPI ejecuta una dependencia con `yield` en este orden:

1. Ejecuta la dependencia hasta el `yield`.
2. Pasa al endpoint el valor entregado.
3. Ejecuta el resto después del response.

Aquí, ese resto revierte el trabajo que la sesión todavía no ha confirmado cuando pasa una excepción, y `async with` siempre cierra la sesión.

La reversión no deshace un request completo: cada método del repositorio confirma su propio cambio (`await self.session.commit()`), y lo que ya está confirmado sigue confirmado.

Un lifespan funciona del mismo modo para toda la aplicación: el código anterior a `yield` se ejecuta al arrancar, y el posterior, al apagarse. `src/app/main.py` añade este lifespan con `app.include_router(database_lifespan)`.

La URL de la base de datos viene de la opción de configuración `DATABASE_URL`, cuyo valor por defecto es `sqlite+aiosqlite:///./app.db`.

## Crea las tablas

Alembic crea y modifica las tablas con scripts de migración en `alembic/versions/`. El primer script crea la tabla `items`:

```console
$ uv sync -q
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
```

Cuando más adelante cambies un modelo, la sección de Alembic del README muestra cómo registrar el cambio: `alembic revision --autogenerate -m "add orders"`.

!!! warning "Lee las revisiones autogeneradas"
    Una revisión autogenerada es un borrador: léela y pruébala antes de que se ejecute contra datos reales, porque Alembic interpreta mal algunos cambios (por ejemplo, una columna renombrada aparece como una columna eliminada más una nueva).

## Los ítems sobreviven a un reinicio

1. Inicia el servidor con `uv run uvicorn src.app.main:app`.
2. En una segunda terminal, crea un ítem:

    ```console
    $ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Lamp", "price": 25.5}'
    {"id":1,"name":"Lamp","price":25.5,"in_stock":true}
    ```

3. Detén el servidor con Ctrl+C.
4. Vuelve a iniciarlo.
5. Lista los ítems. La lámpara sigue ahí, y `/ready` responde `ok` porque la base de datos responde:

    ```console
    $ curl -s http://127.0.0.1:8000/api/v1/items
    {"items":[{"id":1,"name":"Lamp","price":25.5,"in_stock":true}],"total":1,"limit":20,"offset":0}
    $ curl -s http://127.0.0.1:8000/ready
    {"status":"ok"}
    ```

## Trae los usuarios

`fastkit addroute` también funciona en un proyecto por dominios, donde crea un paquete de dominio:

```console
$ fastkit addroute users .
...
Files to create (7):
  + src/app/domains/users/__init__.py
...
  + tests/test_users.py
Files to modify (1):
  ~ src/app/api/router.py
Note: users keeps its records in memory (src/app/domains/users/repository.py); src/app/domains/items/ shows the SQL-backed version (model, repository, service and router); an Alembic revision in alembic/versions/ creates its table.

Do you want to add route 'users' to the current project? [Y/n]: y
...
```

Para dar una tabla a `users`, sigue los archivos de items que menciona la nota.

Tu propia prueba de [Prueba la aplicación](test.md) se traslada con importaciones nuevas, porque aquí los endpoints obtienen un `UserService` de `get_user_service`.

Cambia estas líneas. El resto del archivo queda igual, y las 91 pruebas pasan:

```python title="tests/test_users_override.py"
from src.app.domains.users.repository import UserRepository
from src.app.domains.users.router import get_user_service
from src.app.domains.users.service import UserService
from src.app.main import app
# ...
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
```

## Cambia a PostgreSQL

PostgreSQL es un servidor de bases de datos, así que tienes que ejecutar uno, por ejemplo en Docker.

Después, instala su driver asíncrono, `asyncpg`, y haz que `DATABASE_URL` apunte al servidor:

```console
$ docker run -d --name shop-db -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=shop -e POSTGRES_DB=shop -p 5432:5432 postgres:16-alpine
0acce6b1c7b75671fb3d42ef3bd279825c9a256825131db2a0bc70b0206b3ba0
$ uv add asyncpg
...
 + asyncpg==0.32.0
```

Añade la línea `DATABASE_URL=postgresql+asyncpg://shop:shop@localhost:5432/shop` a `.env`. La URL tiene la forma `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE`.

!!! note "Las filas de SQLite no se trasladan"
    `alembic upgrade head` crea las tablas en la nueva base de datos, que está vacía. Las filas del archivo SQLite `app.db` no se copian.

Crea las tablas, vuelve a iniciar el servidor y crea un ítem:

```console
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
$ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Desk", "price": 120}'
{"id":1,"name":"Desk","price":120.0,"in_stock":true}
$ docker exec shop-db psql -U shop -c "SELECT * FROM items;"
 id | name | price | in_stock
----+------+-------+----------
  1 | Desk |   120 | t
(1 row)
```

No ha cambiado ni una línea de código Python. Las pruebas siguen ejecutándose sobre una base de datos SQLite en memoria (el `conftest.py` de la raíz del proyecto la configura antes de que se importe la aplicación), así que `uv run pytest` no necesita ningún servidor.

Cuando termines, `docker rm -f -v shop-db` elimina el contenedor y sus datos.

## Documentación de FastAPI

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Dependencias con yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Eventos de lifespan](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## Siguiente

[Despliega en producción](deploy.md) crea `shop` en el nivel `production`, con inicio de sesión, logs estructurados y contenedores.
