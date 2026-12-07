# In Produktion deployen

Auf dieser Seite:

- erstellst du `shop` auf der Stufe `production`
- betreibst du das Projekt in Containern
- prüfst du es, bevor du es auslieferst

Du lernst:

- wie FastAPI Einstellungen pro Umgebung liest
- wie der OAuth2-Passwort-Flow mit JWT-Tokens einen Endpunkt schützt
- was eine Middleware tut (hier: eine Request-ID und strukturierte Logs)
- wie FastAPI in einem Container mit den Probes `/health` und `/ready` läuft

Außerdem lernst du Folgendes kennen:

- das Bündel `production` von fastkit
- den Dienst `migrate` in seiner Docker-Compose-Datei
- `fastkit doctor`

## Das Projekt erstellen

Die Stufe `production` ist die Stufe `domain` mit einem Bündel von Features. Verwende wie auf der vorigen Seite einen Ordner, in dem noch kein `shop` existiert:

```console
$ fastkit init --level production --name shop --no-venv -y
...
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff, github-actions; Logging: │
│                 │ structured; Deployment: Docker, docker-compose             │
...
$ cd shop
$ ls -A
.dockerignore		Dockerfile		pyproject.toml
.env			README.md		requirements-dev.txt
.env.example		alembic			requirements.txt
.gitattributes		alembic.ini		scripts
.github			conftest.py		src
.gitignore		docker-compose.yml	tests
```

Neben der Domäne `items` enthält `src/app/domains/` eine Domäne `auth`, und `src/app/logging_config.py` richtet die Logs ein. Die `README.md` beschreibt jedes Feature unter „Selected features“.

## Einstellungen und Secrets

`src/app/core/config.py` liest die Einstellungen aus Umgebungsvariablen und aus `.env`. Eine Umgebungsvariable hat Vorrang vor demselben Namen in `.env`.

fastkit hat `.env` mit einem eindeutigen Schlüssel (`SECRET_KEY=...`) geschrieben, und Git ignoriert `.env`. Der Schlüssel signiert die weiter unten beschriebenen Access-Tokens und muss deshalb geheim bleiben.

Die Einstellung `ENVIRONMENT` ist `development`, `staging` oder `production`, und außerhalb der Entwicklung verweigert die Anwendung mit einem schwachen Schlüssel den Start:

```console
$ uv sync -q
$ env ENVIRONMENT=production SECRET_KEY=too-short uv run uvicorn src.app.main:app
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti...ECRET_KEY': 'too-short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## In Containern ausführen

Ein Container-Image enthält deine Anwendung samt Python und ihren Paketen, deshalb läuft sie überall gleich, wo Docker läuft. Das `Dockerfile` beschreibt das Image:

```dockerfile title="Dockerfile"
# The image starts from the official slim Python image and adds the app on top.
# https://fastapi.tiangolo.com/deployment/docker/
FROM python:3.12-slim
# ...
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# ...
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`docker-compose.yml` startet drei Dienste:

- `postgres` (die Datenbank)
- `migrate` (führt einmal `alembic upgrade head` aus und beendet sich dann)
- `app`, der erst startet, wenn die Datenbank gesund ist und die Migration erfolgreich war

Jede Revision in `alembic/versions/` läuft dann gegen diese Datenbank. Lies und teste eine automatisch erzeugte Revision deshalb, bevor sie dort ankommt. Alembic hält eine umbenannte Spalte zum Beispiel für eine gelöschte Spalte plus eine neue.

Baue und starte die Container und rufe dann die Probes auf:

```console
$ docker compose up --build -d
...
 ✔ Container shop-postgres-1    Healthy6.7s
 ✔ Container shop-migrate-1     Exited7.6s
 ✔ Container shop-app-1         Started7.7s
$ curl -s http://127.0.0.1:8000/health
{"status":"ok"}
$ curl -s http://127.0.0.1:8000/ready
{"status":"ok"}
```

`/health` antwortet, solange der Prozess läuft. Der `HEALTHCHECK` des Images ruft diesen Endpunkt auf.

`/ready` prüft zusätzlich die Datenbank und antwortet mit 503, wenn sie nicht erreichbar ist. So kann eine Plattform, die Container betreibt, Traffic nur an einen Container senden, der bereit ist.

!!! note "Compose startet die Anwendung im Entwicklungsmodus"
    Auch die Container lesen `.env`. Die Datei setzt `ENVIRONMENT=development`, und das hat Vorrang vor `ENVIRONMENT=production` aus dem Image, daher startet `docker compose up` die Anwendung im Entwicklungsmodus. Die README und die Kommentare in `docker-compose.yml` weisen darauf hin.

Für den Produktionsmodus:

1. Füge `ENVIRONMENT=production` unter `environment:` des Dienstes `app` hinzu (Einträge dort haben Vorrang vor `.env`):

    ```yaml title="docker-compose.yml"
        environment:
          - DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}@postgres:5432/${POSTGRES_DB:-dbname}
          - ENVIRONMENT=production
    ```

2. Erstelle den App-Container neu:

    ```console
    $ docker compose up -d
    ...
    $ docker compose exec app printenv ENVIRONMENT
    production
    ```

!!! warning "Das Datenbankkonto vor dem ersten Start festlegen"
    Benutzer, Passwort und Name der Datenbank sind standardmäßig `user`, `password` und `dbname`. `docker-compose.yml` liest sie als `${POSTGRES_USER:-user}`, `${POSTGRES_PASSWORD:-password}` und `${POSTGRES_DB:-dbname}` aus der Shell oder aus `.env`, sowohl für den Dienst `postgres` als auch für die `DATABASE_URL` von `app` und `migrate`.

    Setze sie vor dem ersten `docker compose up`: PostgreSQL legt das Konto nur an, wenn sein Volume leer ist.

    Änderst du sie später, ändert sich nur, was die Anwendung sendet, und sie kann sich nicht mehr verbinden. Ändere dann das Konto innerhalb von PostgreSQL oder entferne das Volume mit `docker compose down -v`, wodurch die Daten gelöscht werden.

!!! warning "Der Produktionsmodus bringt kein HTTPS mit"
    `ENVIRONMENT=production` verschlüsselt den Datenverkehr nicht, und die folgenden Requests senden ein Passwort und ein Token. Bevor du die Anwendung öffentlich erreichbar machst, stelle ihr einen Proxy oder eine Plattform voran, die HTTPS terminiert. Siehe [Über HTTPS](https://fastapi.tiangolo.com/deployment/https/).

## Einen Endpunkt schützen

Im OAuth2-Passwort-Flow sendet ein Client eine E-Mail-Adresse und ein Passwort an einen Token-Endpunkt und erhält ein Access-Token.

Dieser Flow eignet sich für die eigenen Clients der Anwendung, etwa ihre eigene Webseite oder mobile App. Clients anderer Anbieter verwenden einen anderen Flow, zum Beispiel den Authorization-Code-Flow.

Ein JWT-Access-Token ist ein signierter String, der den Benutzer und einen Ablaufzeitpunkt nennt. Der Client sendet es im Header `Authorization: Bearer <token>` zurück, und der Server prüft die Signatur mit `SECRET_KEY`.

In `src/app/domains/auth/dependencies.py` macht eine Abhängigkeit aus dem Header den angemeldeten Benutzer:

```python title="src/app/domains/auth/dependencies.py"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
# ...
async def get_current_user(token: TokenDep, users: UserRepositoryDep) -> User:
    """Resolve the bearer token into a live, active account."""
# ...
CurrentUser = Annotated[User, Depends(get_current_user)]
```

`OAuth2PasswordBearer` liest das Token aus dem Header und antwortet mit 401, wenn es fehlt. Außerdem erhält Swagger UI unter `/docs` dadurch seinen Button „Authorize“.

`get_current_user` prüft das Token und lädt das Konto oder antwortet mit 401.

Ein Endpunkt, der `current_user: CurrentUser` deklariert, läuft nur für einen angemeldeten Benutzer, wie `GET /api/v1/users/me`.

Probiere es aus:

1. Registriere dich.
2. Hol dir ein Token. Der Token-Endpunkt liest ein Formular, kein JSON, und `username` enthält die E-Mail-Adresse.
3. Lege den Wert von `access_token` in einer Shell-Variable ab: `TOKEN=...`.
4. Rufe den Endpunkt erst ohne Token auf, dann mit Token. Der letzte Request sendet außerdem seine eigene Request-ID.

```console
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"email": "ada@example.com", "password": "correct-horse-battery"}'
{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token -d "username=ada@example.com" -d "password=correct-horse-battery"
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc5NjMxNzM5NiwiZXhwIjoxNzk2MzE5MTk2fQ.Jkd-gVyg3b9HxgmWbR3-BdraUWRhw826EzDFjlEfifg","token_type":"bearer","expires_in":1800}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me
HTTP/1.1 401 Unauthorized
...
x-request-id: b6354ce0dfad4b76acb25d2f128f2cb2

{"detail":"Not authenticated"}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me -H "Authorization: Bearer $TOKEN" -H "X-Request-ID: ada-1"
HTTP/1.1 200 OK
...
x-request-id: ada-1

{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
```

![Swagger UI des production-Projekts shop mit geöffnetem Dialog „Authorize“ für OAuth2PasswordBearer, ausgefülltem Benutzernamen und Passwort und GET /api/v1/users/me im Hintergrund](../img/2.0/deploy-swagger-authorize.png)

## Logs und Middleware

Eine Middleware ist Code, der um jeden Request herum läuft: vor dem Endpunkt und nach der Response.

`src/app/logging_config.py` fügt eine Middleware hinzu, die jedem Request eine ID gibt (die eigene `X-Request-ID` des Clients oder eine neue zufällige) und sie im Header `X-Request-ID` zurückgibt, wie in den Responses oben:

```python title="src/app/logging_config.py"
# A middleware runs around every request: this one tags it and its logs with an id.
# https://fastapi.tiangolo.com/tutorial/middleware/
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach an id to every request and expose it on the response."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        # ...
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
```

Dazwischen lässt `await call_next(request)` den Endpunkt antworten, und die Middleware schreibt danach eine Access-Log-Zeile für den Request.

Dieselbe Datei schreibt jede Logzeile als ein JSON-Objekt, das Log-Werkzeuge nach Feldern durchsuchen können:

```console
$ docker compose logs app
...
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 401", "request_id": "b6354ce0dfad4b76acb25d2f128f2cb2", "method": "GET", "path": "/api/v1/users/me", "status_code": 401, "duration_ms": 0.51, "client": "192.168.176.1"}
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 200", "request_id": "ada-1", "method": "GET", "path": "/api/v1/users/me", "status_code": 200, "duration_ms": 3.51, "client": "192.168.176.1"}
```

Die Middleware setzt die ID vor `call_next` und löscht sie nach der Access-Log-Zeile. Zeilen, die deine Endpunkte und Abhängigkeiten dazwischen loggen, tragen die ID, ebenso die Access-Log-Zeile. So findest du die Logzeilen eines bestimmten Requests anhand der `X-Request-ID`, die ein Client meldet.

Den Traceback von uvicorn für eine nicht behandelte Exception schreibt uvicorn erst danach, und er zeigt `"request_id": "-"`. Die Access-Log-Zeile dieses Requests (Status 500) enthält die ID.

## Continuous Integration

`.github/workflows/test.yml` läuft bei jedem Push auf `main` und bei jedem Pull Request auf GitHub. Nach der Installation von `requirements-dev.txt` führt der Workflow die folgenden Befehle aus.

Bevor du pushst, führt `uv run bash scripts/lint.sh` black, isort, mypy und `ruff check` aus, und `uv run pytest` führt die Tests aus. Das erzeugte Projekt besteht alle diese Prüfungen und ebenso `ruff format --check .` (101 Tests):

```yaml title=".github/workflows/test.yml"
      - name: Lint
        run: |
          ruff check .
          ruff format --check .

      - name: Run tests
        run: pytest
```

## Vor der Auslieferung

`fastkit doctor` prüft ein erzeugtes Projekt auf bekannte Probleme, etwa eine in Git committete `.env` oder einen `SECRET_KEY` aus dem Beispiel. Manche Prüfungen brauchen ein Git-Repository:

```console
$ git init -q
$ git add .
$ fastkit doctor
...
┃Check                 ┃ Status  ┃ Severity ┃ Details                          ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│env-tracked           │ ok      │ -        │ No .env file is committed to git │
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

Der Befehl endet mit dem Status 1, solange ein Problem bestehen bleibt, daher kann ihn auch ein CI-Job ausführen. [Ein Projekt prüfen und Probleme beheben](../how-to/doctor.md) zeigt, wie er die gefundenen Probleme behebt.

Wenn du fertig bist, stoppt `docker compose down -v --rmi local` die Container und entfernt sie, das Datenbank-Volume und das Image der Anwendung.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts security-jwt,middleware,deployment-docker -->

- [OAuth2 mit Passwort (und Hashing), Bearer mit JWT-Tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [FastAPI in Containern – Docker](https://fastapi.tiangolo.com/deployment/docker/)

<!-- /fastkit:generated -->

## Weiter

Hier endet der Lernpfad. Die Anleitungen behandeln einzelne Aufgaben, beginnend mit [Eine Stufe oder ein Beispiel wählen](../how-to/choose-a-level.md), und die [CLI-Referenz](../reference/cli.md) führt jeden Befehl und jede Option auf.
