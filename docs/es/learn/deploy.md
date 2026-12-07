# Despliega en producción

En esta página:

- creas `shop` en el nivel `production`
- lo ejecutas en contenedores
- lo revisas antes de publicarlo

Aprendes:

- cómo lee FastAPI la configuración de cada entorno
- cómo el flujo de password de OAuth2 con tokens JWT protege un endpoint
- qué hace un middleware (aquí, un ID de request y logs estructurados)
- cómo se ejecuta FastAPI en un contenedor con las sondas `/health` y `/ready`

También conoces:

- el conjunto de funcionalidades `production` de fastkit
- el servicio `migrate` de su archivo de Docker Compose
- `fastkit doctor`

## Crea el proyecto

El nivel `production` es el nivel `domain` con un conjunto de funcionalidades. Igual que en la página anterior, usa una carpeta en la que todavía no exista ningún `shop`:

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

Junto al dominio `items`, `src/app/domains/` tiene un dominio `auth`, y `src/app/logging_config.py` configura los logs. `README.md` describe cada funcionalidad en «Selected features».

## Configuración y secretos

`src/app/core/config.py` lee la configuración de las variables de entorno y de `.env`. Una variable de entorno tiene prioridad sobre la entrada del mismo nombre en `.env`.

fastkit escribió `.env` con una clave única (`SECRET_KEY=...`), y Git ignora `.env`. La clave firma los tokens de acceso que verás más abajo, así que debe mantenerse en secreto.

La opción de configuración `ENVIRONMENT` vale `development`, `staging` o `production`, y fuera del entorno de desarrollo la aplicación se niega a arrancar con una clave débil:

```console
$ uv sync -q
$ env ENVIRONMENT=production SECRET_KEY=too-short uv run uvicorn src.app.main:app
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti...ECRET_KEY': 'too-short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## Ejecuta la aplicación en contenedores

Una imagen de contenedor contiene tu aplicación junto con Python y sus paquetes, así que se ejecuta igual en cualquier lugar donde funcione Docker. El `Dockerfile` describe la imagen:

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

`docker-compose.yml` inicia tres servicios:

- `postgres` (la base de datos)
- `migrate` (ejecuta `alembic upgrade head` una vez y termina)
- `app`, que solo arranca cuando la base de datos está sana y la migración ha terminado con éxito

Así, cada revisión de `alembic/versions/` se ejecuta contra esa base de datos, de modo que debes leer y probar una revisión autogenerada antes de que llegue allí. Alembic ve, por ejemplo, una columna renombrada como una columna eliminada más una nueva.

Construye e inicia los contenedores y después llama a las sondas:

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

`/health` responde mientras el proceso esté en marcha. El `HEALTHCHECK` de la imagen lo llama.

`/ready` además comprueba la base de datos y responde 503 cuando no puede alcanzarla, de modo que una plataforma que ejecuta contenedores puede enviar tráfico solo a un contenedor que esté listo.

!!! note "Compose ejecuta la aplicación en modo de desarrollo"
    Los contenedores también leen `.env`. Este archivo define `ENVIRONMENT=development`, que tiene prioridad sobre el `ENVIRONMENT=production` de la imagen, así que `docker compose up` ejecuta la aplicación en modo de desarrollo. El README y los comentarios de `docker-compose.yml` lo advierten.

Para el modo de producción:

1. Añade `ENVIRONMENT=production` en `environment:` del servicio `app` (esas entradas tienen prioridad sobre `.env`):

    ```yaml title="docker-compose.yml"
        environment:
          - DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}@postgres:5432/${POSTGRES_DB:-dbname}
          - ENVIRONMENT=production
    ```

2. Vuelve a crear el contenedor de la aplicación:

    ```console
    $ docker compose up -d
    ...
    $ docker compose exec app printenv ENVIRONMENT
    production
    ```

!!! warning "Define la cuenta de la base de datos antes del primer arranque"
    El usuario, la contraseña y el nombre de la base de datos tienen como valores por defecto `user`, `password` y `dbname`. `docker-compose.yml` los lee como `${POSTGRES_USER:-user}`, `${POSTGRES_PASSWORD:-password}` y `${POSTGRES_DB:-dbname}`, desde la shell o desde `.env`, tanto para el servicio `postgres` como para la `DATABASE_URL` de `app` y `migrate`.

    Defínelos antes del primer `docker compose up`: PostgreSQL crea la cuenta solo cuando su volumen está vacío.

    Si los cambias después, solo cambia lo que envía la aplicación, y esta ya no puede conectarse. En ese caso, cambia la cuenta dentro de PostgreSQL o elimina el volumen con `docker compose down -v`, que borra los datos.

!!! warning "El modo de producción no añade HTTPS"
    `ENVIRONMENT=production` no cifra el tráfico, y los requests de más abajo envían una contraseña y un token. Antes de exponer la aplicación, coloca delante de ella un proxy o una plataforma que termine las conexiones HTTPS. Consulta [Sobre HTTPS](https://fastapi.tiangolo.com/deployment/https/).

## Protege un endpoint

En el flujo de password de OAuth2, un cliente envía una dirección de correo electrónico y una contraseña a un endpoint de token y recibe un token de acceso.

Este flujo es adecuado para los clientes propios de la aplicación, como su propia página web o su aplicación móvil. Los clientes de terceros usan otro flujo, como el flujo de código de autorización.

Un token de acceso JWT es una cadena firmada que identifica al usuario e indica una hora de caducidad. El cliente lo devuelve en la cabecera `Authorization: Bearer <token>`, y el servidor comprueba la firma con `SECRET_KEY`.

En `src/app/domains/auth/dependencies.py`, una dependencia convierte la cabecera en el usuario que ha iniciado sesión:

```python title="src/app/domains/auth/dependencies.py"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
# ...
async def get_current_user(token: TokenDep, users: UserRepositoryDep) -> User:
    """Resolve the bearer token into a live, active account."""
# ...
CurrentUser = Annotated[User, Depends(get_current_user)]
```

`OAuth2PasswordBearer` lee el token de la cabecera y responde 401 cuando falta. Además, da a Swagger UI en `/docs` su botón «Authorize».

`get_current_user` comprueba el token y carga la cuenta, o responde 401.

Un endpoint que declara `current_user: CurrentUser` solo se ejecuta para un usuario que ha iniciado sesión, como hace `GET /api/v1/users/me`.

Pruébalo:

1. Regístrate.
2. Obtén un token. El endpoint de token lee un formulario, no JSON, y `username` lleva el correo electrónico.
3. Guarda el valor de `access_token` en una variable de la shell: `TOKEN=...`.
4. Llama al endpoint sin el token y después con él. El último request también envía su propio ID de request.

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

![Swagger UI de la aplicación shop del nivel production con el diálogo «Authorize» de OAuth2PasswordBearer abierto, el nombre de usuario y la contraseña rellenados y, detrás, GET /api/v1/users/me](../img/2.0/deploy-swagger-authorize.png)

## Logs y middleware

Un middleware es código que se ejecuta alrededor de cada request: antes del endpoint y después del response.

`src/app/logging_config.py` añade uno que asigna un ID a cada request (el `X-Request-ID` propio del cliente o uno nuevo aleatorio) y lo devuelve en la cabecera `X-Request-ID`, como en los responses de arriba:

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

Entre medias, `await call_next(request)` deja que el endpoint responda, y después el middleware escribe una línea de acceso para el request.

El mismo archivo escribe cada línea de log como un objeto JSON, en el que las herramientas de logs pueden buscar por campo:

```console
$ docker compose logs app
...
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 401", "request_id": "b6354ce0dfad4b76acb25d2f128f2cb2", "method": "GET", "path": "/api/v1/users/me", "status_code": 401, "duration_ms": 0.51, "client": "192.168.176.1"}
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 200", "request_id": "ada-1", "method": "GET", "path": "/api/v1/users/me", "status_code": 200, "duration_ms": 3.51, "client": "192.168.176.1"}
```

El middleware establece el id antes de `call_next` y lo borra después de la línea de acceso. Las líneas que tus endpoints y dependencias escriben en el log entre esos dos momentos llevan el id, y la línea de acceso también. Así puedes encontrar las líneas de un request concreto a partir del `X-Request-ID` que te comunique un cliente.

El traceback que uvicorn escribe para una excepción no controlada se escribe después y muestra `"request_id": "-"`. La línea de acceso de ese request (código 500) sí tiene el id.

## Integración continua

`.github/workflows/test.yml` se ejecuta en cada push a `main` y en cada pull request en GitHub. Después de instalar `requirements-dev.txt`, ejecuta los comandos de abajo.

Antes de hacer push, `uv run bash scripts/lint.sh` ejecuta black, isort, mypy y `ruff check`, y `uv run pytest` ejecuta las pruebas. El proyecto generado pasa todas estas comprobaciones, además de `ruff format --check .` (101 pruebas):

```yaml title=".github/workflows/test.yml"
      - name: Lint
        run: |
          ruff check .
          ruff format --check .

      - name: Run tests
        run: pytest
```

## Antes de publicar

`fastkit doctor` revisa un proyecto generado en busca de problemas conocidos, como un `.env` incluido en un commit de Git o una `SECRET_KEY` de ejemplo. Algunas revisiones necesitan un repositorio de Git:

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

Termina con el código de salida 1 cuando queda algún problema, así que un job de CI también puede ejecutarlo. [Revisa y corrige un proyecto](../how-to/doctor.md) muestra cómo corrige lo que encuentra.

Cuando termines, `docker compose down -v --rmi local` detiene los contenedores y los elimina junto con el volumen de la base de datos y la imagen de la aplicación.

## Documentación de FastAPI

<!-- fastkit:generated concepts security-jwt,middleware,deployment-docker -->

- [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [FastAPI en contenedores - Docker](https://fastapi.tiangolo.com/deployment/docker/)

<!-- /fastkit:generated -->

## Siguiente

Aquí termina la sección «Aprender». Las guías prácticas tratan tareas concretas, empezando por [Elige un nivel o un ejemplo](../how-to/choose-a-level.md), y la [Referencia de la CLI](../reference/cli.md) enumera todos los comandos y opciones.
