# Building a Basic API Server

Learn how to quickly build a simple REST API server using FastAPI-fastkit. This tutorial is suitable for FastAPI beginners and covers creating basic CRUD APIs.

## What You'll Learn in This Tutorial

- Creating a basic API server with the `fastkit startdemo` command
- Understanding FastAPI project structure
- Using basic CRUD endpoints
- API testing and documentation
- Project expansion methods

## Prerequisites

- Python 3.12 or higher installed
- FastAPI-fastkit installed (`pip install fastapi-fastkit`)
- Basic Python knowledge

## Step 1: Creating a Basic API Project

Let's create a basic API server using the `fastapi-default` template.

<div class="termy">

```console
$ fastkit startdemo fastapi-default
Enter the project name: my-first-api
Enter the author name: Developer Kim
Enter the author email: developer@example.com
Enter the project description: My first FastAPI server
Deploying FastAPI project using 'fastapi-default' template

           Project Information
┌──────────────┬────────────────────────────┐
│ Project Name │ my-first-api               │
│ Author       │ Developer Kim              │
│ Author Email │ developer@example.com      │
│ Description  │ My first FastAPI server    │
└──────────────┴────────────────────────────┘

       Template Dependencies
┌──────────────┬───────────────────┐
│ Dependency 1 │ fastapi           │
│ Dependency 2 │ uvicorn           │
│ Dependency 3 │ pydantic          │
│ Dependency 4 │ pydantic-settings │
│ Dependency 5 │ python-dotenv     │
└──────────────┴───────────────────┘

Select package manager (pip, uv, pdm, poetry) [uv]: uv
Do you want to proceed with project creation? [y/N]: y

✨ FastAPI project 'my-first-api' from 'fastapi-default' has been created successfully!
```

</div>

## Step 2: Understanding the Generated Project Structure

Let's examine the generated project structure:

```
my-first-api/
├── README.md                 # Project documentation
├── requirements.txt          # Dependency package list
├── pyproject.toml            # Package and tool configuration
├── .env.example              # Settings to share (.env is generated, git-ignored)
├── scripts/
│   └── run-server.sh        # Server execution script
├── src/                     # Main source code
│   ├── main.py              # FastAPI application entry point
│   ├── core/
│   │   ├── config.py        # Configuration management
│   │   ├── pagination.py    # Page envelope, limit/offset parameters
│   │   └── responses.py     # Documented error responses
│   ├── api/
│   │   ├── api.py           # API router collection
│   │   ├── deps.py          # Shared dependencies (the item store)
│   │   └── routes/
│   │       └── items.py     # Item-related endpoints
│   ├── schemas/
│   │   └── items.py         # Data model definitions
│   ├── crud/
│   │   └── items.py         # Data processing logic
│   └── mocks/
│       └── mock_items.json  # Test data
└── tests/                   # Test code
    ├── __init__.py
    ├── conftest.py
    ├── test_items.py
    └── ...
```

### Key File Descriptions

- **`src/main.py`**: FastAPI application entry point
- **`src/api/routes/items.py`**: Item-related API endpoint definitions
- **`src/schemas/items.py`**: Request/response data structure definitions
- **`src/crud/items.py`**: Item store backed by the JSON file
- **`src/mocks/mock_items.json`**: Sample data for development (tests use a temporary copy)

## Step 3: Running the Server

Let's navigate to the generated project directory and run the server.

<div class="termy">

```console
$ cd my-first-api
$ fastkit runserver
Starting FastAPI server at 127.0.0.1:8000...

INFO:     Will watch for changes in these directories: ['/path/to/my-first-api']
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [12345] using WatchFiles
INFO:     Started server process [12346]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

</div>

Once the server is successfully running, you can access the following URLs in your browser:

- **Health check**: http://127.0.0.1:8000/health returns `{"status": "ok"}`
- **Swagger UI Documentation**: http://127.0.0.1:8000/docs
- **ReDoc Documentation**: http://127.0.0.1:8000/redoc

## Step 4: Exploring API Endpoints

The generated API provides the following endpoints by default, under the
`/api/v1` prefix (`API_V1_PREFIX`):

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/items` | List items, one page at a time (`limit` 1-100, default 20; `offset`) |
| GET | `/api/v1/items/{item_id}` | Retrieve specific item (404 if missing) |
| POST | `/api/v1/items` | Create new item (201 with a `Location` header) |
| PUT | `/api/v1/items/{item_id}` | Replace an item (every field required) |
| PATCH | `/api/v1/items/{item_id}` | Change only the fields sent |
| DELETE | `/api/v1/items/{item_id}` | Delete item (204, no body) |

### Testing the API

**1. Retrieving All Items**

<div class="termy">

```console
$ curl -X GET "http://127.0.0.1:8000/api/v1/items"
{
  "items": [
    {
      "id": 1,
      "name": "Test Item 1",
      "description": null,
      "price": 20.0,
      "category": "test"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

</div>

**2. Creating a New Item**

<div class="termy">

```console
$ curl -i -X POST "http://127.0.0.1:8000/api/v1/items" \
     -H "Content-Type: application/json" \
     -d '{
       "name": "Keyboard",
       "description": "Mechanical keyboard",
       "price": 150.00,
       "category": "peripherals"
     }'

HTTP/1.1 201 Created
location: http://127.0.0.1:8000/api/v1/items/2

{
  "id": 2,
  "name": "Keyboard",
  "description": "Mechanical keyboard",
  "price": 150.0,
  "category": "peripherals"
}
```

</div>

**3. Retrieving a Specific Item**

<div class="termy">

```console
$ curl -X GET "http://127.0.0.1:8000/api/v1/items/1"
{
  "id": 1,
  "name": "Test Item 1",
  "description": null,
  "price": 20.0,
  "category": "test"
}
```

</div>

## Step 5: Testing API with Swagger UI

Navigate to http://127.0.0.1:8000/docs in your browser to view the automatically generated API documentation.

What you can do with Swagger UI:

1. **View API Endpoints**: Visually see all available endpoints
2. **Check Request/Response Schemas**: View input/output formats for each endpoint
3. **Test APIs Directly**: Make actual API calls with the "Try it out" button
4. **View Example Data**: See example request/response data for each endpoint

### How to Use Swagger UI

1. Click on the `/api/v1/items` GET endpoint
2. Click the "Try it out" button
3. Click the "Execute" button
4. View the server response

## Step 6: Understanding Code Structure

### Main Application (`src/main.py`)

```python
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from src.api.api import api_router
from src.core.config import settings

app = FastAPI(title=settings.PROJECT_NAME)

# CORS only for the origins in BACKEND_CORS_ORIGINS
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials="*" not in settings.all_cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# fastkit:routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
```

### Item Schema (`src/schemas/items.py`)

```python
from pydantic import BaseModel, ConfigDict, Field


class ItemBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    price: float = Field(ge=0)
    category: str = Field(min_length=1, max_length=50)


class ItemCreate(ItemBase):
    """POST and PUT body: every required field must be sent."""


class ItemUpdate(BaseModel):
    """PATCH body: send only the fields to change."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    price: float | None = Field(default=None, ge=0)
    category: str | None = Field(default=None, min_length=1, max_length=50)


class ItemRead(ItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
```

### CRUD Logic (`src/crud/items.py`)

`ItemStore` keeps the items in `src/mocks/mock_items.json`. It exposes
`list_page(offset, limit)`, `get`, `create`, `replace`, `update` and
`delete`, serialises access with a lock, never reuses an id, and writes the
file atomically. The routes receive it through the `ItemStoreDep` dependency
from `src/api/deps.py`, which the tests override with a temporary file.

## Step 7: Expanding the Project

### Adding New Routes

You can add new endpoints using the `fastkit addroute` command:

<div class="termy">

```console
$ fastkit addroute users
                       Adding New Route
┌──────────────────┬──────────────────────────────────────────┐
│ Project          │ my-first-api                             │
│ Route Name       │ users                                    │
│ Layout           │ classic-layer                            │
│ Path             │ /users                                   │
│ Entity           │ User                                     │
│ Schemas          │ UserCreate, UserUpdate, UserRead         │
└──────────────────┴──────────────────────────────────────────┘

Do you want to add route 'users' to the current project? [Y/n]: y

✨ Successfully added new route 'users' to the current project!
```

</div>

This command creates the following files:

- `src/api/routes/users.py` - CRUD endpoints under `/api/v1/users`
- `src/schemas/users.py` - `UserCreate`, `UserUpdate`, `UserRead`
- `src/crud/users.py` - In-memory repository
- `tests/test_users.py` - Tests for the new endpoints

### Customizing Environment Configuration

You can modify the `src/core/config.py` file to change project settings:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    PROJECT_NAME: str = "my-first-api"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_CORS_ORIGINS: CorsOrigins = []

settings = Settings()
```

With any `ENVIRONMENT` other than `development` (`staging`, `production`), the
app refuses to start unless `SECRET_KEY` is set explicitly to a non-example
value of at least 32 bytes.

## Step 8: Running Tests

The project includes basic tests:

<div class="termy">

```console
$ pytest tests/ -v
======================== test session starts ========================
tests/test_items.py::test_list_items_returns_a_page PASSED
tests/test_items.py::test_create_item_returns_201_and_location PASSED
tests/test_items.py::test_put_replaces_the_whole_item PASSED
tests/test_items.py::test_delete_item_returns_204 PASSED
...
```

</div>

The tests run against a temporary copy of the item data, so the shipped
`mock_items.json` is never modified.

## Next Steps

You've completed building a basic API server! Next things to try:

1. **[Building Asynchronous CRUD APIs](async-crud-api.md)** - Learn more complex asynchronous processing
2. **[Database Integration](database-integration.md)** - Using PostgreSQL and SQLAlchemy
3. **[Docker Containerization](docker-deployment.md)** - Preparing for production deployment
4. **[Custom Response Handling](custom-response-handling.md)** - Advanced response format configuration

## Troubleshooting

### Common Issues

**Q: The server won't start**
A: Check that your virtual environment is activated and dependencies are properly installed.

**Q: Cannot access API endpoints**
A: Verify that the server is running normally and the port number (default: 8000) is correct.

**Q: APIs don't appear in Swagger UI**
A: Check that the router is properly included in `src/main.py`.

## Summary

In this tutorial, we used FastAPI-fastkit to:

- ✅ Create a basic FastAPI project
- ✅ Understand project structure
- ✅ Use CRUD API endpoints
- ✅ API documentation and testing
- ✅ Project expansion methods

Now that you've learned the basics of FastAPI, try taking on more complex projects!
