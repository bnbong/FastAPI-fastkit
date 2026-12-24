# Mit einem Beispielprojekt starten

Neben den fünf Stufen liefert fastkit sechs Beispielprojekte mit. Jedes zeigt ein einzelnes Thema in einer funktionierenden API mit Tests.

`fastkit init --template <name>` kopiert ein Beispielprojekt unverändert; Features kannst du ihm nicht hinzufügen.

Jeder der folgenden Abschnitte beschreibt:

- was das Beispiel zeigt
- wie du es erstellst
- welche Endpunkte es bereitstellt
- was es zum Ausführen braucht

Die `README.md` des Projekts geht auf die Einzelheiten ein.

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

Die Endpunktlisten stammen aus der `/openapi.json` jedes Projekts, das direkt nach `uv sync` mit `uv run uvicorn` gestartet wurde.

Jedes Beispiel beantwortet außerdem `GET /health` mit `{"status":"ok"}`; diesen Endpunkt lassen die Tabellen weg.

## fastapi-custom-response {#fastapi-custom-response}

Eine einheitliche Response-Hülle für jede JSON-Response, auch für Fehler:

- `timestamp`
- `status`
- `code`
- `path`
- `message`

Exceptionhandler verpacken `HTTPException`, Validierungsfehler und unbehandelte Exceptions in dieselbe Hülle. Die Items liegen in einer JSON-Datei (`src/mocks/mock_items.json`), die asynchron gelesen und geschrieben wird.

Außer `uv sync` ist keine Einrichtung nötig.

Der Request unter der Tabelle zeigt eine Response mit Status 404 in der Response-Hülle.

```console
$ fastkit init --template fastapi-custom-response --project-name items_api
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace item |
| PATCH | `/api/v1/items/{item_id}` | Update item |
| DELETE | `/api/v1/items/{item_id}` | Delete item |

```console
$ curl -s http://127.0.0.1:8000/api/v1/items/999
{"timestamp":"2026-12-03T17:26:02.677Z","status":404,"code":"DATA-002","path":"/api/v1/items/999","message":"Item not found"}
```

<!-- fastkit:generated concepts handling-errors,response-model,async -->

- [Fehler behandeln](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Responsemodell – Rückgabetyp](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Nebenläufigkeit und async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## fastapi-auth-jwt {#fastapi-auth-jwt}

Benutzerkonten mit Access- und Refresh-Tokens:

- Refresh-Tokens werden bei jeder Verwendung rotiert.
- Passwörter werden mit Argon2id gehasht.
- Abhängigkeiten schützen Routen nach Rolle und nach Scope.
- Die Benutzer werden mit SQLModel gespeichert.
- Die Endpunkte für Login, Registrierung und Refresh sind durch ein Rate-Limit begrenzt.

```console
$ fastkit init --template fastapi-auth-jwt --project-name accounts
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| GET | `/ready` | Ready |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/refresh` | Refresh |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/logout-all` | Logout All |
| GET | `/api/v1/users/me` | Read Current User |
| PATCH | `/api/v1/users/me` | Update Current User |
| GET | `/api/v1/users/me/scopes` | Read Current User Scopes |
| GET | `/api/v1/users` | List Users |
| GET | `/api/v1/users/{user_id}` | Read User |

Einrichtung: Für den ersten Start ist keine nötig. Die Anwendung verwendet eine lokale SQLite-Datei (`DATABASE_URL=sqlite:///./app.db` in `.env`), und fastkit hat `.env` mit einem eindeutigen `SECRET_KEY` geschrieben.

Das Panel „Next steps“ nennt `uv run alembic upgrade head` als Schritt vor dem ersten Start.

Die README zeigt, wie du mit `DATABASE_URL` auf PostgreSQL umstellst und mit `FIRST_SUPERUSER_EMAIL` und `FIRST_SUPERUSER_PASSWORD` einen Superuser anlegst.

<!-- fastkit:generated concepts security-jwt,dependencies,sql-databases -->

- [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Abhängigkeiten](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/)

<!-- /fastkit:generated -->

## fastapi-sqlmodel {#fastapi-sqlmodel}

SQLModel auf einer asynchronen Engine, Alembic-Migrationen, eine generische CRUD-Basisklasse und Listen-Endpunkte mit Paginierung. Eine einzige `DATABASE_URL` wählt SQLite, PostgreSQL oder MySQL aus, und die Tests laufen weiterhin mit SQLite.

```console
$ fastkit init --template fastapi-sqlmodel --project-name notes
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| GET | `/ready` | Ready |
| GET | `/api/v1/items` | List Items |
| POST | `/api/v1/items` | Create Item |
| GET | `/api/v1/items/{item_id}` | Read Item |
| PUT | `/api/v1/items/{item_id}` | Replace Item |
| PATCH | `/api/v1/items/{item_id}` | Update Item |
| DELETE | `/api/v1/items/{item_id}` | Delete Item |

Einrichtung: SQLite braucht keinen Server.

Alembic verwaltet das Schema (`CREATE_TABLES_ON_STARTUP=false` in `.env`), deshalb legst du die Tabellen nach `uv sync` und vor dem ersten Start an:

```console
$ uv run alembic upgrade head
...
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create items table
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, store items.created_at with a time zone
```

Für PostgreSQL oder MySQL beschreibt der README-Abschnitt „Use PostgreSQL or MySQL“ diese Schritte:

1. Mit der mitgelieferten `docker-compose.yml` einen lokalen Server starten (`docker compose --profile postgres up -d --wait`).
2. Den Treiber installieren (`uv sync --extra postgresql` oder `--extra mysql`).
3. `DATABASE_URL` in `.env` setzen.

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [SQL (Relationale) Datenbanken](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Abhängigkeiten mit yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Lifespan-Events](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## fastapi-mcp {#fastapi-mcp}

Eine FastAPI-Anwendung, deren Item-Endpunkte zugleich MCP-Tools (Model Context Protocol) sind:

- `list_items`
- `get_item`
- `create_item`
- `replace_item`
- `update_item`
- `delete_item`

Benutzer melden sich über den OAuth2-Passwort-Flow an. Lesezugriffe auf Items sind öffentlich; für Schreibzugriffe braucht es das Token des Besitzers.

```console
$ fastkit init --template fastapi-mcp --project-name mcp_api
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| GET | `/` | Root |
| POST | `/api/v1/auth/token` | Get an access token |
| GET | `/api/v1/users/me` | Get the current user |
| GET | `/api/v1/users` | List users (superusers only) |
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create an item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace an item |
| PATCH | `/api/v1/items/{item_id}` | Update some fields of an item |
| DELETE | `/api/v1/items/{item_id}` | Delete an item |
| GET | `/api/v1/mcp-server` | Describe the MCP server |

Der MCP-Server ist unter `/mcp` eingehängt und verlangt immer eine Authentifizierung: Ohne Zugangsdaten antwortet er mit 401.

```console
$ curl -s http://127.0.0.1:8000/api/v1/mcp-server
{"enabled":true,"mount_path":"/mcp","title":"FastAPI MCP Server","description":"FastAPI endpoints exposed as MCP tools","tool_tags":["items"]}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp
401
```

Einrichtung: Der Benutzerspeicher bleibt leer, bis du deinen eigenen anbindest (`get_users_db()` in `src/auth/users.py`).

Für lokale Experimente schaltet `ENABLE_DEMO_USERS=true` in `.env` drei Demo-Konten mit öffentlich bekannten Passwörtern frei (außerhalb von `development` wird das Einschalten abgelehnt).

Der MCP-Endpunkt akzeptiert das JWT eines Benutzers oder den Schlüssel, den du in `.env` als `MCP_API_KEY` setzt. Der README-Abschnitt „MCP Authentication“ zeigt beide Wege.

<!-- fastkit:generated concepts security-jwt,dependencies -->

- [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Abhängigkeiten](https://fastapi.tiangolo.com/tutorial/dependencies/)

<!-- /fastkit:generated -->

## fastapi-llm-agent {#fastapi-llm-agent}

Ein Chat-Agent mit Claude, der seine Antwort über Server-Sent Events streamt und eine Tool-Call-Schleife mit zwei mitgelieferten Tools (`calculator`, `current_time`) ausführt. Die Unterhaltungen liegen im Arbeitsspeicher, hinter einer Schnittstelle, die du austauschen kannst.

Die Tests ersetzen den Anthropic-Client durch eine geskriptete Attrappe, sodass sie weder einen Schlüssel noch Netzwerkzugriff brauchen.

```console
$ fastkit init --template fastapi-llm-agent --project-name chat_agent
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| POST | `/api/v1/chat` | Chat |
| GET | `/api/v1/conversations/{conversation_id}` | Read Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |

Einrichtung: Für die Tests und die Endpunkte ist keine nötig. Die Anwendung startet ohne Schlüssel, und ihre 88 Tests laufen mit `uv run pytest` fehlerfrei durch.

Für einen echten Chat brauchst du einen API-Schlüssel von Anthropic:

1. Setze `ANTHROPIC_API_KEY` in `.env` (fastkit lässt den Wert leer).
2. Sende mit `bash scripts/chat.sh "What is 12 * 34?"` eine Nachricht.

Wenn du stattdessen ein Anthropic-kompatibles Gateway nutzen möchtest, setze `LLM_BASE_URL` und, falls das Gateway Bearer-Authentifizierung verwendet, zusätzlich `LLM_AUTH_TOKEN`.

<!-- fastkit:generated concepts async,settings -->

- [Nebenläufigkeit und async / await](https://fastapi.tiangolo.com/async/)
- [Einstellungen und Umgebungsvariablen](https://fastapi.tiangolo.com/advanced/settings/)

<!-- /fastkit:generated -->

## fastapi-report-worker {#fastapi-report-worker}

Gib einen Bericht frei, stoppe die API und führe `uv run python -EBS -m src.worker work` aus. Starte die API neu, um das Ergebnis abzurufen. Die README des Projekts erklärt `REPORT_DB` und `REPORT_KEY`. Der Test verwendet eine temporäre SQLite-Datei.

```console
$ fastkit init --template fastapi-report-worker --project-name closing
```

| Methode | Pfad | Zusammenfassung |
|---|---|---|
| POST | `/api/v1/reports/{key}` | Approve Report |
| GET | `/api/v1/reports/{key}` | Read Report |
