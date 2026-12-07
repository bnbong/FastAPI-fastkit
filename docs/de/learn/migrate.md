# Zu einer Domänenstruktur und einer Datenbank wechseln

Auf dieser Seite bringst du `shop` auf die Stufe `domain`, auf der die Items in einer SQL-Datenbank liegen.

Du lernst:

- wie FastAPI über SQLAlchemy mit einer asynchronen SQL-Datenbank arbeitet
- wie eine Abhängigkeit mit `yield` jedem Request eine Datenbanksession gibt und danach aufräumt
- was Lifespan-Events sind
- wie ein Domänenpaket eine Ressource auf Router, Service und Repository aufteilt

Außerdem verwendest du:

- die Option `--database` von fastkit
- die Option für Alembic-Migrationen
- die Abschnitte unter „Selected features“ in der erzeugten README
- `fastkit addroute` in einem Domänenprojekt

## Ein neues Projekt auf der nächsten Stufe

fastkit wandelt ein Projekt nicht in eine andere Stufe um. Du erstellst ein neues Projekt und überträgst deinen eigenen Code dorthin.

Arbeite dafür in einem anderen Ordner als dem des `shop`-Projekts der Stufe `layered`, denn das neue Projekt heißt ebenfalls `shop`:

```console
$ fastkit init --level domain --name shop --database SQLite --feature migrations=Alembic --no-venv -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage; Migrations: Alembic                     │
...
```

SQLite speichert die ganze Datenbank in einer Datei und braucht keinen Server, daher eignet es sich für die Entwicklung.

Die Option Alembic fügt Datenbankmigrationen hinzu. `Testing: Coverage` ist die Testeinrichtung mit `pytest-cov`, die jede Stufe nach `hello` hat.

Die `README.md` hat unter „Selected features“ zu jeder dieser Optionen einen Abschnitt:

- was die Option bewirkt
- welche Dateien sie hinzugefügt hat
- welche Einstellungen sie liest

Die neuen Dateien:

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

## Eine Domäne: items

Ein Domänenpaket hält alles, was zu einer Ressource gehört, in einem Ordner zusammen. In `src/app/domains/items/`:

- `router.py` kümmert sich um HTTP
- `service.py` enthält die Regeln
- `repository.py` führt das SQL aus
- `models.py` beschreibt die Tabelle
- `schemas.py` beschreibt das JSON

Der Router erhält den Service aus einer Abhängigkeit, `get_item_service(session: SessionDep)`. Diese Abhängigkeit verpackt die Datenbanksession des Requests in ein `ItemRepository` und dieses Repository wiederum in einen `ItemService`.

Fehlt ein Item, löst der Service einen eigenen Fehler aus, und der Router macht daraus eine 404.

Die Handler sind `async def` und warten mit `await` auf die Datenbank: Während ein Request auf die Datenbank wartet, bearbeitet der Server andere Requests.

Das Repository ist die einzige Stelle mit SQL:

```python title="src/app/domains/items/repository.py"
    async def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        """Store a new item and commit; the database hands out its id."""
        item = Item(name=name, price=price, in_stock=in_stock)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item
```

## Die Datenbanksession

Die Engine von SQLAlchemy verwaltet einen Pool von Datenbankverbindungen. Eine Session leiht sich für eine zusammengehörige Arbeitseinheit eine dieser Verbindungen aus.

`src/app/core/database.py` erstellt die Engine und die Sessions und übergibt jedem Request eine Session:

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

FastAPI führt eine Abhängigkeit mit `yield` in dieser Reihenfolge aus:

1. Es führt die Abhängigkeit bis zum `yield` aus.
2. Es übergibt den gelieferten Wert an den Endpunkt.
3. Es führt den Rest nach der Response aus.

Hier macht dieser Rest die noch nicht committete Arbeit der Session rückgängig, wenn eine Exception durch die Abhängigkeit hindurchläuft, und `async with` schließt die Session in jedem Fall.

Das Rollback macht keinen ganzen Request rückgängig: Jede Methode des Repositorys committet ihre eigene Änderung (`await self.session.commit()`), und was sie committet hat, bleibt bestehen.

Ein Lifespan funktioniert für die ganze Anwendung genauso: Der Code vor `yield` läuft beim Startup, der Code danach beim Herunterfahren. `src/app/main.py` fügt diesen Lifespan mit `app.include_router(database_lifespan)` hinzu.

Die URL der Datenbank stammt aus der Einstellung `DATABASE_URL`, deren Defaultwert `sqlite+aiosqlite:///./app.db` ist.

## Die Tabellen anlegen

Alembic legt die Tabellen mit Migrationsskripten in `alembic/versions/` an und ändert sie. Das erste Skript legt die Tabelle `items` an:

```console
$ uv sync -q
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
```

Wenn du später ein Modell änderst, zeigt der Alembic-Abschnitt der README, wie du die Änderung festhältst: `alembic revision --autogenerate -m "add orders"`.

!!! warning "Automatisch erzeugte Revisionen lesen"
    Eine automatisch erzeugte Revision ist ein Entwurf: Lies und teste sie, bevor sie auf echte Daten angewendet wird, denn Alembic errät manche Änderungen falsch (eine umbenannte Spalte zum Beispiel wird zu einer gelöschten Spalte plus einer neuen).

## Items überstehen einen Neustart

1. Starte den Server mit `uv run uvicorn src.app.main:app`.
2. Lege in einem zweiten Terminal ein Item an:

    ```console
    $ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Lamp", "price": 25.5}'
    {"id":1,"name":"Lamp","price":25.5,"in_stock":true}
    ```

3. Beende den Server mit Strg+C.
4. Starte ihn erneut.
5. Liste die Items auf. Die Lampe ist noch da, und `/ready` antwortet mit `ok`, weil die Datenbank reagiert:

    ```console
    $ curl -s http://127.0.0.1:8000/api/v1/items
    {"items":[{"id":1,"name":"Lamp","price":25.5,"in_stock":true}],"total":1,"limit":20,"offset":0}
    $ curl -s http://127.0.0.1:8000/ready
    {"status":"ok"}
    ```

## Die Benutzer übernehmen

`fastkit addroute` funktioniert auch in einem Domänenprojekt und legt dort ein Domänenpaket an:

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

Um `users` eine Tabelle zu geben, orientiere dich an den Item-Dateien, die der Hinweis nennt.

Deinen eigenen Test aus [Die Anwendung testen](test.md) kannst du übernehmen, wenn du seine Imports anpasst, weil die Endpunkte hier einen `UserService` aus `get_user_service` erhalten.

Ändere diese Zeilen. Der Rest der Datei bleibt gleich, und alle 91 Tests bestehen:

```python title="tests/test_users_override.py"
from src.app.domains.users.repository import UserRepository
from src.app.domains.users.router import get_user_service
from src.app.domains.users.service import UserService
from src.app.main import app
# ...
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
```

## Auf PostgreSQL umstellen

PostgreSQL ist ein Datenbankserver, du musst also einen betreiben, zum Beispiel in Docker.

Installiere danach den asynchronen Treiber `asyncpg` und lass `DATABASE_URL` auf den Server zeigen:

```console
$ docker run -d --name shop-db -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=shop -e POSTGRES_DB=shop -p 5432:5432 postgres:16-alpine
0acce6b1c7b75671fb3d42ef3bd279825c9a256825131db2a0bc70b0206b3ba0
$ uv add asyncpg
...
 + asyncpg==0.32.0
```

Füge die Zeile `DATABASE_URL=postgresql+asyncpg://shop:shop@localhost:5432/shop` zu `.env` hinzu. Die URL hat die Form `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE`.

!!! note "Die SQLite-Zeilen bleiben zurück"
    `alembic upgrade head` legt die Tabellen in der neuen, leeren Datenbank an. Die Zeilen aus der SQLite-Datei `app.db` werden nicht kopiert.

Lege die Tabellen an, starte den Server neu und lege ein Item an:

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

Am Python-Code hat sich nichts geändert. Die Tests laufen weiterhin mit einer SQLite-Datenbank im Arbeitsspeicher (das legt die `conftest.py` im Projektstamm fest, bevor die Anwendung importiert wird), daher braucht `uv run pytest` keinen Server.

Wenn du fertig bist, entfernt `docker rm -f -v shop-db` den Container und seine Daten.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Abhängigkeiten mit yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan-Events](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## Weiter

Auf der Seite [In Produktion deployen](deploy.md) erzeugst du `shop` auf der Stufe `production`, mit Anmeldung, strukturierten Logs und Containern.
