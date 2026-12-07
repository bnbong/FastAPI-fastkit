# Deine erste FastAPI-Anwendung erzeugen

Auf dieser Seite:

- erstellst du mit `fastkit init` eine kleine FastAPI-Anwendung
- startest du sie mit `fastkit runserver`
- sendest du ihr Requests

Dabei lernst du Folgendes kennen:

- das Anwendungsobjekt von FastAPI
- Pfadoperationen
- den Server uvicorn
- die interaktive API-Dokumentation, die FastAPI für dich erzeugt

Die Stufe `hello` erstellt ein Projekt namens `shop` mit einer einzigen `main.py`:

- drei Endpunkte
- Items im Arbeitsspeicher
- ein Test für jeden Endpunkt

Der restliche Lernpfad begleitet dieses Projekt, behalte also den Namen `shop` bei.

!!! note "Was du brauchst"
    Du brauchst fastkit ([Installation](../start/installation.md)) und für die Befehle auf dieser Seite [uv](https://docs.astral.sh/uv/).

## Das Projekt erstellen
![Terminal mit fastkit init: der Projektname shop, die Tabelle „Levels“, die Zusammenfassung „Project summary“ und das Panel „Next steps“](../img/2.0/generate-init-dialogue.svg)

1. Führe `fastkit init` in dem Ordner aus, in dem das Projekt liegen soll.
2. Der Befehl fragt nach dem Projektnamen. Gib `shop` ein.
3. Danach zeigt er eine Tabelle mit den fünf Stufen. Drücke bei jeder Frage die Eingabetaste, um die Vorgabe zu übernehmen:
    - die Stufe `hello`
    - keine Anpassung
    - „ja“ zum Erstellen des Projekts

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

Die Zeile „Author“ stammt aus `git config` (hier war in Git kein Autorenname eingetragen). fastkit hat in `shop/.venv` eine virtuelle Umgebung angelegt und die Pakete darin installiert.

Das Panel „Next steps“ ist deine To-do-Liste. Die `README.md` des Projekts listet die Schritte für ein frisch geklontes Projekt auf.

Mit `fastkit init --no-venv` schreibt fastkit nur die Dateien, und `uv sync` im Projektordner legt `.venv` nachträglich an, so wie nach dem Klonen des Projekts aus Git.

## Was fastkit erstellt hat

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

`main.py` ist die ganze Anwendung, und `tests/test_main.py` testet sie.

`pyproject.toml` nennt die Pakete, die das Projekt braucht. Die beiden `requirements`-Dateien nennen sie für pip, und `uv.lock` hält die genauen Versionen fest, die uv installiert hat.

## Die Anwendung starten

Führe den Befehl im Ordner `shop` aus (`cd shop`):

```console
$ fastkit runserver
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

Der Server läuft, bis du Strg+C drückst. Außerdem startet er von selbst neu, sobald du eine Änderung an `main.py` speicherst.

Ohne fastkit startet `uv run uvicorn main:app --reload` denselben Server.

## Ausprobieren
![Swagger UI unter /docs der Anwendung shop mit GET /, POST /items und GET /items/{item_id}, darunter der Abschnitt „Schemas“](../img/2.0/generate-swagger-ui.png)

1. Öffne <http://127.0.0.1:8000/docs> in deinem Browser. Diese Seite listet die drei Endpunkte auf.
2. Klicke auf einen der Endpunkte.
3. Klicke auf „Try it out“ und dann auf „Execute“, um einen echten Request zu senden und die Response zu sehen.

<http://127.0.0.1:8000/redoc> zeigt dieselbe API als Referenzseite.

Du kannst Requests auch aus einem zweiten Terminal senden:

```console
$ curl -s http://127.0.0.1:8000/
{"message":"Hello, World! Welcome to shop","docs":"/docs"}
$ curl -s "http://127.0.0.1:8000/?name=Ada"
{"message":"Hello, Ada! Welcome to shop","docs":"/docs"}
```

## Was gerade passiert ist

FastAPI-Code beginnt mit einem Anwendungsobjekt, also dem Objekt, das jeden Endpunkt deiner API kennt.

Eine Funktion mit einem Dekorator wie `@app.get("/")` ist eine *Pfadoperation*: FastAPI ruft sie für Requests mit dieser HTTP-Methode (GET) und diesem Pfad (`/`) auf und wandelt ihren Rückgabewert in JSON um.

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

FastAPI nimmt Requests nicht selbst entgegen. Der Server ist uvicorn: Er nimmt HTTP-Verbindungen an und reicht jeden Request über ASGI an `app` weiter. ASGI ist die Standardschnittstelle zwischen Python-Webservern und Python-Anwendungen.

`fastkit runserver` startet uvicorn mit `main:app`, das bedeutet „das Objekt `app` in `main.py`“.

Aus den Pfaden, den Typhinweisen und den Rückgabetypen schreibt FastAPI eine OpenAPI-Beschreibung deiner API: ein JSON-Dokument unter `/openapi.json`, das jeden Endpunkt mit seinen Parametern und Responses aufführt.

Die Seiten unter `/docs` und `/redoc` werden aus diesem Dokument aufgebaut. Sie zeigen, was FastAPI aus dem Code herauslesen kann: die Pfade, Parameter, Modelle und Statuscodes, die du deklarierst.

Eine Response, die nur durch eine innerhalb der Funktion ausgelöste Exception entsteht, etwa die 404 von `read_item`, taucht dort erst auf, wenn du sie deklarierst.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts first-steps -->

- [Erste Schritte](https://fastapi.tiangolo.com/tutorial/first-steps/)

<!-- /fastkit:generated -->

## Weiter

Auf der Seite [Den Code verstehen](understand.md) liest du `main.py` von oben nach unten und probierst jeden Endpunkt aus, auch mit Requests, die fehlschlagen.
