# Domain-oriented FastAPI with `fastapi-domain-starter`

Build a medium-sized FastAPI service with the recommended modern layout —
**one folder per business concept** under `src/app/domains/`. This
tutorial walks through the `fastapi-domain-starter` template end-to-end:
how to generate it, what each top-level package does, how the bundled
`items` example is wired, and how to add your next domain.

## What you'll learn

- Generating a project with `fastkit init --template fastapi-domain-starter`
- The role of `core`, `db`, `domains`, and `tests` in the layout
- How a domain is split into router → service → repository → schemas → models
- Adding a new domain with `fastkit addroute` and isolating its storage in tests
- How the bundled `/health` endpoint and `/api/v1/items` CRUD plug into the app

## Prerequisites

- Python 3.12+
- FastAPI-fastkit installed (`pip install fastapi-fastkit`)
- Comfort with basic FastAPI concepts (path operations, pydantic schemas, dependencies)

If this is your first FastAPI project, start with
[Building a Basic API Server](basic-api-server.md) instead — that
tutorial uses the simpler `fastapi-default` template.

## Step 1: Generate the project

```console
$ fastkit init --template fastapi-domain-starter

⚡ Create a FastAPI project

Project name: orders-api

Customise package manager and project details? [y/N]:

Project summary
┌─────────────────┬─────────────────────────────────────────────────┐
│ Project name    │ orders-api                                      │
│ Template        │ fastapi-domain-starter (FastAPI Domain Starter) │
│ Author          │ Jane Doe <jane@example.com> (from git config)   │
│ Package manager │ uv                                              │
│ Location        │ /home/jane/work/orders-api                      │
│ Environment     │ .venv with dependencies installed               │
└─────────────────┴─────────────────────────────────────────────────┘

Create the project? [Y/n]:
```

`fastkit` deploys the template, fills in placeholders, creates a virtual
environment, and installs dependencies. After it finishes, jump in:

```console
$ cd orders-api
$ bash scripts/run-server.sh    # or: uvicorn src.app.main:app --reload
```

API docs are then served at <http://127.0.0.1:8000/docs>.

## Step 2: The generated tree

```
orders-api/
├── README.md
├── pyproject.toml              # PEP 621 metadata + [tool.fastapi-fastkit]
├── requirements.txt            # pinned deps (template ships both files; you maintain them as you add packages)
├── .env                        # local settings, git-ignored (generated with a unique SECRET_KEY)
├── .env.example                # shareable copy with placeholder values; commit this one
├── .gitattributes              # LF for scripts and env files
├── .gitignore
├── scripts/
│   ├── format.sh               # black + isort
│   ├── lint.sh                 # black --check + isort --check + mypy
│   ├── run-server.sh           # uvicorn src.app.main:app --reload
│   └── test.sh                 # pytest
├── src/
│   ├── __init__.py
│   └── app/                    # the application package
│       ├── __init__.py
│       ├── main.py             # FastAPI() + middleware + api_router include
│       ├── core/               # cross-cutting configuration
│       │   ├── __init__.py
│       │   ├── config.py       # pydantic-settings (PROJECT_NAME, CORS, ...)
│       │   ├── pagination.py   # Page[T] envelope, limit/offset parameters
│       │   └── responses.py    # documented error responses
│       ├── db/                 # persistence abstractions
│       │   ├── __init__.py
│       │   └── memory.py       # InMemoryStore[T] generic key-value store
│       ├── api/                # transport-level routing
│       │   ├── __init__.py
│       │   ├── health.py       # GET /health (root level)
│       │   └── router.py       # aggregates every domain router (under /api/v1)
│       └── domains/            # business concepts (one folder each)
│           ├── __init__.py
│           └── items/          # the example domain
│               ├── __init__.py
│               ├── models.py       # @dataclass Item (entity)
│               ├── schemas.py      # ItemCreate, ItemUpdate, ItemRead (pydantic)
│               ├── repository.py   # ItemRepository over InMemoryStore
│               ├── service.py      # ItemService + ItemNotFoundError
│               └── router.py       # APIRouter endpoints
└── tests/
    ├── __init__.py
    ├── conftest.py             # TestClient fixture, store reset
    ├── test_health.py
    ├── test_items.py
    └── ...
```

The two ideas to internalize:

1. **`src/app/`** is the **application package** — everything the runtime
   imports lives here. Tests import from it (`from src.app.main import
   app`). The outer `src/` exists so the project is `pip install`-able.
2. **`src/app/domains/<concept>/`** is the **per-concept slice** — each
   business concept (items, orders, users, ...) owns its own router /
   service / repository / schemas / models and only those.

## Step 3: What each top-level package does

### `src/app/core/` — configuration

Holds cross-cutting application configuration. The bundled `config.py`
exposes a pydantic-settings `Settings` class read from `.env` /
environment variables:

```python
class Settings(BaseSettings):
    PROJECT_NAME: str = "<project_name>"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_CORS_ORIGINS: ... = []
    ...

settings = Settings()
```

`main.py` reads `settings.PROJECT_NAME`, `settings.API_V1_PREFIX`, and
`settings.all_cors_origins` to wire the FastAPI app.

The shipped code does not read `SECRET_KEY`; it is there for signing
features you add. With any `ENVIRONMENT` other than `development` (`staging`,
`production`) the app refuses to start while it is missing, an example value
such as `changethis`, or shorter than 32 bytes.

**When to add to `core/`:** anything not specific to one domain — global
settings, structured logging, custom middleware, security helpers, etc.

### `src/app/db/` — persistence boundary

Holds the abstraction over your data store. The starter ships
`memory.py` — a process-local `InMemoryStore[T]` generic over the entity
type. Each domain's repository wraps an `InMemoryStore`, so swapping in
SQLAlchemy / async drivers later is a contained change: only the
repositories need to be rewritten.

```python
class InMemoryStore(Generic[T]):
    def list(self) -> Iterable[T]: ...
    def get(self, id_: int) -> Optional[T]: ...
    def add(self, item: T) -> int: ...
    def replace(self, id_: int, item: T) -> bool: ...
    def delete(self, id_: int) -> bool: ...
    def clear(self) -> None: ...
```

**When to grow `db/`:** add a `session.py` with your real database
session factory once you migrate off `InMemoryStore`. Keep the
public method shape (`list` / `get` / `add` / ...) the same so the
domain repositories don't have to change their internal contract.

### `src/app/api/` — transport routing

Two pieces:

- `health.py` — a small `APIRouter` exposing `GET /health` returning
  `{"status": "ok"}`. Side-effect-free, ideal for liveness probes. It is
  mounted at the root, not under `/api/v1`.
- `router.py` — the **top-level aggregator**. It includes every domain's
  router, and that single combined `api_router` is mounted on the FastAPI
  app under `/api/v1`. Each domain router carries its own prefix and tag:

```python
# src/app/api/router.py
api_router = APIRouter()
api_router.include_router(items_router.router)  # APIRouter(prefix="/items", tags=["items"])
```

```python
# src/app/main.py
app.include_router(health.router)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
```

**Why aggregate here:** when you add a new domain, you only edit
`src/app/api/router.py` to register its router. `main.py` never changes.

### `src/app/domains/<concept>/` — business slices

This is where most of your code lives as the project grows. Each domain
owns five files:

| File | Role |
|---|---|
| `models.py` | Domain entity (a `@dataclass` in the starter; could be SQLAlchemy / SQLModel later). The internal shape — not the wire format. |
| `schemas.py` | API I/O schemas (pydantic). Separate from the entity so the wire format can evolve without touching domain logic. |
| `repository.py` | Data access. Wraps the store with item-typed methods. The seam where persistence is swapped in/out. |
| `service.py` | Business logic. Routers call into `service`, never directly into `repository`. Domain-specific exceptions (e.g. `ItemNotFoundError`) live here. |
| `router.py` | HTTP transport. Translates pydantic schemas ↔ service calls; turns domain exceptions into `HTTPException`s. |

The **dependency direction** is `router → service → repository → store`.
Each layer only depends on the layer below it. Schemas are referenced by
the router and service; models are referenced by the repository and
service.

### `tests/`

Mirrors the runtime layout — one test module per surface that has
behavior worth pinning. The starter ships:

- `conftest.py` — autouse fixture that calls `service.reset_store()` of
  every domain package between tests, plus a `client` fixture wrapping
  `TestClient(app)`.
- `test_health.py` — verifies `GET /health` returns 200 +
  `{"status": "ok"}`.
- `test_items.py` — full CRUD coverage of the items endpoints,
  including a 404 for unknown ids and a 422 for an invalid payload.

Run with:

```console
$ bash scripts/test.sh         # or: pytest
```

## Step 4: Walk through the bundled `items` domain

The example domain is a CRUD over a tiny entity:

```python
# src/app/domains/items/models.py
@dataclass
class Item:
    id: int
    name: str
    price: float
    in_stock: bool = True
```

API schemas separate the input shape from the output shape so we can
add server-controlled fields (`id`) and validation (price ≥ 0):

```python
# src/app/domains/items/schemas.py
class ItemCreate(BaseModel):          # POST and PUT body
    name: str = Field(min_length=1, max_length=120)
    price: float = Field(ge=0)
    in_stock: bool = True

class ItemUpdate(BaseModel):          # PATCH body: every field optional, null rejected
    name: str | None = Field(default=None, min_length=1, max_length=120)
    price: float | None = Field(default=None, ge=0)
    in_stock: bool | None = None

class ItemRead(BaseModel):
    id: int
    name: str
    price: float
    in_stock: bool
    model_config = ConfigDict(from_attributes=True)
```

The repository wraps the in-memory store and assigns ids on insert:

```python
# src/app/domains/items/repository.py
class ItemRepository:
    def __init__(self, store: Optional[InMemoryStore[Item]] = None) -> None:
        self._store = store if store is not None else _store

    def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        item = Item(id=0, name=name, price=price, in_stock=in_stock)
        new_id = self._store.add(item)
        item.id = new_id
        return item
    # list_page / count / get / replace / update / delete / reset elided
```

The service layer is where business rules accumulate. Today it's a
thin pass-through with one custom exception, but this is where future
policy lives ("can't delete an item that's in an open order", etc.):

```python
# src/app/domains/items/service.py
class ItemNotFoundError(Exception): ...   # message: "Item not found"

class ItemService:
    def __init__(self, repository: Optional[ItemRepository] = None) -> None:
        self._repository = repository if repository is not None else ItemRepository()

    def get_item(self, item_id: int) -> Item:
        item = self._repository.get(item_id)
        if item is None:
            raise ItemNotFoundError(item_id)
        return item
    # list_page / count / create_item / replace_item / update_item / delete_item elided
```

The router is the only piece that knows about HTTP. Notice it takes the
service through a dependency (`ItemServiceDep`) so tests can override it,
and it maps `ItemNotFoundError` → `HTTPException(404)`:

```python
# src/app/domains/items/router.py
router = APIRouter(prefix="/items", tags=["items"])

def get_item_service() -> ItemService:
    return ItemService()

ItemServiceDep = Annotated[ItemService, Depends(get_item_service)]

@router.get("/{item_id}", responses=error_responses(404))
def get_item(item_id: int, service: ItemServiceDep) -> ItemRead:
    try:
        return ItemRead.model_validate(service.get_item(item_id))
    except ItemNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
```

The full router exposes:

| Method | Path | What it does |
|---|---|---|
| `GET` | `/api/v1/items` | List items (`limit` 1-100, default 20; `offset`) |
| `GET` | `/api/v1/items/{item_id}` | Read one |
| `POST` | `/api/v1/items` | Create (returns 201 with `Location`) |
| `PUT` | `/api/v1/items/{item_id}` | Replace |
| `PATCH` | `/api/v1/items/{item_id}` | Update the fields sent |
| `DELETE` | `/api/v1/items/{item_id}` | Delete (returns 204) |
| `GET` | `/health` | Liveness probe |

Try it:

```console
$ curl -X POST http://127.0.0.1:8000/api/v1/items \
       -H 'Content-Type: application/json' \
       -d '{"name":"Mug","price":9.5,"in_stock":true}'
{"id":1,"name":"Mug","price":9.5,"in_stock":true}

$ curl http://127.0.0.1:8000/api/v1/items
{"items":[{"id":1,"name":"Mug","price":9.5,"in_stock":true}],"total":1,"limit":20,"offset":0}

$ curl http://127.0.0.1:8000/api/v1/items/999
{"detail":"Item not found"}
```

## Step 5: Add your next domain

From the generated project's root, add a `users` domain:

```console
$ fastkit addroute users
```

The command reads `[tool.fastapi-fastkit].preset`, or infers it from `template`
when `preset` is absent. Projects created with `init --template`, the `domain` and
`production` levels, or `init --config` therefore choose the domain layout for domain-starter.
The selected layout is displayed before confirmation.
You can also select it explicitly:

```console
$ fastkit addroute users . --layout=domain
```

`--layout=classic-layer` generates the traditional `api/routes`, `crud`, and
`schemas` structure. That is also the default for `classic-layered`,
`single-module`, the `minimal` preset of projects generated by fastkit 1.x, and projects without preset or template metadata and without
a `domains/` package. An unknown preset falls back to `classic-layer` with a
warning. The option does not change the project's preset.

### Generated domain

```text
src/app/domains/users/
├── __init__.py
├── models.py       # User with id, name and description
├── schemas.py      # UserCreate, UserUpdate and UserRead
├── repository.py   # UserRepository: typed, in-memory CRUD
├── service.py      # UserService and UserNotFoundError
└── router.py       # endpoints and get_user_service dependency
tests/test_users.py # tests for every endpoint
```

Class names are the singular PascalCase form of the route name (`users`
becomes `User`); pass `--entity` to choose another. Customize these files
to introduce the fields and behavior your business concept requires.

The router carries `prefix="/users"` and `tags=["users"]` and is registered
automatically in `src/app/api/router.py`, which is mounted under `/api/v1`:

| Method | Endpoint | Result |
|--------|----------|--------|
| GET | `/api/v1/users` | List entities, 200 with the page envelope |
| GET | `/api/v1/users/{user_id}` | Read entity, 200 or 404 |
| POST | `/api/v1/users` | Create entity, 201 with `Location` |
| PUT | `/api/v1/users/{user_id}` | Replace entity, 200 or 404 |
| PATCH | `/api/v1/users/{user_id}` | Update the fields sent, 200 or 404 |
| DELETE | `/api/v1/users/{user_id}` | Delete entity, empty 204 or 404 |

POST and PUT accept `{"name": "Alice"}` plus an optional `description`;
`name` must have 1–120 characters. The repository assigns an ID starting at
1. PUT preserves that ID.

The new repository is self-contained; it does not use the bundled items
domain's `db.memory` store. Each explicit repository instance has independent
storage, while the default instance is shared between requests in this domain
and process. CRUD operations are protected by a lock. Data is lost on restart
and is not shared between worker processes; replace the repository when you
need durable storage.

### Tests

`addroute` writes `tests/test_users.py`. The starter's autouse fixture calls
`service.reset_store()` of every domain, so the new domain starts empty in
each test. In older projects, add this call to the existing reset fixture, or
override `get_user_service` with a service on a fresh `UserRepository`.

Running `addroute` again for a route that is already in place does nothing;
a route whose files exist but are not registered is refused. Check HTTP paths
and methods yourself when combining routers; the generator does not detect
overlapping endpoints.

## Step 6: Where to go next

- The [Architecture Preset Matrix](../reference/preset-feature-matrix.md)
  shows what `fastkit init` generates for each level and how
  each feature is wired into the template's `main.py` under
  `domain-starter`.
- The [`fastapi-default` tutorial](basic-api-server.md) covers the
  layered alternative if you'd like to compare layouts before
  committing.
- For database integration, the
  [SQLModel tutorial](sqlmodel.md) shows the
  async SQLModel + Alembic pattern. The same ideas drop into
  `src/app/db/` and the per-domain `repository.py` files.

## Recap

- **Generation**: `fastkit init --template fastapi-domain-starter` →
  `bash scripts/run-server.sh` → docs at `/docs`.
- **Layout**: `core/` for config, `db/` for persistence abstractions,
  `domains/<concept>/` for business slices, `api/router.py` as the
  single aggregation point, `tests/` mirroring runtime modules.
- **Adding a domain**: run `fastkit addroute users`, customize the generated
  `Users*` CRUD scaffold, and add tests with isolated repositories.
  The router is registered automatically.
