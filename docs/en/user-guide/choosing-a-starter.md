# Which starter should I choose?

FastAPI-fastkit ships several ways to bootstrap a project. This page is a
**decision aid** for newcomers: pick a path here, then jump to
[Quick Start](quick-start.md) to actually create the project.

If you're not sure, the short answer is:

> **Run `fastkit init` and press Enter at the level question.** It creates
> the `hello` project: one `main.py` with three endpoints and their tests.
> When you are ready for more structure, pick `layered` or `domain`.

The rest of this page explains the levels and when to pick something else.

## TL;DR — pick by user type

| You are... | Start with |
|---|---|
| New to FastAPI, want the smallest app to read first | `fastkit init` (level: **`hello`**) |
| Want a working CRUD demo to read and modify | `fastkit init --template fastapi-default` (or level **`layered`**) |
| Writing a quick prototype / single-file script | `fastkit init --level single-file` |
| Want production-style domain layout for a medium-sized API | `fastkit init --level domain` |
| Want a deployable start: PostgreSQL, Alembic, JWT, CI and Docker | `fastkit init --level production` |
| Want async persistence with migrations and generic CRUD | `fastkit init --template fastapi-sqlmodel` |
| Need user accounts, login and protected routes on day one | `fastkit init --template fastapi-auth-jwt` |
| Building an LLM chat backend with streaming and tools | `fastkit init --template fastapi-llm-agent` |

## Levels vs templates: what's the difference?

`fastkit init` has two ways in. They serve different needs.

### `fastkit init` (levels)

Asks for a project name and a **level**, from one `main.py` (`hello`) to a
production layout (`production`). Levels after `hello` also ask for a
database and offer to customise features (authentication, testing,
deployment, ...). The generator picks the base template for the level and
overlays the features you chose.

- ✅ You assemble the project you actually want.
- ✅ The level shapes the project layout (single-file, layered,
  domain-oriented, ...).
- ❌ The richer preserve-main levels (`layered`, `domain`, `production`)
  generate config modules but expect you to wire some of them into the shipped
  routers yourself. See the
  [Architecture Preset Matrix](../reference/preset-feature-matrix.md) for
  the per-preset / per-feature contract.

```console
$ fastkit init
```

### `fastkit init --template <template>`

Drops a **complete, working example** project onto disk based on one of the
shipped templates (`fastapi-hello`, `fastapi-default`, `fastapi-domain-starter`, ...). The template's source
code is pasted as-is, with metadata placeholders (`<project_name>`, etc.)
filled in.

- ✅ Fastest path to a runnable demo.
- ✅ All code is real and readable — great for learning by example.
- ❌ The template's stack and structure are fixed; you can't pick rate limiting but
  drop authentication on the way in.

```console
$ fastkit list-templates                          # show what's available
$ fastkit init --template fastapi-default         # generate a project from one
```

(`fastkit startdemo <template>` is the 1.x name of the same command and
still works.)

## The levels

Each level adds structure to the one above it. After `hello`, they map to
three architecture presets (`single-module`, `classic-layered`,
`domain-starter`) that decide the base template and layout.

### `hello` — start simplest

One `main.py` with three async endpoints, an in-memory store and tests.
No settings module and no secrets.

- 👤 **Who**: people who have never written a FastAPI app, or want one file
  they can read in a sitting.
- 📦 **Base template**: `fastapi-hello`.
- 🧠 **Mental model**: "give me one file and let me figure out the rest."

### `single-file` — script-style prototype (preset `single-module`)

The whole application in one module, with settings and tests next to it.
`src/main.py` is kept when you select features; the settings move to
`src/core/config.py` if a generated feature needs them.

- 👤 **Who**: writing a glue script, a small webhook, or a one-day
  prototype that doesn't need package boundaries.
- 📦 **Base template**: `fastapi-single-module`.
- 🧠 **Mental model**: "I want one Python file I can run and read in one
  sitting."

### `layered` — layered split (preset `classic-layered`)

The "Django-flavoured" layout — code is split horizontally by concern:
all routers in `api/`, all CRUD logic in `crud/`, all pydantic schemas in
`schemas/`, all configuration in `core/`. The shipped `main.py` is
**preserved** (it already wires CORS for you); generated database/auth
configs land under `src/core/`. With PostgreSQL, MySQL or SQLite
(`--database`), the example `items` API stores its records in that database
(model in `src/models/items.py`); otherwise they stay in a JSON file.

- 👤 **Who**: teams familiar with Django/Rails-style layouts, projects
  with many small endpoints sharing common CRUD plumbing.
- 📦 **Base template**: `fastapi-default`.
- 🧠 **Mental model**: "split code by what it _is_."

### `domain` — domain-oriented (preset `domain-starter`)

Code is split vertically by **business concept**: each domain owns its
own router, service, repository, and schemas under
`src/app/domains/<concept>/`. Comes with a `/health` endpoint and an
`items` example domain that you copy and rename for each new concept.
With PostgreSQL, MySQL or SQLite (`--database`), `items` stores its records
in that database; with MongoDB or Redis they stay in memory.
The shipped `main.py` (under `src/app/`) is preserved; generated configs
land under `src/app/core/`.

- 👤 **Who**: medium-sized APIs that will grow several distinct concepts
  (users, orders, billing, ...).
- 📦 **Base template**: `fastapi-domain-starter`.
- 🧠 **Mental model**: "split code by what it _does_ for the business."

### `production` — the domain layout, ready to deploy

The `domain` layout with PostgreSQL, Alembic, JWT login, coverage,
structured logs, ruff, GitHub Actions and Docker preselected. You can
change any of them in the customise step, or pass another `--database`.
The example `items` API stores its records in the selected SQL database.

- 👤 **Who**: people who want a deployable starting point and would rather
  remove what they do not need.
- 📦 **Base template**: `fastapi-domain-starter`.

## Comparison matrix

A side-by-side at a glance.

| | `hello` | `single-file` | `layered` | `domain` / `production` |
|---|---|---|---|---|
| Base template | `fastapi-hello` | `fastapi-single-module` | `fastapi-default` | `fastapi-domain-starter` |
| Project entry | `main.py` | `src/main.py` | `src/main.py` | `src/app/main.py` |
| Routers location | (inside `main.py`) | (inside `main.py`) | `src/api/routes/` | `src/app/domains/<concept>/router.py` |
| Per-domain folders | ❌ | ❌ | ❌ | ✅ |
| Built-in `/health` endpoint | ❌ | ✅ | ✅ | ✅ |
| CORS pre-wired in `main.py` | no | yes (env-driven) | yes (env-driven) | yes (env-driven) |
| pyproject-first | ✅ | optional | optional | ✅ |
| Best for | "one file to read" | "one-file prototype" | "split by concern" | "split by business concept" |

For the full per-feature contract (database / auth config target paths,
which selections need manual wiring vs auto-wiring, when warnings fire),
see the [Architecture Preset Matrix](../reference/preset-feature-matrix.md).

## Picking a template

`fastkit init --template <template>` is best when you want a **complete,
runnable example** rather than a guided assembly. Most templates roughly
correspond to one of the levels above, but they ship with extra
example code (CRUD endpoints over a mock store, custom response handling,
etc.). Only `fastapi-sqlmodel`, `fastapi-auth-jwt` and `fastapi-llm-agent` ship a `Dockerfile`.

| Template | Closest level | When to pick it |
|---|---|---|
| `fastapi-hello` | `hello` | Smallest app: three endpoints, one pydantic model, one test file. The first template to generate. |
| `fastapi-single-module` | `single-file` | Single-file demo. |
| `fastapi-default` | `layered` | Working CRUD demo with the layered layout. Good first stop. |
| `fastapi-domain-starter` | `domain` | Recommended for growing APIs; ships with an items domain example. |
| `fastapi-auth-jwt` | `domain` | Your API needs accounts. Access/refresh tokens, argon2id hashing, roles and scopes, Alembic migrations. |
| `fastapi-sqlmodel` | `domain` | Async persistence first: SQLModel + async SQLAlchemy, migrations, a generic CRUD base and paginated lists. Works with SQLite, PostgreSQL or MySQL through one `DATABASE_URL`. |
| `fastapi-llm-agent` | `domain` | A streaming Claude chat backend with a real tool-call loop and offline tests. |
| `fastapi-custom-response` | `layered` | Demonstrates custom response envelopes / formatting. |
| `fastapi-mcp` | (no direct level) | Model Context Protocol integration. |

### The three newer starters

Added in v1.4.0, all three follow the `domain-starter` shape (`src/app/`
with per-concept folders) so they compose with what you already know from
the `domain` level.

**`fastapi-auth-jwt` — authentication that survives contact with production.**
Access tokens are short-lived; refresh tokens rotate on every use and are
tracked by their `jti` in the database, so a replayed token is rejected
rather than silently accepted. Passwords are hashed with argon2id via
`pwdlib`. Logout is real: revoke one session or every session of a user.
Guards ship as dependencies — `get_current_user`,
`get_current_active_superuser`, and a `require_scopes(...)` factory. It runs
on SQLite with no external services and moves to PostgreSQL by setting
`DATABASE_URL`. Walkthrough: [JWT Authentication](../tutorial/auth-jwt.md).

**`fastapi-sqlmodel` — one model definition per concept.**
A SQLModel class is both the SQLAlchemy table and the pydantic schema, so a
new column is declared once and every request/response schema inherits it.
Async all the way down, async Alembic migrations, a `CRUDBase` that supplies
create / read / list / count / update / delete so each domain only writes
what is specific to it, and list endpoints wrapped in a page envelope.
Walkthrough: [SQLModel Persistence](../tutorial/sqlmodel.md).

**`fastapi-llm-agent` — a chat backend, not a `POST /completion` wrapper.**
Tokens stream to the client over SSE, and a tool-call loop runs until the
model is done or the iteration cap fires. Conversation history sits behind a
`ConversationStore` interface, so moving from the bundled dict to Redis is
one implementation. The test suite replaces the Anthropic client with a
scripted fake — deterministic, offline, no API key.
Walkthrough: [LLM Agent](../tutorial/llm-agent.md).

`fastkit list-templates` shows the live list with one-line descriptions.

## Common questions

**Q. Do I have to pick a level / template up front?**
No — you can always reorganize the generated code by hand later. The
levels are starting points, not contracts. Don't over-think the choice.

**Q. Which is the "modern" choice?**
`domain`. It's pyproject-first, ships with a `/health` endpoint,
and uses the layout most well-run mid-sized FastAPI projects converge on.

**Q. Can I switch from `layered` to `domain` later?**
Yes, but it's a manual refactor — there's no migration command. If you
think your project will grow enough to need domain folders, start there.

**Q. I have never written a FastAPI app. Where do I start?**
`fastkit init`, and press Enter at the level question (or
`fastkit init --template fastapi-hello`). It is one `main.py` with three endpoints
and their tests, and no settings. Read it, run it with `fastkit runserver`,
change an endpoint, then move on to the `layered` level.

**Q. What if I just want to learn FastAPI?**
Start with the `hello` or `layered` level — read the code, run the
tests, change a few endpoints. Once you're comfortable, the `domain` level
is the natural next step.

**Q. Where do I see the exact files each level generates?**
The [Architecture Preset Matrix](../reference/preset-feature-matrix.md)
is the reference page for that.

## Next steps

- [Quick Start](quick-start.md) — actually create your first project.
- [Creating Projects](creating-projects.md) — deeper walkthrough of the
  CLI flags.
- [JWT Authentication tutorial](../tutorial/auth-jwt.md),
  [SQLModel Persistence tutorial](../tutorial/sqlmodel.md), and
  [LLM Agent tutorial](../tutorial/llm-agent.md) — end-to-end walkthroughs
  of the three starters added in v1.4.0.
- [Domain-oriented Project tutorial](../tutorial/domain-starter.md) —
  if you picked the `domain` level, this is the end-to-end walkthrough of
  the generated tree, the bundled `items` example, and how to add your
  next domain.
- [Architecture Preset Matrix](../reference/preset-feature-matrix.md) —
  the full per-preset / per-feature contract.
