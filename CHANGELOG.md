# Changelog

## v2.0.0

### Breaking changes

Every template except `fastapi-hello`, the code `fastkit init` generates for its options, and `fastkit addroute` output now share one HTTP contract:

| | v1.5.2 | v2.0.0 |
|---|---|---|
| Business routes | `/items` at the root in `fastapi-default` and `fastapi-custom-response`; `init` auth routes at `/auth/...` | Under `API_V1_PREFIX` (default `/api/v1`), e.g. `/api/v1/items`, `/api/v1/auth/...` |
| Liveness | `/api/v1/health` in `fastapi-domain-starter`, `fastapi-sqlmodel`, `fastapi-auth-jwt`, `fastapi-llm-agent`; elsewhere `/health` returning `{"status": "healthy"}` | `GET /health` at the root, always `{"status": "ok"}` |
| Readiness | none | `GET /ready` where a database or cache exists: 200 `{"status": "ok"}` or 503 `{"status": "unavailable"}` |
| List endpoints | Plain JSON array (`fastapi-mcp`: `page` / `page_size`) | `limit` (1-100, default 20) and `offset`; body `{"items", "total", "limit", "offset"}` |
| Create | 201 | 201 with a `Location` header |
| Delete | 200 with a message (most templates) | 204, empty body |
| Update | PUT applied partial updates in some templates | PUT replaces the resource; PATCH updates the fields sent |
| Not found | Varies | 404 `{"detail": "<Resource> not found"}` |
| Collection path | `/items/` in `fastapi-mcp` and `fastapi-custom-response` | `/items` (no trailing slash) |
| Schemas | `ItemResponse`, `ItemPublic` | `ItemCreate`, `ItemUpdate`, `ItemRead` |

Every 401 carries `WWW-Authenticate`, and each project reads its configuration from one settings module that loads `.env`.

- **`fastkit init` is guided by default:** it asks for a project name and a level (`hello`, `single-file`, `layered`, `domain`, `production`), the database where the level has one, and whether to customise features. The stack question (`minimal` / `standard` / `full`) is gone; `--interactive` is accepted and has no effect, and `-y` uses the defaults without asking.
- **Without a terminal `init` asks nothing:** pass `--project-name` and options such as `--level`, `--database` and `--feature`, or `--config`. Answers piped to stdin are no longer read.
- **`fastkit init --template <name>` replaces `startdemo`**, which keeps working as an alias and prints a one-line note.
- **Removed templates:** `fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm` and `fastapi-empty` are gone, together with the tutorials of the first three; use `fastapi-sqlmodel` (async; SQLite, PostgreSQL or MySQL) or `fastapi-default` for new projects, or `--level single-file` instead of `fastapi-empty`. Projects generated from them keep working, and `fastkit doctor` still recognises their example secrets.
- **`minimal` preset:** it now means `single-module`, so saved configs that name `minimal` or no preset create a `fastapi-single-module` project.
- **Secrets outside development:** every template and generated settings module now refuses to start with any `ENVIRONMENT` other than `development` (`staging` or `production`) and a missing, example, or shorter than 32-byte `SECRET_KEY`. In `development` an example key only warns.
- **`fastapi-mcp`:** `API_V1_STR` is renamed `API_V1_PREFIX`, and the OpenAPI schema moves to `/openapi.json`. `POST /api/v1/auth/login` is removed (use `POST /api/v1/auth/token`), `/auth/me` becomes `GET /api/v1/users/me`, and `/auth/users` becomes `GET /api/v1/users` (superusers only). `/mcp-routes/*` is replaced by `GET /api/v1/mcp-server`. Only the six item operations are MCP tools. Send the MCP key as `X-MCP-API-Key` (`Authorization: Bearer <MCP_API_KEY>` still works) so `Authorization` can carry a user token and write tools work in API-key mode.
- **`fastapi-auth-jwt`:** a rejected refresh token returns 400 `{"error": "invalid_grant"}` instead of 401; token responses add `expires_in`; `GET /api/v1/users` returns the page envelope.
- **`fastapi-sqlmodel`:** `ItemPublic` is renamed `ItemRead`.
- **`fastapi-llm-agent`:** the server generates conversation ids. Send `conversation_id` only to continue a conversation; an unknown id returns 404.
- **`fastapi-custom-response`:** errors, including validation errors and unhandled exceptions, use the response envelope; 500 responses no longer contain exception text.
- **`init` Session-based / OAuth2:** `GET /auth/me` moves to `GET /api/v1/users/me`, and logout returns 204.
- **`init` FastAPI-Users** needs PostgreSQL, MySQL or SQLite; other database choices are rejected.
- **`init` WebSocket:** the connection list moves from `/api/v1/ws/connections` to `/api/v1/connections`; `/ws` is unchanged.
- **CLI:** `init` and `startdemo` exit with status 1 when they refuse to run or fail, including an in-place overwrite without a terminal or `--yes`; invalid options exit with status 2. `addroute` exits with status 1 on errors and refuses route names that are not lower-case ASCII. `deleteproject` exits with status 1 when the project does not exist, is not a fastkit project or cannot be deleted (declining the confirmation still exits 0). `runserver` in a project without `.venv` exits with status 1 unless you choose to continue with the current Python.
- **`init` utilities:** CORS and Pagination are no longer offered, because every project includes them, and `fastapi-pagination` is no longer installed. Rate-Limiting and WebSocket remain; saved configs that list the removed ones still load.

### CLI

- New `fastkit doctor [PATH]` checks a generated project for problems that newer templates fixed: a committed or unignored `.env`, a missing `.env.example`, example secrets, an MCP server without authentication, CORS `*` with credentials, Prometheus set up inside the lifespan, `sqlalchemy` without `greenlet`, CRLF scripts, a missing `.gitattributes`, an old `requires-python`, a pinned pre-commit Python, a commit after `yield`, `SlowAPIMiddleware`, Motor, the old pagination demo router and configuration read outside the settings module. It never prints secret values.
- `doctor --fix` shows the diff of the safe fixes and asks once (`--yes` skips the question and is required without a terminal); `--dry-run` / `--diff` only previews. `--format json` is for CI, and `--force` checks projects generated before 1.4.0. Exit status: 0 no problem left, 1 problems remain, 2 doctor could not run.
- `fastkit addroute` generates a typed CRUD resource with tests in both layouts (schemas, 201 with `Location`, 204, 404, paginated list) and adds `core/pagination.py` to older projects. The domain layout is chosen when the project has a `domains/` package. New options: `--entity` (class name), `--dry-run` (list files) and `--diff` (show changes). It refuses a route whose files already exist.
- New `init` options: `--level`, `--database`, `--feature AXIS=VALUE`, `--extra-package`, `--template`, `--in-place`, and `--name` for `--project-name`. `--database` matches its choices in any case.
- Author and email default to `git config user.name` / `user.email`, and the package manager to uv when it is installed, otherwise pip. An empty author is left out of `pyproject.toml` for every package manager (Poetry also leaves out an email without a name).
- `--save-config` works for every `init` run except `--dry-run` and records the level or template; `project_name` is the only required config key, a config can name a `level` or a `template`, and `--project-name`, `--author`, `--author-email` and `--description` override the file's values.
- A config file may set `version` (a PEP 440 version such as `1.2.0`, quoted in YAML) to give the generated project that version instead of `0.1.0`; an invalid value is reported and nothing is written.
- A prompt that gets 10 invalid answers, or whose input ends, exits with status 1. `startdemo -y` asks only for the project name, and `runserver` rejects an invalid `app_module` in `[tool.fastapi-fastkit]`.
- `init --template` and `startdemo` check the template name before they ask anything, suggest close matches and point to `fastkit list-templates`; the internal template path is shown only with `--debug`.
- After `init` or `startdemo` creates a project, fastkit prints a "Next steps" panel with the commands that apply to that run (project folder, environment, reviewing `.env`, database, server, tests, `addroute`, the next level), and puts the same list in the project's `README.md`. The old "To start your project" line is gone.
- The services step of the next steps reads correctly for one service or several.
- `runserver` in a project without `.venv` prints the commands that create it for the project's package manager (for PDM, ones that keep the `.venv` inside the project) before offering to continue. If you continue, it runs the uvicorn of the Python that runs fastkit and exits with a clear message if that Python has none.
- `addroute` on a real single-file project such as `fastapi-hello` explains how to extend it by hand instead of adding packages. Projects that keep `main.py` at the root with their code in packages are handled as before.
- `doctor` passed checks say only what was verified, with no severity, and checks that do not apply to a project (secrets, settings, `.gitattributes`) are skipped. JSON output is unchanged.
- `list-features` shows the utility, tooling and deployment options that `init` offers, with package extras such as `pyjwt[crypto]`, and lists CORS and pagination as built into every project.
- Projects created with Poetry now get a working virtual environment and install with `poetry install`; fastkit sets `package-mode = false` so Poetry installs the dependencies without packaging the application. Poetry 2 or later is required: with an older Poetry, fastkit stops before creating anything, reports the version it found and explains how to upgrade or choose another package manager.
- Projects created with PDM now get their `.venv` inside the project even when PDM is configured with `venv.in_project = false`, and `fastapi-hello` installs with PDM without being built as a package.
- `list-templates` lists templates from the simplest to the most involved, in the same order on every operating system. `fastkit --help` has a one-sentence description and a "Start here" section.
- `init --template` and `startdemo` show the template's runtime dependencies in the summary and the `--dry-run` list, without comment lines or test tools, and the `--dry-run` file list matches the files that are written. Shell scripts in generated projects (`scripts/*.sh`) are executable.
- With `--no-venv`, `init` output no longer depends on which package managers are installed. If the requested package manager is not installed and an environment is being created, fastkit prints a warning and sets the project up for an available one; the project's metadata records the one actually used.
- `addroute` sorts generated and inserted imports the way isort (black profile) does, for any route name, including names that differ only by a number, and wraps an over-long inserted import.
- `startdemo` and `init` refuse to write through a symbolic link in the target directory and list the links before writing anything.
- When `startdemo` or `init` fails or is interrupted after overwriting files in an existing directory, those files get their original content back and the files the run created are removed; a file that cannot be restored keeps its original copy in a backup directory whose path is printed. An existing `.env` is kept even when a custom template ships one.
- `addroute` no longer treats a router registration or import under `if TYPE_CHECKING:` or `if False:` as present, and inserts imports below `from __future__` imports when the import anchor sits above them.
- `init` prints the summary, the files it created and the next steps; its internal steps are shown only with `fastkit --debug init`.
- `init` refuses a project name that is also the name of one of the project's dependencies (such as `sqlmodel` for `fastapi-sqlmodel`), because the package manager would then not install that dependency; the web generator refuses it too.
- `runserver` exits with the server's own exit status and a one-line message when the server stops with an error. Error tracebacks no longer show local variables, which could print environment variables and the secrets in them.
- In layered projects `addroute` adds the new resource's dependency to `src/api/deps.py`, and the routes it writes follow the example `items` routes: the return annotation is the response model and the 404 answer is documented.

### Web generator

- A web generator page on the documentation site, in all seven languages, creates a project in your browser and downloads it as a zip with the same files as `fastkit init ... --no-venv`; it shows the matching command line and the next steps, and nothing you enter is uploaded.
- Level, feature and next-step texts are translated for the documentation languages; the CLI and the generated files stay English.

### `fastkit init` options

- **JWT** generates an OAuth2 password flow: `POST /api/v1/auth/register`, `POST /api/v1/auth/token` and `GET /api/v1/users/me`, with users stored in the selected SQL database or MongoDB (in memory otherwise).
- **FastAPI-Users** generates working routes (`/api/v1/auth/jwt/*`, `/api/v1/auth/register`, `/api/v1/users/*`) with tests.
- **Session-based:** logout invalidates the session, sessions have an absolute lifetime (`SESSION_ABSOLUTE_MAX_AGE`), and the demo account needs `ENABLE_DEMO_USERS=true` (refused outside development). **OAuth2** requires `OAUTH_REDIRECT_BASE_URL` outside development.
- **Rate-Limiting** applies `RATE_LIMIT_DEFAULT` to every route and the stricter `RATE_LIMIT_AUTH` to the auth endpoints, using `limits` instead of slowapi.
- **MongoDB** uses PyMongo's async client instead of Motor. The SQL session dependency no longer commits; services commit.
- The `single-file`, `layered`, `domain` and `production` levels (presets `single-module`, `classic-layered` and `domain-starter`) wire every selected feature into the template's `main.py`.
- **`single-file`** keeps its `src/main.py` when you add features. When a generated module reads the settings (database, authentication, tasks, cache, rate limiting, logging, telemetry), the settings move from `src/main.py` to `src/core/config.py` and the summary says so; with tooling-only selections `src/main.py` is unchanged.
- **Docker Compose with Alembic:** the generated compose file migrates the database in a one-shot step before the app (and worker) start, so `docker compose up --build` gives a working API with its tables. With SQLite and Docker Compose the database file is kept in a volume.
- **Selected features** each get a section in the project's `README.md` with the files and settings they add and a link to the FastAPI documentation.
- **Example `/items` with a database:** at the `layered`, `domain` and `production` levels with PostgreSQL, MySQL or SQLite, the example `/items` API stores its items in that database, and its tests run on in-memory SQLite; with MongoDB or Redis the items stay in their existing store and the README says so. `addroute` in such a project still adds an in-memory resource and prints a note that points to the database-backed items example.
- **Dependency versions:** a project generated from a feature selection keeps the minimum versions its template sets (for example `fastapi>=0.141.1`); a version you pin for the same package wins. Projects with PostgreSQL or MySQL list `aiosqlite` among the dev dependencies, because their tests run on in-memory SQLite, and MySQL projects install `aiomysql[rsa]`, which MySQL 8's default authentication needs.
- Generated tests run against in-memory SQLite and do not export telemetry.
- **Docker:** the image runs as a non-root user and has a healthcheck, `.dockerignore` is generated, compose points the app at its services, and `.env` is supplied at run time instead of copied into the image. **Loguru** is now configured at startup.
- **Docker Compose:** the containers always reach the compose database at its service name (a `DATABASE_URL` or `MONGODB_URL` in `.env` or the shell no longer redirects them), and the app, `migrate` and worker services share one image built once.
- **Dev tools:** test and lint tools (pytest and its plugins, ruff, pre-commit) stay out of runtime dependencies. They go to the dev dependency group and to a new `requirements-dev.txt` that includes `requirements.txt`. Generated Dockerfiles install runtime dependencies only; the Makefile, GitHub Actions workflow and devcontainer install `requirements-dev.txt`.
- **ruff:** projects created with the ruff option pass their own `ruff check`; generic classes use the Python 3.12 type parameter syntax.
- **Testing:** pytest and coverage settings go to `pyproject.toml`; no `pytest.ini` is generated.
- **Structured logging** writes one JSON access line per request (logger `app.access`) with the request id, method, path, status code and duration, and turns off uvicorn's own access log.
- **Docker Compose:** a comment in `docker-compose.yml` and a sentence in the README explain that `.env` runs the containers in development mode and how to switch.

### Templates

- New `fastapi-hello`, the `hello` level: a single `main.py` and its tests, for people who have never written a FastAPI app. `POST /items` stores an item in memory and returns it with an id, and `GET /items/{item_id}` returns it or 404. It has no settings module and no secrets.
- `fastapi-sqlmodel` runs on SQLite, PostgreSQL or MySQL, selected by `DATABASE_URL`. Install the `postgresql` or `mysql` driver extra, start a local server with the new docker compose file, and use the migrations, which work on all three. A malformed `DATABASE_URL` is reported without echoing credentials.
- `fastapi-mcp`: item reads are public; PUT and PATCH work as specified.
- `fastapi-auth-jwt`: login, register and refresh are rate limited (`AUTH_RATE_LIMIT_*`); timestamps are timezone-aware (new migration); `GET /api/v1/users/{user_id}` (superusers only) is added.
- `fastapi-sqlmodel`: timestamps are timezone-aware (new migration) and PUT is added.
- `fastapi-llm-agent`: the SSE stream is declared in OpenAPI, the calculator tool and the conversation store are bounded (`MAX_CONVERSATIONS`, `MAX_MESSAGES_PER_CONVERSATION`), and there are hook points for authentication and rate limiting.
- Templates that store items in a JSON file no longer reuse ids, write atomically, and their tests no longer overwrite the shipped data.
- Unused dependencies and `setup.cfg` files are removed. Template Dockerfiles run as a non-root user and ship a `.dockerignore`.
- Generated code carries short comments that explain a FastAPI concept at its first use, each ending with a link to the matching FastAPI documentation page; a concept is explained once per project.
- Every template ships a `requirements-dev.txt` for test and lint tools and keeps them out of `requirements.txt`, so the Docker images of `fastapi-sqlmodel`, `fastapi-auth-jwt` and `fastapi-llm-agent` no longer contain them.
- `fastapi-single-module`, `fastapi-default` and `fastapi-domain-starter` ship pytest-cov with coverage settings and ruff in their dev dependencies, and keep their pytest settings in `pyproject.toml`. The `scripts/lint.sh` of `fastapi-default` and `fastapi-domain-starter` runs black, isort, mypy and ruff.
- `fastapi-sqlmodel` leaves the schema to Alembic by default (`CREATE_TABLES_ON_STARTUP=false`), so run `alembic upgrade head` before the first start.
- Every template except `fastapi-hello` ships the ruff configuration that `init`'s ruff option writes; the example templates also install ruff and run it from their lint scripts. `fastapi-single-module` projects pass isort and `mypy src`, and `fastapi-custom-response` uses Python 3.12 generic syntax for its response envelope.

### Documentation

- The documentation is reorganised into Start, Learn, How-to, Reference and Contributing; the Learn track follows one project from `hello` to `production`, and old page addresses redirect to their new pages.
- The documentation is available in seven languages (English, Korean, Japanese, Chinese, Spanish, French and German), with the same pages, menus and generated tables in each.
- CLI reference tables and help texts are generated from the catalog and the CLI, and the configuration-file and environment-variable sections that described settings fastkit never read are removed.
- The documentation translation script leaves code and generated blocks untouched, skips hand-translated pages and fails when a page could not be translated; its workflow offers only the provider the script supports.

### Upgrade notes for existing projects

Upgrading fastkit does not change an existing project. Run `fastkit doctor` in it to see what can be checked and fixed automatically, then:

1. **Clients of a regenerated project:** apply the contract changes above (paths under `/api/v1`, `/health`, the list envelope, 204 on delete).
2. **Docker:** new images set `ENVIRONMENT=production` and do not contain `.env`; pass `SECRET_KEY` (at least 32 bytes) and the other settings at run time, e.g. `docker run --env-file .env ...`.
3. **`fastapi-auth-jwt` and `fastapi-sqlmodel` projects that adopt the new template code:** run `alembic upgrade head` for the new migration.
4. **Projects from the removed templates**, including `fastapi-empty` projects, need no change and keep working with `addroute`, `doctor` and `runserver`. To move to PostgreSQL or MySQL with `fastapi-sqlmodel`, set `DATABASE_URL` and install the matching driver extra.
5. **Saved `--config` files** keep working: the CORS and Pagination options are accepted, and a `minimal` preset (or none) creates a `fastapi-single-module` project.
6. **Scripts that pipe answers into `fastkit init`** (or use `--interactive`) need options instead: `fastkit init --project-name api --level layered --database SQLite -y`, or `--config`.
7. **`startdemo` scripts** keep working. To switch, use `fastkit init --template <name> --project-name <name>`; `init` does not ask for author, email or description, so pass `--author`, `--author-email` and `--description`, or let git config fill author and email.
8. **`single-file` projects generated with features** now keep the template's `/health`, so in the OpenAPI schema its operation id is `health_health_get` and its summary is "Health" instead of `health_check_health_get` and "Health Check"; regenerate API clients that use operation ids. `tests/test_main.py` is the template's own.
9. **The old stacks** added packages without code. The closest replacements are `--level single-file` for `minimal`, and a level with `--database` and `--feature migrations=Alembic` or `--feature async_tasks=Celery` for `standard` and `full`, which generate the code for those packages.

## v1.5.2 (2026-12-01)

### Security

- Templates ship `.env.example` instead of `.env` (template authors: `.env-tpl` is now `.env.example-tpl`). `init` and `startdemo` create the local `.env` from it with a freshly generated `SECRET_KEY`, so projects no longer share the public example key. An existing `.env` is never overwritten, and the generated key is never printed.
- Every template's `.gitignore` now ignores `.env` and `.env.*` and keeps `.env.example`; before, most templates did not ignore `.env`, and `fastapi-mcp` had no `.gitignore` at all.
- `fastapi-auth-jwt`, `fastapi-llm-agent`, `fastapi-domain-starter` and `fastapi-sqlmodel` refuse to start with `ENVIRONMENT=production` and an example `SECRET_KEY`. `fastapi-mcp` also refuses a missing `SECRET_KEY` or `ENABLE_DEMO_USERS=true` in production. Templates with `src/core/config.py` already rejected `changethis` outside `development`.
- `fastapi-mcp`: the MCP endpoint had no authentication, and `MCP_API_KEY` had no effect. It now requires `Authorization: Bearer <MCP_API_KEY>` when `MCP_API_KEY` is set, and a valid JWT access token otherwise.
- `fastapi-mcp`: the demo accounts (`user1`, `user2`, `admin`) exist only with the new `ENABLE_DEMO_USERS=true` (default `false`), and the default `SECRET_KEY` is a random per-process key instead of a fixed string.
- `fastapi-auth-jwt`: refresh-token rotation runs in one transaction, so a refresh token can be used only once even under concurrent requests, and its stored expiry is checked. `RefreshTokenRepository.revoke(record)` is replaced by `revoke_if_active(jti)`.
- `fastkit init` with the CORS utility no longer allows every origin with credentials: CORS is enabled only for the origins in `BACKEND_CORS_ORIGINS`, and `*` turns credentials off.
- `fastkit init` auth modules (JWT, OAuth2, Session-based) no longer ship a default secret. They sign with `SECRET_KEY` from `.env` and refuse to start with a missing or example key in production. `SESSION_SECRET_KEY` is no longer read.

### Templates

- `fastapi-mcp`: new `ENVIRONMENT` setting; `MCP_MOUNT_PATH` is now honoured (the server always mounted at `/mcp`); `BACKEND_CORS_ORIGINS` accepts a comma-separated value. Known limitation: in `MCP_API_KEY` mode, tools that call JWT-protected endpoints return `401` (see the template README).
- `fastapi-custom-response`: `.gitignore` no longer hides the project's `scripts/` directory.
- Every template ships a `.gitattributes` that keeps LF in shell scripts, Dockerfiles, compose files, `Makefile` and `.env` files, even with `core.autocrlf=true`.
- `uvloop` is no longer installed on Windows, which it does not support.
- `fastapi-auth-jwt`, `fastapi-domain-starter`, `fastapi-llm-agent`, `fastapi-mcp` and `fastapi-sqlmodel` ship tests for the production guard, and `fastapi-auth-jwt` for refresh-token rotation.

### CLI

- `fastkit init --config <file>` never prompts and always creates `./<project_name>/`. An unusable config, an existing project directory or a generation failure now exits with status 1 instead of 0. `--yes` has no effect with `--config`.
- Plain and `--interactive` `init` exit with status 1 on an invalid project name, an existing project directory or a generation failure. Declining a confirmation still exits 0; `startdemo` exit statuses are unchanged.
- In-place deployment that would overwrite files now refuses to run without a terminal (CI, piped input) unless `--yes` is given; `init` then exits with status 1 and `startdemo` with 0.
- Config files with a UTF-8 BOM now load; UTF-16 and UTF-32 files fail with an error that explains how to re-save them. `--save-config` writes LF line endings.
- uv, PDM and Poetry no longer replace the template's `pyproject.toml` with a fixed skeleton: fastkit edits only the dependency and build sections it owns and keeps everything else, including `requires-python`. If it cannot edit the file safely, it stops with an error; an invalid `pyproject.toml` is kept as `pyproject.toml.bak`.
- `--package-manager pip` now works when fastkit itself was installed with `uv tool install` or pipx, instead of silently switching to uv. A `requirements.txt` is written whenever the manager actually used is not pip.
- `fastkit addroute` no longer drops an import whose text is part of an existing one (`user` next to `users`), which caused a `NameError` at runtime.
- Generated tooling passes its own checks: `.pre-commit-config.yaml` no longer requires `python3.12` on `PATH`, ruff no longer flags FastAPI's `Depends` / `Query` defaults (B008), and injected imports are sorted. This was checked by hand; there is no automated end-to-end test yet.
- With `classic-layered` and `domain-starter`, Pagination no longer generates an example router that replaced the template's items list (`GET /api/v1/items`). It adds `add_pagination(app)` to `main.py` with a comment on how to paginate the existing endpoint. `minimal` and `single-module` keep the example router.
- Projects with a SQL database (PostgreSQL, MySQL or SQLite) now depend on `sqlalchemy[asyncio]`. Plain `sqlalchemy` could install without `greenlet`, and the app or Alembic then failed at import.
- `fastkit init` projects with Prometheus monitoring (`minimal`, `single-module`) no longer crash at startup.

### Windows / Portability

- fastkit reads and writes every file as UTF-8, writes generated files with LF, and keeps the existing line endings when it edits a file in place.
- Console output on non-UTF-8 consoles and pipes no longer crashes, and `list-templates` and interactive template selection work on non-UTF-8 locales.
- `list-templates` and the other info tables no longer split template names across lines on an 80-column console (79 usable columns on a Windows console); long descriptions wrap instead.
- `deleteproject`, rollback, `runserver`, package-manager calls, prompts and the template inspector now handle Windows paths, read-only files, `.cmd` / `.bat` shims and Git Bash.
- The debug log falls back to `~/.fastapi-fastkit/logs` when the package directory is not writable.
- Windows behaviour is covered by tests that simulate Windows and by the new `windows-latest` CI job; it has not been verified by hand on a Windows machine. Generated projects' `scripts/*.sh` still need Git Bash or WSL.

### Documentation

- The English docs cover the changes above: the generated `.env` / `.env.example`, `init --config` and exit statuses, Windows notes, how package managers keep `pyproject.toml`, Pagination per preset, the MCP security defaults and the new template-authoring rules.
- The translated locales (ko/ja/zh/es/fr/de) are not re-synced in this release; `reference/translation-status` lists the affected pages. Where a translation disagrees with English, English applies.

### Maintenance

- CI tests on `windows-latest` and adds an `encoding-guard` job. Check names change to `test (<os>, py<version>)`; update required status checks accordingly.
- The template security scan now fails when a template could not be scanned, instead of reporting a clean result.

### Upgrade notes for existing projects

These apply to projects generated with v1.5.1 or earlier. Upgrading fastkit does not change an existing project.

1. **If `.env` was committed:** add these rules to `.gitignore`, run `git rm --cached .env`, commit, and keep a copy without real values as `.env.example`.

    ```gitignore
    .env
    .env.*
    !.env.example
    ```

    The old file stays in Git history, so rotate every secret it contained (`SECRET_KEY`, database passwords, `ANTHROPIC_API_KEY` / `LLM_AUTH_TOKEN`, `MCP_API_KEY`, `FIRST_SUPERUSER_PASSWORD`, ...). Rewrite history only if the old values must also disappear from the repository.

2. **Replace the example `SECRET_KEY`** (`changethis` or another `changethis-...` value) with a key from `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Users have to log in again afterwards.

3. **`fastapi-mcp`:** in `src/mcp_server/router.py`, pass `auth_config=AuthConfig(dependencies=[Depends(verify_mcp_access)])` to `FastApiMCP(...)`, and compare the key with `secrets.compare_digest` in `verify_mcp_access`. Remove the hard-coded demo users from `src/api/routes/auth.py` or put them behind `ENABLE_DEMO_USERS`. A newly generated project shows the full change.

4. **`fastapi-auth-jwt`:** compare `src/app/domains/auth/repository.py` and `service.py` with a newly generated project to get transactional rotation; code that calls `revoke(record)` must move to `revoke_if_active(jti)` inside `atomic()`.

5. **SQL database in a `fastkit init` project:** change `sqlalchemy` to `sqlalchemy[asyncio]` (or add `greenlet`) in `pyproject.toml` and `requirements.txt`, then reinstall.

6. **Prometheus in a `fastkit init` project:** move `Instrumentator().instrument(app).expose(app)` out of `lifespan` to the line after `app = FastAPI(...)`.

7. **CORS in a `fastkit init` project:** replace `allow_origins=["*"]` with your frontend origins, or set `allow_credentials=False`.

8. **JWT, OAuth2 or Session-based auth in a `fastkit init` project:** remove the default `"your-secret-key-here-change-in-production"` / `"change-me-in-production"` from the auth module and set a unique `SECRET_KEY` in `.env` and in the deployment environment.

9. **Pagination with `classic-layered` or `domain-starter`:** delete `features/pagination.py` and its import and `include_router` line in `main.py`.

10. **Scripts and CI that call `fastkit init`:** `init` can now exit with status 1, and `init --config` no longer asks whether to create a project folder; it always creates `./<project_name>/` and ignores `--yes`, so adjust piped answers and paths.

### Notes

- New projects get a `.env` that Git ignores. Commit `.env.example` and keep real values in `.env` or in the deployment environment.
- An in-place deployment keeps an existing `.env`; check that its `SECRET_KEY` is not an example value.

## v1.5.1 (2026-10-27)

### Security

- Templates: `black` (GHSA-cg8m-r9f2-5wm2), `certifi` (GHSA-6q48-6c7w-9gw2, critical), `setuptools` in `fastapi-dockerized` (GHSA-xmj3-9gf7-h52w) and `mcp` in `fastapi-mcp` (GHSA-84m7-p3x7-pcfv) upgraded. `pip-audit` reports no known vulnerabilities in any template (#86, #88, #90).
- Workspace: 40 open Dependabot alerts resolved by raising `certifi`, `black`, `virtualenv` and `filelock` (GHSA-6q48-6c7w-9gw2, GHSA-8rjx-v5ww-45pp and 18 more) (#90).

### Maintenance

- `scripts/update_nav_translations.py` moved its AI fallback from the retired `gpt-4` to `gpt-5.6-sol` (contributed by @brunobuddy, #89).

### Notes

- `mcp` 1.30.0 changes some defaults in `fastapi-mcp` projects: redirects are followed only within the same origin, idle Streamable HTTP sessions close after 30 minutes, and the OAuth client validates the authorization server's `issuer`.

## v1.5.0 (2026-10-14)

### Features

- `fastkit addroute --layout classic-layer|domain` (contributed by @vastimofeev, #83). Without the option, `domain-starter` projects get the `domain` layout and others keep `classic-layer`; the chosen layout is shown before generation.
- The `domain` layout generates `domains/<route>/` with models, schemas, repository, service and router, an in-memory CRUD example, and registers it in the API router.
- Re-running `addroute` is safe: existing files and router registrations are kept, not duplicated.

### Templates

- `fastapi-domain-starter`: the `items` domain follows the same convention, and tests reset each domain's in-memory store so generated domains stay isolated (#83).

### Security

- `PyJWT` raised to 2.15.1 in `fastapi-auth-jwt` and `fastapi-mcp` (PYSEC-2026-4140 ~ 4152); `fastapi-mcp` pins `urllib3==2.8.0` (PYSEC-2026-4175 ~ 4177).
- Workspace floors `urllib3>=2.8.0` (GHSA-gh4c-6fx4-qh6g) and `anyio>=4.14.2` (GHSA-82r6-8w77-94w6, GHSA-5p39-cfhj-2xmp) (#80, #82).
- Dev floor `virtualenv>=21.7.13` closes GHSA-p58f-9548-mpm2, GHSA-x78j-v8h9-3j2q, GHSA-94p9-xgh2-xp45 and GHSA-9h9j-4vrj-gf7g.

### Documentation

- Landing pages load the logo from a path that works on the docs site (#81).
- English: `adding-routes`, `cli-reference` and the domain-starter tutorial document `--layout` (#83); small fixes to the MCP tutorial and `development-setup`.
- All six translated locales (ko/ja/zh/es/fr/de) brought to parity with English, including the pages changed by #83 (#84).

### Maintenance

- `addroute` generation moved into separate modules; `add_new_route()` gained an optional `layout` argument.

### Breaking Changes

- `addroute` in a `domain-starter` project now generates the domain layout; pass `--layout classic-layer` to keep the old output.

## v1.4.1 (2026-09-10)

### Security

- `python-jose` replaced by `PyJWT[crypto]` in the JWT / FastAPI-Users options and `fastapi-mcp` (drops the unpatched `ecdsa` CVE-2024-23342); docs dependencies raised for Dependabot advisories.
- `passlib[bcrypt]` replaced by `pwdlib[argon2]` in the same places; generated projects now hash passwords with argon2id.

### Fixes

- Template inspector and CI fixes: the weekly `fastapi-psql-orm` inspection passes again, every `docker-compose ps` output format is parsed with a fallback to the `docker compose` plugin, Docker templates are smoke-tested on the container's port, and the security-scan report counts vulnerabilities correctly.
- `startdemo` / `init` write text files with LF and keep executable bits, so shell scripts no longer fail with `bash\r: No such file or directory`. `fastapi-psql-orm` `.env` now sets `ENVIRONMENT=development`.

## v1.4.0 (2026-09-04)

### Features

- `fastkit init --config <file>` (JSON/TOML/YAML) for prompt-free, reproducible generation, and `--save-config` to save an interactive session.
- `--dry-run`, `--no-venv`, `--no-install` and `--yes` for `init` and `startdemo`.
- Generated projects record a `[tool.fastapi-fastkit]` block that `runserver` and `addroute` use instead of guessing the layout.
- The interactive builder generates working code for every option and adds `migrations` (Alembic), `tooling` (ruff, pre-commit, GitHub Actions, devcontainer, Makefile) and `logging` (structured JSON). `/health` and `/ready` are always generated.
- Templates carry `# fastkit:imports` / `# fastkit:routes` anchors for `addroute`.
- Package-manager commands time out (`FASTKIT_SUBPROCESS_TIMEOUT`); auto-detection prefers `uv`.

### Templates

- New: `fastapi-auth-jwt`, `fastapi-sqlmodel` and `fastapi-llm-agent`.
- Deprecated: `fastapi-dockerized`, `fastapi-async-crud` (still shipped).
- All templates target Python 3.12, drop `setup.py-tpl` and the `FastAPI-fastkit` dependency; the `fastapi-mcp` package is renamed to `mcp_server`.

### Fixes

- A failed run no longer deletes a project directory that existed before it; `startdemo` refuses an existing target.
- In-place deployment asks before overwriting and only edits files it copied.
- Quotes and backslashes in the project name, author or description no longer break generated files.
- Rewriting the `[tool.fastapi-fastkit]` block no longer corrupts arrays in it.

### Maintenance

- Interactive code generation uses Jinja2 templates; generated apps use `lifespan` and `python:3.12-slim`. `jinja2` is the only new runtime dependency.
- The template inspector runs real smoke tests and more consistency checks; `scripts/inspect-templates.py` gained `--offline`, `--no-smoke` and `--mypy`.
- Docs: tutorials for the new templates; CLI reference and starter guide updated (EN/KO).

### Breaking Changes

- `setup.py-tpl` removed from bundled templates (pyproject-first).
- Generated projects no longer list `FastAPI-fastkit` as a runtime dependency.
- `pip` is no longer auto-upgraded during environment setup.
- Auto-detection prefers `uv` over `pip`; pass `--package-manager pip` to keep the old behaviour.
- `TemplateInspector` / `inspect_fastapi_template` take an `InspectionOptions` argument.

## v1.3.0 (2026-05-06)

### Features

- `fastkit init --interactive` adds an `Architecture Preset` step: `minimal`, `single-module`, `classic-layered` and `domain-starter`.
- Each preset uses its own base template; `classic-layered` and `domain-starter` keep the template's entrypoint, and `runserver` and generated Dockerfiles find the app module in layouts such as `src/app/main.py`.

### Templates

- New `fastapi-domain-starter` template: a domain-oriented starter with `/api/v1/health` and an example `items` domain.
- Template READMEs have titles that `fastkit list-templates` shows as descriptions.

### Documentation

- New `Choosing a Starter` guide, `Preset Feature Matrix` reference, `fastapi-domain-starter` tutorial, and translation status and source-of-truth pages.
- CLI examples refreshed; the Korean `init --interactive` walkthrough fixed.

### Tests

- End-to-end and regression tests for the presets and `fastapi-domain-starter`, including the `pip` path.

### Maintenances

- Templates are pyproject-first: inspection and project detection read `pyproject.toml`.
- `fastapi-domain-starter` ships `requirements.txt-tpl` so it works with `pip`.

## v1.2.1 (2026-04-17)

### Fixes

- A failed `fastkit init` with in-place deployment could delete the whole working directory; cleanup now removes only a project folder it created.
- `fastapi-single-module` projects now get the project name in `main.py`.
- Interactive init writes test configuration to `pytest.ini` instead of `tests/conftest.py`, which broke the generated test suite.
- Poetry projects get a valid `pyproject.toml` for any version specifier, marker or extra, not just `==`.
- SQLite projects now install `aiosqlite`.
- The generated Dockerfile `CMD` uses exec form, so the app shuts down gracefully on `SIGTERM`.

### Security

- Minimum versions raised for Dependabot advisories: `pytest>=9.0.3`, `black>=26.3.1`, `pygments>=2.20.0`, `requests>=2.33.0` (and `pymdown-extensions>=10.17.2` to keep the docs building).

### Documentation

- FAQ: the interactive mode section now says which files are generated only for certain options.
- Contributing and development-setup guides updated.

### Maintenances

- Regression tests for every fix above, Ruff warnings cleaned up in the CLI, and lock files refreshed to the new security floors.

## v1.2.0 (2025-11-27)

### Features

- **(Breaking Change) `fastkit init --interactive`**: a guided, feature-by-feature project builder on top of the `fastapi-empty` template, with compatibility warnings and a summary before creation.
- Generates `main.py`, database, authentication, test and Docker files for the selected features.
- Writes the package manager's dependency file and a `requirements.txt` with the dependencies of every selected feature.

### Improvements

- Interactive steps: database, authentication, background tasks, caching, monitoring, testing, utilities, deployment, package manager and custom packages.

### Technical

- The interactive backend is split into a config builder, a code generator and a dependency collector, with input validation and compatibility checks.

### Documentation

- AI translation support for the user guides.

## v1.1.5 (2025-09-14)

### Improvements

- Console output adapts to the terminal size (80% of its width, up to 120 characters).

### Fixes

- CLI tables no longer truncate template names and descriptions.
- Fixed the `console` not found error that affected every earlier version.

## v1.1.4 (deprecated)

This hotfix build is deprecated; its issues were fixed in v1.1.5.

## v1.1.3 (2025-09-13)

### Templates

- add `fastapi-single-module` template
- fix the Dockerfile and `docker-compose.yml` of `fastapi-psql-orm`

## v1.1.2 (2025-09-05)

### Improvements

- `fastkit init` and `fastkit startdemo` can create the project in the current directory instead of a new folder.
- `fastapi-empty` lists `setuptools` as a dependency.
- `fastkit addroute` accepts `.` for the current project.

## v1.1.1 (2025-08-15)

### Improvements

- Template inspection workflow fixed; it now runs with `uv`.

## v1.1.0 (2025-08-08)

### Features

- Support for the uv (default), PDM, Poetry and pip package managers: a selection step in `fastkit init` and `fastkit startdemo`, the `--package-manager` option, and the matching dependency files.
- Templates are tested automatically end to end with every package manager; new templates need no test configuration.

### Improvements

- Package manager prompts with descriptions, and template quality checks that combine static inspection with these tests.

### Documentation

- User guides, CLI reference, contributing guide and template guides updated for package managers and automated template testing.

### Technical

- Package managers share a common base class and factory; CI tests every package manager.

### Breaking Changes

- **Default Package Manager**: changed from pip to uv.
- **CLI Prompts**: interactive commands ask for a package manager.

## v1.0.2 (2025-07-02)

### Features

- `--debug` mode writes a debug log to the package directory.

### Maintenances

- add coverage test report and apply it at pre-commit hook

## v1.0.1 (2025-06-27)

### Fixes

- bump `h11` version from 0.14.0 to 0.16.0

### Documentations

- add github.io site for FastAPI-fastkit (with termynal & mkdocs-material)

### Maintenances

- add CLI test cases

## v1.0.0 (2025-03-01)

official release version

### Features

- rename `fastkit startup` to `fastkit startdemo` and `fastkit startproject` to `fastkit init`
- add `fastkit addroute` command : for adding a route to project
- add `fastkit runserver` command : for running FastAPI server

### Documentations

- complete contribution guides

## v0.1.1 (2025-02-21)

pre-release version

### Fixes

- modified template metadata injection modules

## v0.1.0 (2025-02-13)

initial release : pre-release version

### Templates

- add `fastapi-default` template
- add `fastapi-asnyc-crud` template
- add `fastapi-customized-response` template
- add `fastapi-dockerized` template
- add `fastapi-psql-orm` template

### Features

- add the `fastkit` CLI with `--help`, `--version`, `--debug`, `echo`, `list-templates`, `startup`, `startproject` and `deleteproject`

### Maintenances

- add test cases including template test cases

### Chores

- add version tag system
- add pr-branching methods
