# Empieza con un proyecto de ejemplo

Además de los cinco niveles, fastkit incluye seis proyectos de ejemplo. Cada uno muestra un único tema en una API que funciona y que tiene pruebas.

`fastkit init --template <name>` copia uno de ellos tal como es; no puedes añadirle funcionalidades.

Cada sección de esta página explica:

- qué muestra el ejemplo
- cómo crearlo
- qué endpoints sirve
- qué necesita para ejecutarse

El `README.md` del proyecto entra en los detalles.

<!-- fastkit:generated examples -->

| Plantilla | Descripción | Qué leer primero |
| --- | --- | --- |
| `fastapi-custom-response` | API asíncrona de gestión de ítems con un sistema de responses personalizado | Lee `src/main.py` y después `src/helper/responses.py` y `src/api/routes/items.py` para ver el envoltorio de los responses. |
| `fastapi-auth-jwt` | FastAPI con autenticación JWT | Lee `src/app/main.py` y después `src/app/domains/auth/` y `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI con SQLModel | Lee `src/app/main.py` y después `src/app/domains/items/` y `src/app/db/session.py`; el README explica cómo cambiar a PostgreSQL o MySQL. |
| `fastapi-mcp` | Proyecto FastAPI con MCP | Lee `src/main.py` y después `src/mcp_server/router.py` y `src/auth/`. |
| `fastapi-llm-agent` | Proyecto FastAPI con un agente LLM | Lee `src/app/main.py` y después `src/app/api/chat.py` y `src/app/llm/agent.py`. |
| `fastapi-report-worker` | Worker de FastAPI con SQLite para informes | Lee `src/main.py` y después `src/worker.py`. |

<!-- /fastkit:generated -->

Las listas de endpoints provienen del `/openapi.json` de cada proyecto, que se inició con `uv run uvicorn` justo después de `uv sync`.

Todos los ejemplos responden además a `GET /health` con `{"status":"ok"}`, que las tablas omiten.

## fastapi-custom-response {#fastapi-custom-response}

Un mismo envoltorio para todos los responses JSON, incluidos los errores, con estos campos:

- `timestamp`
- `status`
- `code`
- `path`
- `message`

Los manejadores de excepciones envuelven `HTTPException`, los errores de validación y las excepciones no controladas en ese mismo envoltorio. Los ítems se guardan en un archivo JSON (`src/mocks/mock_items.json`), que se lee y se escribe de forma asíncrona.

No necesita ninguna preparación aparte de `uv sync`.

El request que aparece después de la tabla muestra un 404 dentro del envoltorio.

```console
$ fastkit init --template fastapi-custom-response --project-name items_api
```

| Método | Path | Resumen |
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

- [Manejo de errores](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Modelo de response - tipo de retorno](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Concurrencia y async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## fastapi-auth-jwt {#fastapi-auth-jwt}

Cuentas con tokens de acceso y de actualización:

- Los tokens de actualización rotan en cada uso.
- Las contraseñas se guardan con un hash Argon2id.
- Las dependencias protegen las rutas por rol y por scope.
- Los usuarios se guardan con SQLModel.
- Los endpoints de inicio de sesión, registro y renovación de tokens tienen límite de requests.

```console
$ fastkit init --template fastapi-auth-jwt --project-name accounts
```

| Método | Path | Resumen |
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

Preparación: ninguna para una primera ejecución. La aplicación usa un archivo SQLite local (`DATABASE_URL=sqlite:///./app.db` en `.env`), y fastkit escribió `.env` con una `SECRET_KEY` única.

El panel «Next steps» muestra `uv run alembic upgrade head` como paso previo al primer arranque.

El README explica cómo pasar a PostgreSQL con `DATABASE_URL` y cómo crear un superusuario inicial con `FIRST_SUPERUSER_EMAIL` y `FIRST_SUPERUSER_PASSWORD`.

<!-- fastkit:generated concepts security-jwt,dependencies,sql-databases -->

- [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Dependencias](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/)

<!-- /fastkit:generated -->

## fastapi-sqlmodel {#fastapi-sqlmodel}

SQLModel sobre un motor asíncrono, migraciones de Alembic, una clase base genérica de CRUD y endpoints de listado paginados. Una sola `DATABASE_URL` elige SQLite, PostgreSQL o MySQL, y las pruebas siguen usando SQLite.

```console
$ fastkit init --template fastapi-sqlmodel --project-name notes
```

| Método | Path | Resumen |
|---|---|---|
| GET | `/ready` | Ready |
| GET | `/api/v1/items` | List Items |
| POST | `/api/v1/items` | Create Item |
| GET | `/api/v1/items/{item_id}` | Read Item |
| PUT | `/api/v1/items/{item_id}` | Replace Item |
| PATCH | `/api/v1/items/{item_id}` | Update Item |
| DELETE | `/api/v1/items/{item_id}` | Delete Item |

Preparación: SQLite no necesita servidor.

Alembic se encarga del esquema (`CREATE_TABLES_ON_STARTUP=false` en `.env`), así que crea las tablas después de `uv sync` y antes del primer arranque:

```console
$ uv run alembic upgrade head
...
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create items table
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, store items.created_at with a time zone
```

Para PostgreSQL o MySQL, sigue la sección «Use PostgreSQL or MySQL» del README. Explica cómo:

1. Iniciar un servidor local con el `docker-compose.yml` incluido (`docker compose --profile postgres up -d --wait`).
2. Instalar el driver (`uv sync --extra postgresql` o `--extra mysql`).
3. Definir `DATABASE_URL` en `.env`.

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Dependencias con yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Eventos de lifespan](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## fastapi-mcp {#fastapi-mcp}

Una aplicación FastAPI cuyos endpoints de ítems son también herramientas MCP (Model Context Protocol):

- `list_items`
- `get_item`
- `create_item`
- `replace_item`
- `update_item`
- `delete_item`

Los usuarios inician sesión con el flujo de password de OAuth2. La lectura de ítems es pública; la escritura necesita el token del propietario.

```console
$ fastkit init --template fastapi-mcp --project-name mcp_api
```

| Método | Path | Resumen |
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

El servidor MCP está montado en `/mcp` y siempre exige autenticación: sin credenciales responde 401.

```console
$ curl -s http://127.0.0.1:8000/api/v1/mcp-server
{"enabled":true,"mount_path":"/mcp","title":"FastAPI MCP Server","description":"FastAPI endpoints exposed as MCP tools","tool_tags":["items"]}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp
401
```

Preparación: el almacén de usuarios está vacío hasta que conectes el tuyo (`get_users_db()` en `src/auth/users.py`).

Para hacer pruebas en local, `ENABLE_DEMO_USERS=true` en `.env` activa tres cuentas de demostración con contraseñas públicas (esta opción se rechaza fuera de `development`).

El endpoint MCP acepta el JWT de un usuario o la clave que definas como `MCP_API_KEY` en `.env`. La sección «MCP Authentication» del README muestra las dos formas.

<!-- fastkit:generated concepts security-jwt,dependencies -->

- [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Dependencias](https://fastapi.tiangolo.com/tutorial/dependencies/)

<!-- /fastkit:generated -->

## fastapi-llm-agent {#fastapi-llm-agent}

Un agente de chat con Claude que transmite su respuesta en streaming mediante server-sent events y ejecuta un bucle de llamadas a herramientas con dos herramientas incluidas (`calculator`, `current_time`). Las conversaciones se guardan en memoria detrás de una interfaz que puedes sustituir.

Las pruebas reemplazan el cliente de Anthropic por un cliente falso con respuestas predefinidas, así que no necesitan clave ni conexión de red.

```console
$ fastkit init --template fastapi-llm-agent --project-name chat_agent
```

| Método | Path | Resumen |
|---|---|---|
| POST | `/api/v1/chat` | Chat |
| GET | `/api/v1/conversations/{conversation_id}` | Read Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |

Preparación: ninguna para las pruebas ni para los endpoints. La aplicación arranca sin clave, y sus 88 pruebas pasan con `uv run pytest`.

Para un chat real se necesita una clave de la API de Anthropic:

1. Define `ANTHROPIC_API_KEY` en `.env` (fastkit la deja vacía).
2. Envía un mensaje con `bash scripts/chat.sh "What is 12 * 34?"`.

Para usar en su lugar un gateway compatible con Anthropic, define `LLM_BASE_URL` y, si usa autenticación bearer, `LLM_AUTH_TOKEN`.

<!-- fastkit:generated concepts async,settings -->

- [Concurrencia y async / await](https://fastapi.tiangolo.com/async/)
- [Configuraciones y variables de entorno](https://fastapi.tiangolo.com/advanced/settings/)

<!-- /fastkit:generated -->

## fastapi-report-worker {#fastapi-report-worker}

Aprueba un informe, detén la API y ejecuta `uv run python -EBS -m src.worker work`. Reinicia la API para consultar el resultado. El README del proyecto explica cómo configurar `REPORT_DB` y `REPORT_KEY`. La prueba utiliza un archivo temporal de SQLite.

```console
$ fastkit init --template fastapi-report-worker --project-name closing
```

| Método | Path | Resumen |
|---|---|---|
| POST | `/api/v1/reports/{key}` | Approve Report |
| GET | `/api/v1/reports/{key}` | Read Report |
