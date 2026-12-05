# Changelog

## v2.0.0 (2026-12-05)

### Highlights

- **Web generator:** a page on the documentation site creates a project in your browser and downloads it as a zip with the same files as `fastkit init ... --no-venv`. It shows the matching command line and the next steps, works in all seven documentation languages, and uploads nothing you enter.
- **Levels and one `fastkit init`:** `init` is the single way to create a project. It asks for a name and a level, from a single `main.py` to a production layout: `hello`, `single-file`, `layered`, `domain` and `production` (PostgreSQL, Alembic, JWT, coverage, structured logging, ruff, GitHub Actions, Docker). `init --template <name>` copies a bundled template and replaces `startdemo`.
- **Features you can read:** each selected feature gets a section in the project's `README.md`, generated code explains a FastAPI concept at its first use with a link to the FastAPI documentation, and at the `layered` level and above with a SQL database the example `/items` API stores its items in that database.
- **Next steps:** after creating a project, fastkit prints the commands that apply to it (environment, `.env`, database, server, tests, `addroute`, the next level) and writes the steps for a fresh checkout into the project's `README.md`.
- **`fastkit doctor`** checks an existing project for problems that newer templates fixed; with `--fix` it applies the safe fixes after showing them.
- **Documentation** is rebuilt around a Learn track that follows one project from `hello` to `production`, and is available in English, Korean, Japanese, Chinese, Spanish, French and German.
- **New `fastapi-hello` template:** one `main.py` and its tests, for people who have never written a FastAPI app.

### Breaking changes

[Upgrade from fastkit 1.x](https://bnbong.github.io/FastAPI-fastkit/how-to/upgrade-from-1x/) explains what to change in commands, scripts and saved configurations. Projects generated with 1.x keep working.

- **Commands:** `init` asks no stack question (`minimal` / `standard` / `full`); levels and features generate the code for what they add. Without a terminal `init` asks nothing and needs `--project-name` (or `--config`); answers piped to stdin are no longer read, and `--interactive` is accepted and has no effect. `startdemo` keeps working as an alias of `init --template` and prints a one-line note.
- **Removed templates:** instead of `fastapi-async-crud` and `fastapi-psql-orm` use `fastapi-sqlmodel` (async; SQLite, PostgreSQL or MySQL) or a level with `--database`; instead of `fastapi-dockerized` use `fastapi-default` or `--feature deployment=Docker`; instead of `fastapi-empty` use `--level single-file`.
- **Saved configurations** still load, but a `minimal` preset, or no preset, now creates a `single-file` project (`fastapi-single-module`). The CORS and Pagination options are no longer offered, because every project includes them, and `fastapi-pagination` is no longer installed.
- **One HTTP contract** for every template except `fastapi-hello`, the code `init` generates for its options and the routes `addroute` writes:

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

- **Settings and secrets:** every project except `hello` reads its configuration from one settings module that loads `.env`, and outside `development` it refuses to start with a missing, example or shorter than 32-byte `SECRET_KEY` (in `development` an example key only warns). Every 401 carries `WWW-Authenticate`.
- **`fastapi-mcp`:** `API_V1_STR` is renamed `API_V1_PREFIX` and the OpenAPI schema moves to `/openapi.json`. `POST /api/v1/auth/login` is removed (use `POST /api/v1/auth/token`), `/auth/me` becomes `GET /api/v1/users/me`, `/auth/users` becomes `GET /api/v1/users` (superusers only), and `/mcp-routes/*` is replaced by `GET /api/v1/mcp-server`. Only the six item operations are MCP tools. Send the MCP key as `X-MCP-API-Key` (`Authorization: Bearer <MCP_API_KEY>` still works), so that `Authorization` can carry a user token.
- **`fastapi-auth-jwt`:** a rejected refresh token answers 400 `{"error": "invalid_grant"}` instead of 401, token responses add `expires_in`, and `GET /api/v1/users` returns the page envelope.
- **`fastapi-sqlmodel`:** `ItemPublic` is renamed `ItemRead`, and the schema is left to Alembic by default (`CREATE_TABLES_ON_STARTUP=false`): run `alembic upgrade head` before the first start.
- **`fastapi-llm-agent`:** the server generates conversation ids; send `conversation_id` only to continue a conversation, and an unknown id answers 404.
- **`fastapi-custom-response`:** errors, including validation errors and unhandled exceptions, use the response envelope, and 500 responses no longer contain exception text.
- **`init` options:** with Session-based or OAuth2 authentication `GET /auth/me` moves to `GET /api/v1/users/me` and logout answers 204; FastAPI-Users needs PostgreSQL, MySQL or SQLite; the WebSocket connection list moves from `/api/v1/ws/connections` to `/api/v1/connections` (`/ws` is unchanged).
- **Exit statuses:** `init` and `startdemo` exit with 1 when they refuse to run or fail (including an in-place overwrite without a terminal or `--yes`) and with 2 on invalid options. `addroute` exits with 1 on errors and refuses route names that are not lower-case ASCII. `deleteproject` exits with 1 when the project does not exist, is not a fastkit project or cannot be deleted. `runserver` in a project without `.venv` exits with 1 unless you choose to continue with the current Python.

### Upgrade notes for existing projects

Upgrading fastkit does not change an existing project. Run `fastkit doctor` in it to see what can be checked and fixed automatically, then:

1. **Clients of a regenerated project:** apply the contract changes above (paths under `/api/v1`, `/health`, the list envelope, 204 on delete).
2. **Docker:** images built from the new Dockerfiles set `ENVIRONMENT=production` and do not contain `.env`; pass the settings at run time, including a `SECRET_KEY` of at least 32 bytes, as the comment at the end of the project's `Dockerfile` shows. For a project created from a level that is `docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>` (the generated `.env` sets `ENVIRONMENT=development`); `fastapi-sqlmodel` and `fastapi-auth-jwt` pass `SECRET_KEY` with `-e` instead, because the `DATABASE_URL` in their `.env` would replace the image's SQLite path.
3. **`fastapi-auth-jwt` and `fastapi-sqlmodel` projects that adopt the new template code:** run `alembic upgrade head` for the new migration (timezone-aware timestamps).
4. **Projects from the removed templates** need no change and keep working with `addroute`, `doctor` and `runserver`; `doctor` still recognises their example secrets. To move to PostgreSQL or MySQL with `fastapi-sqlmodel`, set `DATABASE_URL` and install the matching driver extra.
5. **Scripts:** replace piped answers with options, e.g. `fastkit init --project-name api --level layered --database SQLite -y`, or with `--config`. To move from `startdemo`, use `fastkit init --template <name> --project-name <name>` and pass `--author`, `--author-email` and `--description`, or let `git config` fill author and email.
6. **The old stacks:** the closest replacements are `--level single-file` for `minimal`, and a level with `--database` and `--feature migrations=Alembic` or `--feature async_tasks=Celery` for `standard` and `full`.
7. **`single-file` projects generated with features** now keep the template's `/health`, so its OpenAPI operation id is `health_health_get` instead of `health_check_health_get`; regenerate API clients that use operation ids.

### CLI

- New `init` options: `--level`, `--database`, `--feature AXIS=VALUE`, `--extra-package`, `--template`, `--in-place`, and `--name` for `--project-name`. Author and email default to `git config` (an empty author is left out of `pyproject.toml`), and the package manager to uv when it is installed, otherwise pip (choose another in the customise step or with `--package-manager`). `-y` uses the defaults without asking.
- `init` prints a summary, the files it created and the next steps; its internal steps appear only with `fastkit --debug init`. It refuses a project name that is also the name of one of the project's dependencies (such as `sqlmodel`), because the package manager would not install that dependency.
- `--save-config` works for every `init` run except `--dry-run` and records the level or template. In a config file `project_name` is the only required key, `version` (a PEP 440 version, quoted in YAML) sets the project's version, and `--project-name`, `--author`, `--author-email` and `--description` override the file's values.
- `init --template` and `startdemo` check the template name before asking anything, suggest close matches and point to `fastkit list-templates`. Their summary and `--dry-run` list show only runtime dependencies, and the `--dry-run` file list matches the files that are written.
- `doctor [PATH]` checks for a committed or unignored `.env`, a missing `.env.example`, example secrets, an MCP server without authentication, CORS `*` with credentials, plain `sqlalchemy` without `greenlet`, CRLF scripts and more, and never prints secret values. `--fix` shows the diff of the safe fixes and asks once (`--yes` without a terminal), `--dry-run` / `--diff` only previews, `--format json` is for CI and `--force` checks projects generated before 1.4.0; it exits with 0 when no problem is left, 1 when problems remain and 2 when it could not run.
- `addroute` generates a typed CRUD resource with tests in both layouts (schemas, 201 with `Location`, 204, 404, paginated list) that follows the example `items` routes; in layered projects it adds the dependency to `src/api/deps.py`. New options: `--entity`, `--dry-run` and `--diff`; in a project from an older fastkit it also adds the `core/pagination.py` and `core/responses.py` the routes import. It refuses a route whose files exist, explains how to extend a single-file project such as `fastapi-hello` by hand, and sorts the imports it writes the way isort (black profile) does.
- `addroute` no longer counts a router registration under `if TYPE_CHECKING:` or `if False:` as present, and inserts imports below `from __future__` imports.
- `runserver` without `.venv` prints the commands that create it for the project's package manager before offering to continue. It exits with the server's exit status, and error tracebacks no longer show local variables, which could print secrets from the environment.
- `startdemo` and `init` refuse to write through a symbolic link in the target directory. When they fail or are interrupted after overwriting files in an existing directory, those files get their original content back; a file that cannot be restored keeps a backup whose path is printed. An existing `.env` is kept even when a custom template ships one.
- Poetry projects install with `poetry install` (`package-mode = false`); Poetry 2 or later is required, and fastkit stops before creating anything with an older one. PDM projects get their `.venv` inside the project even with `venv.in_project = false`.
- With `--no-venv` the output no longer depends on which package managers are installed. When an environment is being created and the requested package manager is missing, fastkit warns and sets the project up for an available one.
- `list-templates` lists templates from the simplest to the most involved, `list-features` shows every option `init` offers with package extras, and `fastkit --help` has a "Start here" section. A prompt that gets 10 invalid answers, or whose input ends, exits with status 1. `startdemo -y` asks only for the project name, and `runserver` rejects an invalid `app_module` in `[tool.fastapi-fastkit]`.
- fastkit requires click 8.2.0 or later. The minimum it declared before was too low: with click 8.1 the CLI did not start.

### Generated projects

- The levels after `hello` wire every selected feature into the template's own `main.py`. In `single-file`, the settings move to `src/core/config.py` only when a generated module reads them, and the summary says so.
- At the `layered`, `domain` and `production` levels with PostgreSQL, MySQL or SQLite, the example `/items` API uses that database and its tests run on in-memory SQLite. With MongoDB or Redis the items keep their own store and the README says so; `addroute` still adds an in-memory resource.
- JWT generates an OAuth2 password flow (`POST /api/v1/auth/register`, `POST /api/v1/auth/token`, `GET /api/v1/users/me`) with users in the selected SQL database or MongoDB (in memory otherwise). FastAPI-Users generates working routes with tests.
- Session-based logout invalidates the session, sessions have an absolute lifetime (`SESSION_ABSOLUTE_MAX_AGE`), and the demo account needs `ENABLE_DEMO_USERS=true`. OAuth2 requires `OAUTH_REDIRECT_BASE_URL` outside development.
- Rate-Limiting applies `RATE_LIMIT_DEFAULT` to every route and `RATE_LIMIT_AUTH` to the auth endpoints, using `limits` instead of slowapi. MongoDB uses PyMongo's async client instead of Motor, and the SQL session dependency no longer commits.
- Docker images run as a non-root user with a healthcheck and a `.dockerignore`, and get `.env` at run time. Docker Compose runs Alembic migrations in a one-shot `migrate` step before the app starts, keeps a SQLite file in a volume, always points the containers at the compose services (a `DATABASE_URL` in `.env` or the shell no longer redirects them), builds one image for the app, `migrate` and worker, and explains in its comments that `.env` runs the app in development mode.
- Test and lint tools stay out of runtime dependencies: they go to the dev group and to `requirements-dev.txt`, and Dockerfiles install runtime dependencies only. pytest and coverage settings live in `pyproject.toml`; projects with the ruff option pass their own `ruff check`.
- Structured logging writes one JSON access line per request with the request id, and Loguru is configured at startup. MySQL projects install `aiomysql[rsa]`, which MySQL 8's default authentication needs.
- A project generated from a feature selection keeps the minimum versions its template sets; a version you pin for the same package wins.
- Projects keep `opentelemetry-api` below 1.46: with 1.46.0, current FastAPI releases answer every request with a 500 error. Remove the bound once a FastAPI release supports it.

### Templates

- `fastapi-sqlmodel` runs on SQLite, PostgreSQL or MySQL, selected by `DATABASE_URL`, with driver extras, a docker compose file for a local server and migrations that work on all three. Its timestamps are timezone-aware and PUT is added.
- `fastapi-auth-jwt`: login, register and refresh are rate limited (`AUTH_RATE_LIMIT_*`), timestamps are timezone-aware, and `GET /api/v1/users/{user_id}` (superusers only) is added.
- `fastapi-mcp`: item reads are public, and PUT and PATCH work as specified. `fastapi-llm-agent`: the SSE stream is declared in OpenAPI, the conversation store is bounded (`MAX_CONVERSATIONS`, `MAX_MESSAGES_PER_CONVERSATION`), and there are hook points for authentication and rate limiting.
- Templates that store items in a JSON file no longer reuse ids and write atomically. Unused dependencies and `setup.cfg` files are removed, and Dockerfiles run as a non-root user.
- Every template ships a `requirements-dev.txt`, and every template except `fastapi-hello` ships a ruff configuration. `fastapi-single-module`, `fastapi-default` and `fastapi-domain-starter` include pytest-cov with coverage settings.

### Documentation

- Start, Learn, How-to, Reference and Contributing sections, with the same pages, menus and generated tables in all seven languages. Old page addresses redirect to their new pages.
- The CLI reference is generated from the CLI itself, and sections that described configuration files and environment variables fastkit never read are removed.

### For contributors

- `init` options, levels, templates and their translated texts are registered in `src/fastapi_fastkit/catalog/catalog.toml` and its `i18n/<lang>.toml` overlays; a new template needs an entry there (see the template creation guide).
- CI builds the web generator from the wheel and compares its output with the CLI for every case; the docs deploy does the same before publishing. Reference tables in the docs are generated with `scripts/docs_blocks.py`.
- Install the `test-runtime` dependency group (`pdm install -G dev -G test-runtime`) so the tests that start generated applications run. ruff joins the dev dependencies.
- The translation script leaves code and generated blocks untouched and supports OpenAI only; `scripts/update_nav_translations.py`, `scripts/setup-i18n-structure.sh` and the termynal assets are removed.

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
