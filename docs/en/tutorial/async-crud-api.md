# Building Asynchronous CRUD APIs

Learn how to build high-performance CRUD APIs using FastAPI's asynchronous processing capabilities. In this tutorial, we'll implement asynchronous file I/O and efficient data processing using the `fastapi-async-crud` template.

## What You'll Learn in This Tutorial

- Understanding asynchronous FastAPI applications
- Asynchronous CRUD operations using `async/await` syntax
- Asynchronous file processing with aiofiles
- Writing and executing asynchronous tests
- Performance optimization techniques

## Prerequisites

- Completed the [Basic API Server Tutorial](basic-api-server.md)
- Understanding of Python's `async/await` basic concepts
- FastAPI-fastkit installed

## Why Asynchronous Processing is Needed

Let's understand the difference between synchronous and asynchronous processing:

### Synchronous Processing

```python
def process_items():
    item1 = read_file("item1.json")      # Wait 2 seconds
    item2 = read_file("item2.json")      # Wait 2 seconds
    item3 = read_file("item3.json")      # Wait 2 seconds
    return [item1, item2, item3]         # Total: 6 seconds
```

### Asynchronous Processing

```python
async def process_items():
    item1_task = read_file_async("item1.json")  # Start concurrently
    item2_task = read_file_async("item2.json")  # Start concurrently
    item3_task = read_file_async("item3.json")  # Start concurrently

    items = await asyncio.gather(item1_task, item2_task, item3_task)
    return items                                # Total: 2 seconds
```

## Step 1: Creating an Asynchronous CRUD Project

Create a project using the `fastapi-async-crud` template:

<div class="termy">

```console
$ fastkit startdemo fastapi-async-crud
Enter the project name: async-todo-api
Enter the author name: Developer Kim
Enter the author email: developer@example.com
Enter the project description: Asynchronous todo management API
Deploying FastAPI project using 'fastapi-async-crud' template

           Project Information
┌──────────────┬─────────────────────────────────────────┐
│ Project Name │ async-todo-api                          │
│ Author       │ Developer Kim                           │
│ Author Email │ developer@example.com                   │
│ Description  │ Asynchronous todo management API        │
└──────────────┴─────────────────────────────────────────┘

       Template Dependencies
┌──────────────┬───────────────────┐
│ Dependency 1 │ fastapi           │
│ Dependency 2 │ uvicorn           │
│ Dependency 3 │ pydantic          │
│ Dependency 4 │ pydantic-settings │
│ Dependency 5 │ aiofiles          │
│ Dependency 6 │ pytest-asyncio    │
└──────────────┴───────────────────┘

Select package manager (pip, uv, pdm, poetry) [uv]: uv
Do you want to proceed with project creation? [y/N]: y

✨ FastAPI project 'async-todo-api' from 'fastapi-async-crud' has been created successfully!
```

</div>

## Step 2: Analyzing Project Structure

Let's examine the key differences in the generated project:

```
async-todo-api/
├── src/
│   ├── main.py                    # Asynchronous FastAPI application
│   ├── api/
│   │   ├── api.py                # Router mounted under /api/v1
│   │   ├── deps.py               # ItemStoreDep dependency
│   │   └── routes/
│   │       └── items.py          # Asynchronous CRUD endpoints
│   ├── crud/
│   │   └── items.py              # Asynchronous data processing logic
│   ├── schemas/
│   │   └── items.py              # Data models (same)
│   ├── mocks/
│   │   └── mock_items.json       # JSON file database
│   └── core/
│       ├── config.py             # Configuration file
│       ├── pagination.py         # Page envelope, limit/offset parameters
│       └── responses.py          # Documented error responses
└── tests/
    ├── conftest.py               # Asynchronous test configuration
    └── test_items.py             # Asynchronous test cases
```

### Key Differences

1. **aiofiles**: Asynchronous file I/O processing
2. **pytest-asyncio**: Asynchronous test support
3. **async/await pattern**: All CRUD operations implemented asynchronously

## Step 3: Understanding Asynchronous CRUD Logic

### Asynchronous Data Processing (`src/crud/items.py`)

`ItemStore` keeps the items in `src/mocks/mock_items.json`. It reads the file
with aiofiles, writes it atomically in a worker thread
(`asyncio.to_thread`), serialises changes with an `asyncio.Lock`, and never
reuses an id:

```python
class ItemStore:
    def __init__(self, path: Path) -> None: ...

    async def list_page(self, offset: int, limit: int) -> tuple[list[ItemData], int]: ...
    async def get(self, item_id: int) -> ItemData | None: ...
    async def create(self, data: ItemData) -> ItemData: ...
    async def replace(self, item_id: int, data: ItemData) -> ItemData | None: ...
    async def update(self, item_id: int, changes: ItemData) -> ItemData | None: ...
    async def delete(self, item_id: int) -> bool: ...
```

The routes get the store through the `ItemStoreDep` dependency
(`src/api/deps.py`), so tests can replace it.

### Asynchronous API Endpoints (`src/api/routes/items.py`)

The router is mounted under `/api/v1` (`API_V1_PREFIX`):

```python
router = APIRouter(prefix="/items", tags=["items"])


@router.get("")
async def list_items(
    store: ItemStoreDep,
    limit: LimitParam = DEFAULT_LIMIT,
    offset: OffsetParam = 0,
) -> Page[ItemRead]:
    items, total = await store.list_page(offset=offset, limit=limit)
    return Page[ItemRead](
        items=[ItemRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{item_id}", responses=error_responses(404))
async def get_item(item_id: int, store: ItemStoreDep) -> ItemRead:
    item = await store.get(item_id)
    if item is None:
        raise item_not_found()  # 404 {"detail": "Item not found"}
    return ItemRead.model_validate(item)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: ItemCreate, request: Request, response: Response, store: ItemStoreDep
) -> ItemRead:
    item = await store.create(payload.model_dump())
    response.headers["Location"] = str(request.url_for("get_item", item_id=item["id"]))
    return ItemRead.model_validate(item)
```

`PUT /api/v1/items/{item_id}` replaces an item (it takes `ItemCreate`),
`PATCH` changes only the fields sent (`ItemUpdate`), and `DELETE` returns 204
with no body.

## Step 4: Running Server and Testing

Navigate to the project directory and run the server:

<div class="termy">

```console
$ cd async-todo-api
$ fastkit runserver
Starting FastAPI server at 127.0.0.1:8000...

INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [12345] using WatchFiles
INFO:     Started server process [12346]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

</div>

### Performance Testing

Let's verify the performance of asynchronous processing. Try sending multiple requests simultaneously:

**Concurrent Request Testing (Python Script)**

```python
import asyncio
import aiohttp
import time

async def create_item(session, item_data):
    async with session.post("http://127.0.0.1:8000/api/v1/items", json=item_data) as response:
        return await response.json()

async def test_concurrent_requests():
    start_time = time.time()

    items_to_create = [
        {"name": f"Item {i}", "description": f"Description {i}", "price": i * 10, "category": "demo"}
        for i in range(1, 11)  # Create 10 items concurrently
    ]

    async with aiohttp.ClientSession() as session:
        tasks = [create_item(session, item) for item in items_to_create]
        results = await asyncio.gather(*tasks)

    end_time = time.time()
    print(f"Created 10 items in: {end_time - start_time:.2f} seconds")
    print(f"Number of items created: {len(results)}")

# Run test
# asyncio.run(test_concurrent_requests())
```

## Step 5: Writing Asynchronous Tests

### Test Configuration (`tests/conftest.py`)

```python
@pytest.fixture
def store(tmp_path: Path) -> ItemStore:
    """Item store on a temporary file, so tests never touch src/mocks."""
    path = tmp_path / "items.json"
    path.write_text(json.dumps(SEED_ITEMS), encoding="utf-8")
    return ItemStore(path)


@pytest.fixture
async def client(store: ItemStore) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_item_store] = lambda: store
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()
```

pytest-asyncio's mode and fixture loop scope are set in `pyproject.toml`, so
no `event_loop` fixture is needed.

### Asynchronous Test Cases (`tests/test_items.py`)

```python
ITEMS_URL = "/api/v1/items"


async def test_create_item(client: AsyncClient) -> None:
    item_data = {"name": "Test Item", "price": 100.0, "category": "test"}

    response = await client.post(ITEMS_URL, json=item_data)

    assert response.status_code == 201
    data = response.json()
    assert response.headers["location"].endswith(f"{ITEMS_URL}/{data['id']}")
    assert data["name"] == item_data["name"]


async def test_list_items(client: AsyncClient) -> None:
    response = await client.get(ITEMS_URL, params={"limit": 1, "offset": 0})

    assert response.status_code == 200
    page = response.json()
    assert set(page) == {"items", "total", "limit", "offset"}
    assert len(page["items"]) == 1


async def test_concurrent_creates(client: AsyncClient) -> None:
    payloads = [{"name": f"Item{i}", "price": i * 10, "category": "test"} for i in range(5)]

    responses = await asyncio.gather(*(client.post(ITEMS_URL, json=p) for p in payloads))

    assert all(r.status_code == 201 for r in responses)
    assert len({r.json()["id"] for r in responses}) == 5
```

### Running Tests

<div class="termy">

```console
$ pytest tests/ -v
======================== test session starts ========================
tests/test_items.py::test_list_items_returns_a_page PASSED
tests/test_items.py::test_create_item_returns_201_and_location PASSED
tests/test_items.py::test_delete_item_returns_204 PASSED
...
```

</div>

## Step 6: Performance Monitoring and Optimization

### Adding Response Time Measurement Middleware

Let's add performance monitoring to `src/main.py`:

```python
import time
from fastapi import FastAPI, Request
from src.api.api import api_router
from src.core.config import settings

app = FastAPI(title=settings.PROJECT_NAME)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add request processing time to headers"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response

app.include_router(api_router, prefix=settings.API_V1_PREFIX)

@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
```

### Implementing Asynchronous Batch Processing

Let's add batch endpoints for processing multiple items at once:

```python
# Add to src/api/routes/items.py

@router.post("/batch", status_code=status.HTTP_201_CREATED)
async def create_items_batch(items: list[ItemCreate], store: ItemStoreDep) -> list[ItemRead]:
    """Create multiple items concurrently (batch processing)"""
    import asyncio

    # Execute all item creation tasks concurrently
    tasks = [store.create(item.model_dump()) for item in items]
    created_items = await asyncio.gather(*tasks)

    return [ItemRead.model_validate(item) for item in created_items]

@router.get("/batch/{item_ids}")
async def read_items_batch(item_ids: str, store: ItemStoreDep) -> list[ItemRead]:
    """Retrieve multiple items concurrently (batch processing)"""
    import asyncio

    # Parse comma-separated IDs
    ids = [int(id.strip()) for id in item_ids.split(",")]

    # Execute all item retrieval tasks concurrently
    tasks = [store.get(item_id) for item_id in ids]
    items = await asyncio.gather(*tasks)

    # Return only non-None items
    return [ItemRead.model_validate(item) for item in items if item is not None]
```

### Batch Processing Testing

<div class="termy">

```console
# Batch creation test
$ curl -X POST "http://127.0.0.1:8000/api/v1/items/batch" \
  -H "Content-Type: application/json" \
  -d '[
    {"name": "Item1", "description": "Description1", "price": 10.0, "category": "demo"},
    {"name": "Item2", "description": "Description2", "price": 20.0, "category": "demo"},
    {"name": "Item3", "description": "Description3", "price": 30.0, "category": "demo"}
  ]'

# Batch retrieval test
$ curl -X GET "http://127.0.0.1:8000/api/v1/items/batch/1,2,3"
```

</div>

## Step 7: Advanced Asynchronous Patterns

### Implementing Rate Limiting

```python
import asyncio
from collections import defaultdict
from fastapi import HTTPException, Request
from datetime import datetime, timedelta

class AsyncRateLimiter:
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)

    async def is_allowed(self, client_ip: str) -> bool:
        now = datetime.now()
        cutoff = now - timedelta(seconds=self.window_seconds)

        # remove old request records
        self.requests[client_ip] = [
            req_time for req_time in self.requests[client_ip]
            if req_time > cutoff
        ]

        # check current request count
        if len(self.requests[client_ip]) >= self.max_requests:
            return False

        # add current request record
        self.requests[client_ip].append(now)
        return True

# global rate limiter instance
rate_limiter = AsyncRateLimiter()

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host

    if not await rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many requests"
        )

    response = await call_next(request)
    return response
```

### Implementing Asynchronous Caching

```python
import asyncio
from typing import Optional, Any
from datetime import datetime, timedelta

class AsyncCache:
    def __init__(self):
        self._cache = {}
        self._expiry = {}

    async def get(self, key: str) -> Optional[Any]:
        # remove expired items
        if key in self._expiry and datetime.now() > self._expiry[key]:
            del self._cache[key]
            del self._expiry[key]
            return None

        return self._cache.get(key)

    async def set(self, key: str, value: Any, ttl_seconds: int = 300):
        self._cache[key] = value
        self._expiry[key] = datetime.now() + timedelta(seconds=ttl_seconds)

    async def delete(self, key: str):
        self._cache.pop(key, None)
        self._expiry.pop(key, None)

# global cache instance
cache = AsyncCache()

# modify CRUD methods to use cache
async def get_items_cached(self) -> List[Item]:
    """Retrieve items using cache"""
    cache_key = "all_items"
    cached_items = await cache.get(cache_key)

    if cached_items:
        return cached_items

    # if cache is not found, read from file
    items = await self.get_items()
    await cache.set(cache_key, items, ttl_seconds=60)  # 1 minute cache

    return items
```

## Step 8: Production Considerations

### Managing Connection Pools

```python
# add to src/core/config.py
class Settings(BaseSettings):
    # ... existing settings ...

    # asynchronous processing related settings
    MAX_CONCURRENT_REQUESTS: int = 100
    REQUEST_TIMEOUT: int = 30
    CONNECTION_POOL_SIZE: int = 20

settings = Settings()
```

### Improving Error Handling

```python
import logging
from fastapi import HTTPException
from typing import Union

logger = logging.getLogger(__name__)

async def safe_async_operation(operation, *args, **kwargs) -> Union[Any, None]:
    """Execute safe asynchronous operation"""
    try:
        return await operation(*args, **kwargs)
    except asyncio.TimeoutError:
        logger.error(f"Timeout in {operation.__name__}")
        raise HTTPException(status_code=504, detail="Request timeout")
    except Exception as e:
        logger.error(f"Error in {operation.__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")

# usage example
@router.get("/safe/{item_id}")
async def read_item_safe(item_id: int, store: ItemStoreDep):
    return await safe_async_operation(store.get, item_id)
```

## Next Steps

You've completed building an asynchronous CRUD API! Next things to try:

1. **[Database Integration](database-integration.md)** - Using PostgreSQL with asynchronous SQLAlchemy
2. **[Docker Containerization](docker-deployment.md)** - Containerizing asynchronous applications
3. **[Custom Response Handling](custom-response-handling.md)** - Advanced response formats and error handling

<!-- 4. **[Building Real-time APIs](websocket-realtime-api.md)** - Real-time communication with WebSocket -->

## Summary

In this tutorial, we used asynchronous FastAPI to:

- ✅ Implement asynchronous CRUD operations
- ✅ Optimize file I/O with aiofiles
- ✅ Handle concurrent requests and performance testing
- ✅ Write and execute asynchronous tests
- ✅ Implement batch processing and advanced asynchronous patterns
- ✅ Address production considerations (caching, error handling, connection management)

Mastering asynchronous processing enables you to build high-performance API servers!
