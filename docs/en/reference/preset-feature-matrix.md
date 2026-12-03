# Architecture preset / feature matrix

`fastkit init` creates a project from a **level**: `hello` is the
`fastapi-hello` template as it is, and `single-file`, `layered`, `domain` and
`production` each map to an **architecture preset**
([issue #44](https://github.com/bnbong/FastAPI-fastkit/issues/44)) that
shapes the generated project's layout. Different presets ship a different
base template and put generated config files in different locations so they
sit next to the existing structure rather than in a parallel `src/config/`
tree.

This page is the source of truth for what each preset does, where files
land, and which feature combinations require manual wiring.

## Preset → base template

| Level | Preset | Base template | Description |
|---|---|---|---|
| `single-file` | `single-module` | `fastapi-single-module` | Single-file FastAPI app. Shipped `src/main.py` is preserved; its settings move to `src/core/config.py` when a generated feature needs them. |
| `layered` | `classic-layered` | `fastapi-default` | Layered split (`api/routes`, `crud`, `schemas`, `core`). Shipped `main.py` is preserved. |
| `domain` | `domain-starter` | `fastapi-domain-starter` | Domain-oriented (`src/app/domains/<concept>/`). Shipped `main.py` is preserved. |
| `production` | `domain-starter` | `fastapi-domain-starter` | The `domain` layout with PostgreSQL, Alembic, JWT, coverage, structured logs, ruff, GitHub Actions and Docker preselected. |

The `hello` level has no preset: it copies `fastapi-hello` and takes no
feature selections. The retired `minimal` preset of fastkit 1.x is an alias
of `single-module`, so saved configs that name it keep working.

## Generated file locations

| Preset | `main.py` overlay | Settings module | Database module | Auth package |
|---|---|---|---|---|
| `single-module` | preserved (template-shipped) | `src/main.py`; moves to `src/core/config.py` once a generated module reads it | `src/core/database.py` | `src/auth/` |
| `classic-layered` | preserved (template-shipped) | `src/core/config.py` | `src/core/database.py` | `src/auth/` |
| `domain-starter` | preserved (template-shipped) | `src/app/core/config.py` | `src/app/core/database.py` | `src/app/domains/auth/` |

Every preset has `core/pagination.py` (the `Page` envelope and the
`limit` / `offset` parameters); with `single-module`, fastkit writes it. Generated feature code reads its configuration from the settings
module, which loads `.env`.

## Feature support per preset

Every feature is generated for every preset. Every preset keeps the
template's `main.py` and fastkit splices each feature into it through the
`# fastkit:imports` / `# fastkit:routes` anchors:
routers are mounted under `settings.API_V1_PREFIX` (probes and `/ws` at the
root), and middleware goes above the CORS block so CORS stays outermost. The
summary line "Wired generated features into ..." lists what was added.

| Feature | Generated | Wired into `main.py` |
|---|---|---|
| **Database** (PostgreSQL, MySQL, SQLite, MongoDB) | Database module at the preset's path with a session / client dependency; the client is opened and closed with the app | The template `main.py` includes the module's `lifespan_router`. Your own routers use the dependency. With `classic-layered` or `domain-starter` and PostgreSQL, MySQL or SQLite, the example `/items` API stores its items in that database; with MongoDB or Redis it keeps its own JSON-file or in-memory store, and fastkit prints a note and adds it to `README.md` |
| **Readiness** (with a database or Redis cache) | `features/readiness.py`: `GET /ready`, 200 or 503 within a 2-second timeout | Included at the root |
| **Authentication** (JWT, FastAPI-Users, OAuth2, Session-based) | Auth package with routes and tests. Users (JWT, Session-based, FastAPI-Users) are stored in the selected SQL database or MongoDB, in memory otherwise; FastAPI-Users needs a SQL database | Auth routes under `/api/v1`; OAuth2 and Session-based also add the session middleware. A template router that already uses `/auth` or `/users` is reported as a conflict |
| **Background tasks** (Celery, Dramatiq) | `worker.py` and `features/tasks.py` | Task router under `/api/v1/tasks` |
| **Caching** (Redis) | `features/cache.py` (its router initialises the cache) | Cache router under `/api/v1/cache` |
| **Rate-Limiting** (utility) | `rate_limiting.py`, built on `limits`: `RATE_LIMIT_DEFAULT` for every route, `RATE_LIMIT_AUTH` for the auth endpoints | `setup_rate_limiting(app)` |
| **WebSocket** (utility) | `features/websocket.py` | `/ws` at the root, `GET /api/v1/connections` |
| **Pagination** (utility) | Nothing: list endpoints are always paginated. The menu no longer offers it; saved configs that list it still load | - |
| **CORS** (built in; no longer offered in the menu) | - | Every template `main.py` already contains `CORSMiddleware`, enabled only when `BACKEND_CORS_ORIGINS` lists origins; `*` turns credentials off |
| **Monitoring** | Loguru: `loguru_config.py` · OpenTelemetry: `telemetry.py` · Prometheus: none | `setup_loguru()` · `setup_telemetry(app)` · `Instrumentator().instrument(app).expose(app)` right after `app = FastAPI(...)` |
| **Logging** (structured) | `logging_config.py` | `setup_logging(app)` (request-id middleware) |
| **Migrations** (Alembic) | `alembic.ini`, `alembic/env.py`, a baseline revision (with the `items` table for `classic-layered` and `domain-starter`) and `scripts/migrate.sh` for a SQL database | - |
| **Testing** (Basic / Coverage / Advanced) | `pytest.ini`, a root `conftest.py` (in-memory SQLite, no telemetry export) and tests per feature; Advanced also adds `tests/factories.py` | - |
| **Tooling** (ruff, pre-commit, github-actions, devcontainer, makefile) | The matching config files | - |
| **Deployment** (Docker, docker-compose) | `Dockerfile` (non-root user, healthcheck on `/health`, no `.env` in the image), `.dockerignore`, `docker-compose.yml` with healthchecks and service URLs that take precedence over the URLs in `.env`; the app, `migrate` and worker share one image. With Alembic selected, a one-shot `migrate` service runs `alembic upgrade head` once the database is healthy, and the app (and worker) start only after it succeeded, so `docker compose up --build` gives a working API with its tables. With SQLite, the database file lives in the `sqlite_data` volume | - |
| **`/health`** | Always present: `{"status": "ok"}` at the root | - |

## When you'll see a "Preset compatibility" warning

fastkit warns only when it cannot find the template's `main.py` (for example,
after you moved it). The warning lists every selection you then have to
register yourself.

## What fastkit never changes

fastkit edits a template-shipped `main.py` only by adding import lines and
single module-level statements at its anchors. It does not rewrite template
code or the template's lifespan; features that need startup or shutdown work
bring it in their own router. The one exception is `single-module`: when a
generated module needs the settings, the settings block moves from
`src/main.py` to `src/core/config.py`, because the generated module would
otherwise import `src.main` circularly. The contract is:

- Selected packages are always installed (so `pip freeze` matches the
  user's intent).
- Generated modules always land at the preset-appropriate path.
- Anything that cannot be wired is reported instead of silently broken.
