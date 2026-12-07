# Die Anwendung erweitern

Auf dieser Seite fügst du `shop` eine Ressource `/users` hinzu: zuerst von Hand in der einzigen `main.py`, danach in einem Projekt der Stufe `layered` mit `fastkit addroute`.

Du lernst:

- wie FastAPI eine Anwendung auf Router aufteilt (`APIRouter` und `include_router`)
- wie Abhängigkeiten (`Depends`) Objekte an Endpunkte übergeben
- wie Einstellungen aus Umgebungsvariablen und `.env` kommen
- was die CORS-Middleware tut

## /users von Hand hinzufügen

Am schnellsten fügst du einen Endpunkt hinzu, indem du einen funktionierenden kopierst.

Kopiere im Projekt der Stufe `hello` (siehe [Deine erste FastAPI-Anwendung erzeugen](generate.md)) die `Item`-Modelle und die beiden Item-Endpunkte an das Ende von `main.py` und benenne sie für Benutzer um:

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

In `tests/test_main.py`:

1. Ändere den Import in `from main import app, items, users`.
2. Füge in der Fixture `empty_store` nach jedem `items.clear()` ein `users.clear()` ein.
3. Hänge zwei Tests an das Ende an:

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

4. Führe die Tests aus:

    ```console
    $ uv run pytest -q
    ............                                                             [100%]
    12 passed in 0.31s
    ```

## Wenn eine Datei nicht mehr reicht

`fastkit addroute` fügt eine Ressource für dich hinzu, braucht dafür aber Pakete, in die es die neuen Module legen kann. Im Projekt der Stufe `hello` verweigert der Befehl das Hinzufügen und nennt den Grund:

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

Die Stufe `layered` teilt die Anwendung auf Pakete auf:

- Routen
- Datenzugriff (`crud`)
- Schemas
- zentrale Einstellungen

fastkit wandelt ein Projekt nicht in eine andere Stufe um. Erstelle daher ein neues Projekt außerhalb des Ordners des `hello`-Projekts (ein Ordner `shop` darf dort noch nicht existieren). `-y` übernimmt alle Vorgaben, ohne nachzufragen:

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

Die Items liegen jetzt in der Datei `src/mocks/mock_items.json` und überstehen deshalb einen Neustart. Jeder Endpunkt liegt unter `/api/v1`, zum Beispiel `/api/v1/items`.

## Router und Abhängigkeiten

Ein `APIRouter` ist eine Gruppe von Pfadoperationen, die du in einem eigenen Modul schreibst, mit `@router.get(...)` statt `@app.get(...)`.

`src/api/routes/items.py` erstellt einen mit `APIRouter(prefix="/items", tags=["items"])`. Präfix und Tag gelten für jeden seiner Endpunkte.

`include_router` fügt die Endpunkte eines Routers einem anderen Router oder der Anwendung hinzu. `src/api/api.py` sammelt die Router aller Ressourcen:

```python title="src/api/api.py"
# One APIRouter collects the routers of every module; main.py mounts it once.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items.router)
# fastkit:routes
```

`src/main.py` bindet diesen Router dann einmal mit `app.include_router(api_router, prefix=settings.API_V1_PREFIX)` ein.

!!! note "Lass die Markierungskommentare stehen"
    Die Kommentare `# fastkit:imports` und `# fastkit:routes` markieren in beiden Dateien die Stellen, an denen `fastkit addroute` seine Zeilen einfügt. Lass sie stehen.

Eine Abhängigkeit ist eine Funktion, die FastAPI vor deinem Endpunkt aufruft. Der Endpunkt erhält ihren Rückgabewert.

Du deklarierst sie mit `Depends(...)`, und mit einem `Annotated`-Alias kann jeder Endpunkt sie wiederverwenden:

```python title="src/api/deps.py"
def get_item_store() -> ItemStore:
    """Return the item store (tests override this dependency)."""
    return item_store
# ...
ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]
```

Jeder Item-Endpunkt deklariert `store: ItemStoreDep`, so wie `def get_item(item_id: int, store: ItemStoreDep) -> ItemRead`.

Weil kein Endpunkt den Store selbst erzeugt, können die Tests `get_item_store` durch einen eigenen Store ersetzen (wie das geht, zeigt [Die Anwendung testen](test.md)).

## Einstellungen und CORS

Einstellungen sind Werte, die sich von Rechner zu Rechner unterscheiden, etwa ein geheimer Schlüssel oder die erlaubten Origins. Eine `BaseSettings`-Klasse von pydantic-settings liest jedes Feld aus der gleichnamigen Umgebungsvariablen oder aus der Datei `.env` und greift sonst auf den Defaultwert zurück:

```python title="src/core/config.py"
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )
```

fastkit hat `.env` mit einem eindeutigen `SECRET_KEY` geschrieben. Git ignoriert `.env`, und `.env.example` führt jede Einstellung für die nächste Person auf.

Eine davon ist `BACKEND_CORS_ORIGINS`. Ruft eine Webseite von einem anderen Origin (Schema, Host und Port) die API auf, liest der Browser die CORS-Header der API und entscheidet, ob die Seite die Response lesen darf.

Die CORS-Middleware sendet diese Header für die Origins, die du einträgst, zum Beispiel `BACKEND_CORS_ORIGINS=http://localhost:3000` in `.env`. `src/main.py` bindet die Middleware nur ein, wenn die Liste nicht leer ist.

!!! warning "CORS ist keine Authentifizierung"
    CORS ist keine Authentifizierung: Es hindert andere Clients wie `curl` oder einen anderen Server nicht daran, die API aufzurufen.

## Benutzer mit fastkit hinzufügen

`--dry-run` listet auf, was `fastkit addroute` schreiben würde; `--diff` gibt zusätzlich jede Änderung aus:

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

Führe den Befehl noch einmal ohne `--dry-run` aus und bestätige.

Unter `/api/v1/users` hat die neue Ressource diese Endpunkte, dazu Tests für jeden davon:

- eine paginierte Liste
- Anlegen (201)
- Abrufen
- Ersetzen (PUT)
- Aktualisieren (PATCH)
- Löschen (204)

Ihre Schemas enthalten anfangs die Felder `name` und `description`. Passe `src/schemas/users.py` an deine eigenen Felder an.

`src/api/api.py` erhält unterhalb der beiden Markierungen den Import des Routers und die Zeile mit `include_router`.

`src/api/deps.py` erhält den neuen Abhängigkeits-Alias, den `src/api/routes/users.py` importiert:

```python title="src/api/deps.py"
from src.crud.users import UserRepository, get_user_repository
# ...
UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
```

`uv run pytest -q` meldet jetzt `91 passed`: die 74 Tests, die das Projekt mitgebracht hat, und 17 neue in `tests/test_users.py`.

Zwischen `hello` und `layered` liegt die Stufe `single-file`: Die ganze Anwendung steckt in einer einzigen `src/main.py`, und das Projekt enthält außerdem Einstellungen und Tests. Dort legt `fastkit addroute` bei der ersten Verwendung die Pakete `api`, `crud`, `schemas` und `core` rund um `src/main.py` an.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts bigger-applications,dependencies,settings,cors -->

- [Größere Anwendungen – mehrere Dateien](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Abhängigkeiten](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Einstellungen und Umgebungsvariablen](https://fastapi.tiangolo.com/advanced/settings/)
- [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/)

<!-- /fastkit:generated -->

## Weiter

Auf der Seite [Die Anwendung testen](test.md) liest du die Tests des Projekts der Stufe `layered` und schreibst einen neuen.
