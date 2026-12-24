# Stufen und Features

Diese Seite listet auf, was `fastkit init` erstellen kann:

- die fünf Stufen;
- die Feature-Optionen und die Regeln zwischen ihnen;
- die Paketmanager;
- die Beispielprojekte.

Die Tabellen stammen aus dem Katalog, den auch die Kommandozeile und der Web-Generator lesen.

[Stufe wählen](../how-to/choose-a-level.md) und [Features anpassen](../how-to/customise-features.md) zeigen, wie du sie auswählst.

## Stufen

<!-- fastkit:generated levels -->

| Stufe | Beschreibung | Template | Frage nach der Datenbank | Zuerst lesen |
| --- | --- | --- | --- | --- |
| `hello` | Eine einzige main.py mit 3 Endpunkten und Daten im Arbeitsspeicher, dazu Tests. | `fastapi-hello` | Nein | Lies `main.py` von oben nach unten: Jeder Kommentar verlinkt die Seite des FastAPI-Tutorials, die diesen Code erklärt. |
| `single-file` | Die ganze Anwendung samt Einstellungen in einem Modul, dazu Tests. | `fastapi-single-module` (Preset `single-module`) | Ja (Defaultwert: None) | Lies `src/main.py`: Die Einstellungen, die Anwendung und ihre Routen stehen in einem Modul. |
| `layered` | Getrennte Schichten: Routen, CRUD, Schemas, Kernkonfiguration. | `fastapi-default` (Preset `classic-layered`) | Ja (Defaultwert: None) | Lies `src/main.py`, danach `src/api/routes/items.py`, `src/crud/items.py` und `src/schemas/items.py`. |
| `domain` | Ein Paket pro Domäne, mit Router, Service und Repository. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: None) | Lies `src/app/main.py`, danach in `src/app/domains/items/` die Dateien `router.py`, `service.py` und `repository.py`. |
| `production` | Die Stufe „Domänen“ mit PostgreSQL, Alembic, JWT, CI und Docker. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: PostgreSQL) | Lies `src/app/main.py`, danach `src/app/domains/items/`; die README.md beschreibt jedes ausgewählte Feature. |

<!-- /fastkit:generated -->

`hello` kopiert `fastapi-hello` unverändert und nimmt keine Feature-Optionen an. Jede der anderen Stufen nennt ein Preset, und das Preset nennt das Template, von dem das Projekt ausgeht.

`production` ist das Preset `domain-starter` mit einer festen Auswahl obendrauf:

- PostgreSQL;
- Alembic;
- JWT;
- Coverage;
- strukturiertes Logging;
- ruff;
- GitHub Actions;
- Docker;
- docker-compose.

Diese Auswahl kannst du im Anpassungsschritt oder mit `--feature` ändern.

Konfigurationsdateien aus fastkit 1.x, die das Preset `minimal` nennen, lassen sich weiterhin laden: `minimal` steht jetzt für `single-module`.

## Wo die erzeugten Dateien liegen

Jedes Preset legt die Module, die Features erzeugen, neben den eigenen Code des Templates:

| Modul | `single-module` (`single-file`) | `classic-layered` (`layered`) | `domain-starter` (`domain`, `production`) |
| --- | --- | --- | --- |
| Einstellungen | `src/main.py`; `src/core/config.py`, sobald ein erzeugtes Modul sie liest | `src/core/config.py` | `src/app/core/config.py` |
| Datenbank | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| Authentifizierung | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| Readiness-Probe (mit einer Datenbank oder einem Redis-Cache) | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| Paginierung | `src/core/pagination.py`, wenn Features ausgewählt sind | `src/core/pagination.py` | `src/app/core/pagination.py` |

Erzeugte Module lesen ihre Konfiguration aus dem Einstellungsmodul, das `.env` lädt.

Mit `layered`, `domain` oder `production` und PostgreSQL, MySQL oder SQLite speichert die Beispiel-API `/items` ihre Items in dieser Datenbank. Mit MongoDB oder Redis behält sie ihren eigenen Speicher, und fastkit weist in einem Hinweis und in der `README.md` darauf hin.

## Test- und Lint-Werkzeuge

| Stufe | Entwicklungsabhängigkeiten | Werkzeugeinstellungen |
| --- | --- | --- |
| `hello` | pytest, httpx | `[tool.pytest.ini_options]` in `pyproject.toml` |
| `single-file` | pytest, pytest-cov, httpx, black, isort, mypy, ruff | `pyproject.toml`: pytest, coverage, black, isort, mypy und ruff |
| `layered`, `domain` | dieselben | dieselben, dazu `scripts/lint.sh` (black, isort, `mypy src`, `ruff check`) |
| `production` | dieselben, dazu aiosqlite, httpx2 und pytest-asyncio | dieselben |

`uv run pytest --cov` meldet auf jeder Stufe oberhalb von `hello` die Testabdeckung.

Wenn du Features auswählst, schreibt fastkit außerdem eine `conftest.py` in das Wurzelverzeichnis des Projekts. Sie setzt Einstellungen, die nur für Tests gelten, bevor die Tests die Anwendung importieren.

## Wie Features in main.py eingebunden werden

Jede Stufe behält die `main.py` des Templates. fastkit bindet jedes Feature an zwei Kommentarzeilen in dieser Datei ein:

- `# fastkit:imports`: die Importzeilen der erzeugten Module.
- `# fastkit:routes`: eine Anweisung pro Feature. Fachliche Router wie die Authentifizierungsrouten werden unter `settings.API_V1_PREFIX` eingehängt (Defaultwert: `/api/v1`); der Lifespan-Router der Datenbank und die Probe `/ready` werden im Wurzelpfad eingehängt.

Die Einrichtung von Middleware, etwa `setup_logging(app)` für strukturiertes Logging, steht oberhalb des CORS-Blocks, damit CORS die äußerste Middleware bleibt.

`fastkit --debug init` gibt eine Zeile `Wired generated features into src/app/main.py: ...` aus, in der steht, was fastkit hinzugefügt hat.

## Was fastkit nicht ändert

fastkit ändert die `main.py` eines Templates nur, indem es an den beiden Kommentarzeilen Importzeilen und einzelne Anweisungen hinzufügt. Den Code des Templates und seinen Lifespan schreibt es nicht um: Ein Feature, das beim Startup oder beim Herunterfahren etwas erledigen muss, bringt diese Arbeit in seinem eigenen Router mit.

Die einzige Ausnahme ist `single-file`: Wenn ein erzeugtes Modul die Einstellungen braucht, verschiebt fastkit sie von `src/main.py` nach `src/core/config.py` und gibt einen Hinweis aus, weil das Modul sonst `src.main` importieren müsste.

## Features {#features}

<!-- fastkit:generated features -->

### Datenbank

Auswahl von Datenbank und ORM. Wähle eine Option mit `--database OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | PostgreSQL über asynchrones SQLAlchemy (asyncpg) | `asyncpg`, `sqlalchemy[asyncio]` |  | [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | MySQL über asynchrones SQLAlchemy (aiomysql) | `aiomysql[rsa]`, `sqlalchemy[asyncio]` |  | [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | MongoDB über den asynchronen Client von PyMongo | `pymongo>=4.13` |  | [Lifespan-Events](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | Redis als Key-Value-Speicher (asyncio-Client von redis-py) | `redis[hiredis]` |  | [Lifespan-Events](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | SQLite-Datei über asynchrones SQLAlchemy (aiosqlite), ohne Server | `sqlalchemy[asyncio]`, `aiosqlite` |  | [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### Authentifizierung

Authentifizierung und Autorisierung von Benutzern. Wähle eine Option mit `--feature authentication=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `JWT` | OAuth2-Passwort-Flow mit JWT (für APIs empfohlen) | `pyjwt[crypto]`, `pwdlib[argon2]`, `email-validator`, `python-multipart` |  | [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | OAuth2 mit authlib | `authlib`, `itsdangerous`, `httpx2` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | Vollständige Benutzerverwaltung (JWT; nur SQL-Datenbanken) | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | Klassische sitzungsbasierte Authentifizierung | `itsdangerous`, `pwdlib[argon2]`, `email-validator` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Hintergrundtasks

Verarbeitung von Hintergrundtasks. Wähle eine Option mit `--feature async_tasks=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Celery` | Celery-Worker mit Redis als Broker | `celery[redis]`, `redis[hiredis]` |  | [Hintergrundtasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | Dramatiq-Worker mit Redis als Broker | `dramatiq[redis]`, `redis[hiredis]` |  | [Hintergrundtasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### Tests

Test-Framework und Werkzeuge. Wähle eine Option mit `--feature testing=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Basic` | pytest + httpx zum Testen der API |  | `pytest`, `pytest-asyncio`, `httpx`, `httpx2` | [Testen](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | Basic + Testabdeckung |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2` | [Testen](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | Coverage + faker + factory-boy für Fixtures |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2`, `faker`, `factory-boy` | [Testen](https://fastapi.tiangolo.com/tutorial/testing/) |

### Caching

Caching von Responses und Daten. Wähle eine Option mit `--feature caching=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Redis` | Response-Caching in Redis (fastapi-cache2) | `redis[hiredis]`, `fastapi-cache2`, `jinja2` |  | [Dokumentation](https://github.com/long2ice/fastapi-cache) |

### Monitoring

Überwachung und Logging der Anwendung. Wähle eine Option mit `--feature monitoring=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Loguru` | Erweitertes Logging mit Loguru | `loguru` |  | [Dokumentation](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | Verteiltes Tracing und Metriken | `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-exporter-otlp-proto-http` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Prometheus-Metriken | `prometheus-client`, `prometheus-fastapi-instrumentator` |  | [Dokumentation](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### Hilfsmittel

Zusätzliche Hilfsmittel und Middleware. Wähle eine Option mit `--feature utilities=OPTION`; mehrere Optionen trennst du durch Kommas.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `CORS` | In jedem Projekt enthalten. |  |  | [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | Rate-Limits der API pro Client (limits) | `limits>=3.4` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | In jedem Projekt enthalten. |  |  | [Query-Parameter](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | Beispiel-Endpunkt für WebSocket (websockets) | `websockets` |  | [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/) |

### Migrationen

Migrationen des Datenbankschemas. Wähle eine Option mit `--feature migrations=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Alembic` | alembic.ini + asynchrone alembic/env.py + scripts/migrate.sh | `alembic` |  | [Dokumentation](https://alembic.sqlalchemy.org/en/latest/) |

### Entwicklerwerkzeuge

Entwicklerwerkzeuge und CI-Konfiguration. Wähle eine Option mit `--feature tooling=OPTION`; mehrere Optionen trennst du durch Kommas.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `ruff` | ruff + ruff-format-Konfiguration in pyproject.toml (ersetzt black/isort) |  | `ruff` | [Dokumentation](https://docs.astral.sh/ruff/) |
| `pre-commit` | .pre-commit-config.yaml |  | `pre-commit` | [Dokumentation](https://pre-commit.com/) |
| `github-actions` | .github/workflows/test.yml (Python 3.12) |  |  | [Dokumentation](https://docs.github.com/en/actions) |
| `devcontainer` | .devcontainer/devcontainer.json |  |  | [Dokumentation](https://containers.dev/) |
| `makefile` | Makefile mit install/test/lint/format/run |  |  | [Dokumentation](https://www.gnu.org/software/make/manual/make.html) |

### Logging

Format der Anwendungslogs. Wähle eine Option mit `--feature logging=OPTION`.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `structured` | JSON-Logs + Korrelations-Middleware für X-Request-ID (nur Standardbibliothek) |  |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Deployment

Dateien für das Deployment mit Containern. Wähle eine Option mit `--feature deployment=OPTION`; mehrere Optionen trennst du durch Kommas.

| Option | Zusammenfassung | Laufzeitpakete | Entwicklungspakete | Mehr erfahren |
| --- | --- | --- | --- | --- |
| `Docker` | Erzeugt ein Dockerfile |  |  | [FastAPI in Containern – Docker](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | Erzeugt docker-compose.yml (schließt Docker ein) |  |  | [FastAPI in Containern – Docker](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## Regeln

<!-- fastkit:generated rules -->

- Die Auswahl von `FastAPI-Users` unter „Authentifizierung“ erfordert `PostgreSQL`, `MySQL` oder `SQLite` unter „Datenbank“.
- Die Auswahl von `docker-compose` unter „Deployment“ wählt auch `Docker` unter „Deployment“ aus.
- Die Auswahl von `PostgreSQL` oder `MySQL` unter „Datenbank“ fügt `aiosqlite` (für die Entwicklung) hinzu.
- Bei `Redis` unter „Caching“ und `Celery` oder `Dramatiq` unter „Hintergrundtasks“: Redis wird sowohl für das Caching als auch für die Task-Warteschlange verwendet (gemeinsame Abhängigkeit).

<!-- /fastkit:generated -->

## Paketmanager

<!-- fastkit:generated package-managers -->

| Paketmanager | Abhängigkeitsdatei | Beschreibung |
| --- | --- | --- |
| `pip` | `requirements.txt` | Standard-Paketmanager von Python |
| `uv` | `pyproject.toml` | Schneller Python-Paketmanager |
| `pdm` | `pyproject.toml` | Moderne Verwaltung von Python-Abhängigkeiten |
| `poetry` | `pyproject.toml` | Verwaltung und Paketierung von Python-Abhängigkeiten |

<!-- /fastkit:generated -->

## Beispielprojekte

<!-- fastkit:generated examples -->

| Template | Beschreibung | Zuerst lesen |
| --- | --- | --- |
| `fastapi-custom-response` | Asynchrone API zur Verwaltung von Items mit einem eigenen Responsesystem | Lies `src/main.py`, danach `src/helper/responses.py` und `src/api/routes/items.py`, um den Aufbau der Response-Hülle zu sehen. |
| `fastapi-auth-jwt` | FastAPI mit JWT-Authentifizierung | Lies `src/app/main.py`, danach `src/app/domains/auth/` und `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI mit SQLModel | Lies `src/app/main.py`, danach `src/app/domains/items/` und `src/app/db/session.py`; die README erklärt, wie du auf PostgreSQL oder MySQL umstellst. |
| `fastapi-mcp` | FastAPI-Projekt mit MCP | Lies `src/main.py`, danach `src/mcp_server/router.py` und `src/auth/`. |
| `fastapi-llm-agent` | FastAPI-Projekt mit einem LLM-Agenten | Lies `src/app/main.py`, danach `src/app/api/chat.py` und `src/app/llm/agent.py`. |
| `fastapi-report-worker` | FastAPI-Worker mit SQLite für Berichte | Lies `src/main.py` und danach `src/worker.py`. |

<!-- /fastkit:generated -->

## FastAPI-Konzepte {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [Erste Schritte](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Pfad-Parameter](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Query-Parameter](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Requestbody](https://fastapi.tiangolo.com/tutorial/body/)
- [Responsemodell – Rückgabetyp](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Response-Statuscode](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Fehler behandeln](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Abhängigkeiten](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Abhängigkeiten mit yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Größere Anwendungen – mehrere Dateien](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Einstellungen und Umgebungsvariablen](https://fastapi.tiangolo.com/advanced/settings/)
- [Lifespan-Events](https://fastapi.tiangolo.com/advanced/events/)
- [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [Testen](https://fastapi.tiangolo.com/tutorial/testing/)
- [Hintergrundtasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [FastAPI in Containern – Docker](https://fastapi.tiangolo.com/deployment/docker/)
- [Nebenläufigkeit und async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
