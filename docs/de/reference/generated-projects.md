# Erzeugte Projekte

Diese Seite beschreibt, was alle Projekte gemeinsam haben, die `fastkit init` erstellt:

- die HTTP-API, die sie bereitstellen;
- ihre Einstellungen;
- ihre Abhängigkeitsdateien;
- den Metadatenblock, den die anderen `fastkit`-Befehle lesen;
- die Kommentare, die fastkit im Code hinterlässt.

Auf der Seite [Stufen und Features](levels-and-features.md) steht, wo jede Stufe ihre Dateien ablegt.

## HTTP-API {#http-api}

Die Stufen `layered`, `domain` und `production` stellen dieselbe Beispiel-API bereit, und jede Ressource, die `fastkit addroute` hinzufügt, folgt denselben Regeln. Das sind die Routen eines `domain`-Projekts:

| Methode und Pfad | Erfolg | Fehler |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200, eine Seite mit Items | 422 |
| `POST /api/v1/items` | 201 mit einem `Location`-Header | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404, 422 |
| `DELETE /api/v1/items/{item_id}` | 204, leerer Body | 404, 422 |

Die Regeln hinter der Tabelle:

- Fachliche Routen liegen unter dem Präfix aus der Einstellung `API_V1_PREFIX`, deren Defaultwert `/api/v1` ist. Pfade enden nicht mit einem Schrägstrich.
- `GET /health` liegt im Wurzelpfad und antwortet ohne Authentifizierung und ohne auf eine Datenbank zuzugreifen.
- Mit einer Datenbank oder einem Redis-Cache kommt `GET /ready` im Wurzelpfad hinzu. Der Endpunkt antwortet mit 200 `{"status": "ok"}` oder mit 503 `{"status": "unavailable"}`, wenn eine Prüfung fehlschlägt oder länger als 2 Sekunden dauert.
- Listen-Endpunkte nehmen `limit` (1 bis 100, Defaultwert 20) und `offset` (0 oder mehr) entgegen und geben `{"items": [...], "total": 0, "limit": 20, "offset": 0}` zurück. Auf einen Wert außerhalb des Bereichs folgt eine Response mit Status 422; der Wert wird nicht auf die Grenzen des Bereichs gesetzt.
- `POST` antwortet mit 201 und einem `Location`-Header, der die vollständige URL des neuen Items enthält.
- `PUT` ersetzt das Item und nimmt denselben Body entgegen wie `POST`. `PATCH` ändert nur die Felder, die du sendest.
- `DELETE` antwortet mit 204 und leerem Body.
- Für ein nicht vorhandenes Item kommt 404 mit `{"detail": "Item not found"}` zurück. Jede Response mit Status 401 enthält einen `WWW-Authenticate`-Header.
- Requestbodys und Responsebodys verwenden die Schemas `ItemCreate` (`POST`, `PUT`), `ItemUpdate` (`PATCH`) und `ItemRead` (Responses). Die Response einer Liste hat den Typ `Page[ItemRead]`.

Die Felder eines Items unterscheiden sich je nach Stufe. Items in `layered` haben `name`, `description`, `price` und `category`; Items in `domain` und `production` haben `name`, `price` und `in_stock`.

`production` fügt Folgendes hinzu:

- `POST /api/v1/auth/register`;
- `POST /api/v1/auth/token` (formularcodiert);
- `GET /api/v1/users/me`;
- `GET /api/v1/users/{user_id}`.

Zwei Stufen sind kleiner. `hello` stellt aus einer einzigen `main.py` die Routen `GET /`, `POST /items` (201, ohne `Location`-Header) und `GET /items/{item_id}` (404, wenn das Item fehlt) bereit, ohne Präfix und ohne `/health`. `single-file` stellt `GET /` und `GET /health` bereit, bis du Routen hinzufügst.

## Einstellungen

Jede Stufe außer `hello` hat ein Einstellungsmodul auf Basis von pydantic-settings:

- `src/main.py` oder `src/core/config.py` bei `single-file`;
- `src/core/config.py` bei `layered`;
- `src/app/core/config.py` bei `domain` und `production`.

Das Modul liest zuerst die Umgebungsvariablen und danach `.env`.

- `.env.example` ist die Kopie, die du weitergeben kannst, mit Platzhalterwerten und einem Kommentar zu jeder Einstellung.
- `.env` erstellt fastkit aus `.env.example`, mit einem eindeutigen `SECRET_KEY`. `.gitignore` hält `.env` und `.env.*` aus git heraus und lässt `.env.example` zu.
- `ENVIRONMENT` ist `development`, `staging` oder `production` (Defaultwert: `development`).
- Mit `ENVIRONMENT=staging` oder `production` verweigert die Anwendung den Start, wenn `SECRET_KEY` nicht ausdrücklich gesetzt ist, einen öffentlichen Beispielwert wie `changethis` hat oder kürzer als 32 Bytes ist. In `development` führt ein Beispielwert nur zu einer Warnung.
- `BACKEND_CORS_ORIGINS` listet die Browser-Origins auf, die die API aufrufen dürfen, durch Kommas getrennt oder als JSON-Liste. Ohne Origins wird die CORS-Middleware nicht installiert; mit `*` sind Credentials abgeschaltet.

So lehnt die Anwendung in einem `domain`-Projekt einen kurzen Schlüssel ab:

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## Abhängigkeitsdateien

Jedes Projekt enthält die Abhängigkeiten in zwei Formen, damit es mit jedem Paketmanager funktioniert:

- `pyproject.toml`: `[project].dependencies` enthält die Laufzeitpakete, und die Abhängigkeitsgruppe `dev` (`[dependency-groups]`) enthält die Test- und Lint-Werkzeuge. Bei `layered`, `domain` und `production` stehen dieselben Werkzeuge außerdem unter `[project.optional-dependencies] dev`.
- `requirements.txt` enthält nur die Laufzeitpakete; ein `Dockerfile` installiert diese Datei. `requirements-dev.txt` beginnt mit `-r requirements.txt` und fügt die Werkzeuge hinzu.

`uv sync`, `pdm install` und `poetry install` lesen `pyproject.toml`; mit pip führst du `pip install -r requirements-dev.txt` aus. Die `README.md` des Projekts zeigt die Befehle für den Paketmanager, den du gewählt hast.

## Test- und Werkzeugeinstellungen

Alle Werkzeugeinstellungen stehen in `pyproject.toml`; es gibt weder eine `pytest.ini` noch eine `setup.cfg`. `[tool.pytest.ini_options]` konfiguriert pytest auf jeder Stufe.

Ab `single-file` gilt:

- `[tool.coverage.run]` und `[tool.coverage.report]` sorgen dafür, dass `pytest --cov` den Code in `src/` misst und die Zeilen auflistet, die die Tests nie ausgeführt haben;
- `[tool.black]`, `[tool.isort]`, `[tool.mypy]` und `[tool.ruff]` konfigurieren die Lint-Werkzeuge.

Die Ausgabe in einem `layered`-Projekt:

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

Mit einer SQL-Datenbank setzt `[tool.coverage.run]` außerdem `concurrency = ["greenlet", "thread"]`, damit coverage auch die Zeilen zählt, die nach einer mit await ausgeführten Datenbankabfrage laufen.

## Der Block `[tool.fastapi-fastkit]` {#the-fastapi-fastkit-block}

`pyproject.toml` endet mit einem Block, der festhält, wie das Projekt erstellt wurde. Dieser hier stammt aus einem `production`-Projekt:

```toml title="pyproject.toml"
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT", "testing:Coverage", "migrations:Alembic", "logging:structured", "tooling:ruff", "tooling:github-actions", "deployment:Docker", "deployment:docker-compose"]
```

| Schlüssel | Bedeutung |
| --- | --- |
| `managed` | Kennzeichnet den Ordner als fastkit-Projekt. `fastkit addroute`, `fastkit doctor` und `fastkit deleteproject` suchen nach diesem Schlüssel. |
| `version` | Die fastkit-Version, mit der das Projekt erstellt wurde. |
| `template` | Das Template, von dem das Projekt ausging. |
| `preset` | Das Preset der Stufe; fehlt bei `hello`. |
| `package_manager` | Der Paketmanager, für den das Projekt eingerichtet wurde; `fastkit runserver` verwendet ihn in den Befehlen, die es ausgibt, wenn `.venv` fehlt. |
| `app_module` | Die Anwendung, die `fastkit runserver` startet (`main:app` bei `hello`, `src.main:app` bei `single-file` und `layered`). |
| `features` | Die ausgewählten Optionen im Format `axis:option`; leer, wenn kein Feature ausgewählt wurde. |

Außerdem beginnt die `description` in `[project]` mit `[FastAPI-fastkit templated]`.

Behalte den Block bei, wenn du `pyproject.toml` bearbeitest: Ohne ihn braucht `fastkit doctor` die Option `--force` und überspringt die Prüfungen, die den Block auswerten.

## Die Liste „Next steps“ in der README.md

Jede erzeugte `README.md` enthält die „Next steps“, die `fastkit init` am Ende ausgibt, hier aber für ein frisch geklontes Projekt formuliert:

- kein `cd`;
- ein Schritt, der die Umgebung anlegt;
- uvicorn zum Starten des Servers.

Die „Next steps“ stehen zwischen zwei Kommentarzeilen:

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

Wenn du Features auswählst, enthält der Block außerdem einen Abschnitt „Selected features“ mit einer Überschrift pro Option (zum Beispiel `### Database: PostgreSQL`):

- was die Option hinzufügt;
- ihre Dateien;
- ihre Einstellungen;
- einen Link zur Dokumentation.

Text außerhalb der beiden Kommentarzeilen gehört dir; wenn fastkit die README erneut schreibt, ersetzt es nur, was zwischen den beiden Zeilen steht.

## Konzeptkommentare

In einem Projekt, das aus einer Stufe erstellt wurde, erklären der Code des Templates und der Code, den Features hinzufügen, jedes FastAPI-Konstrukt dort, wo es zum ersten Mal vorkommt, mit einem zweizeiligen Kommentar: zuerst ein Satz, danach die Adresse der Seite der FastAPI-Dokumentation zu diesem Konstrukt.

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

Die Beispiel-Templates enthalten keine solchen Kommentare; die Anleitung zu den Beispielprojekten listet auf, welche Konzepte jedes einzelne zeigt.

Ein Projekt enthält höchstens einen Kommentar pro Konzept, und die Adressen stammen aus der Liste unter [FastAPI-Konzepte](levels-and-features.md#fastapi-concepts). Code, den `fastkit addroute` schreibt, enthält keine Konzeptkommentare.

## Kommentarzeilen in main.py

Templates markieren zwei Stellen in `main.py` und in dem Router-Modul, das die Router der Ressourcen sammelt (`src/api/api.py` bei `layered`, `src/app/api/router.py` bei `domain` und `production`):

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

An diesen Zeilen fügt `fastkit init` die Importe und Router-Registrierungen der ausgewählten Features ein und `fastkit addroute` die Importe und Router-Registrierungen einer neuen Ressource.

Lass beide Zeilen stehen, wenn du diese Dateien bearbeitest.

In einem `single-file`-Projekt enthält `src/main.py` außerdem `# fastkit:settings-start` und `# fastkit:settings-end` rund um die Einstellungen; fastkit verschiebt die Einstellungen nach `src/core/config.py`, wenn ein erzeugtes Modul sie braucht.
