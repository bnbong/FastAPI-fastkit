# Getting Started

A comprehensive, step-by-step tutorial for getting started with FastAPI-fastkit. This guide will take you from installation to running your first API in about 15 minutes.

## Prerequisites

Before we begin, make sure you have:

- **Python 3.12 or higher** installed on your system
- **Basic knowledge of Python** (variables, functions, classes)
- **Terminal/Command line** access
- **Text editor or IDE** (VS Code, PyCharm, etc.)

## Step 1: Installation

First, let's install FastAPI-fastkit. We recommend using a virtual environment to keep your projects isolated.

### Option A: Using pip (Traditional)

<div class="termy">

```console
$ pip install fastapi-fastkit
---> 100%
Successfully installed fastapi-fastkit
```

</div>

### Option B: Using UV (Recommended - Faster)

UV is a fast Python package manager. If you don't have UV installed:

<div class="termy">

```console
# Install UV first
$ curl -LsSf https://astral.sh/uv/install.sh | sh

# Then install FastAPI-fastkit
$ uv pip install fastapi-fastkit
---> 100%
Successfully installed fastapi-fastkit
```

</div>

### Option C: Using a Virtual Environment

<div class="termy">

```console
$ python -m venv fastapi-env
$ source fastapi-env/bin/activate  # On Windows: fastapi-env\Scripts\activate
$ pip install fastapi-fastkit
```

</div>

### Verify Installation

Check that FastAPI-fastkit is installed correctly:

<div class="termy">

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

</div>

## Step 2: Create Your First Project

Now let's create your first FastAPI project using the `init` command. The level comes from `--level`; it then asks for a project name and a database:

<div class="termy">

```console
$ fastkit init --level layered

⚡ Create a FastAPI project

Project name: my-first-api

🗄️  Database Selection
Choose your database backend

                                Database Options
┏━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name       ┃ Description                                            ┃
┡━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ PostgreSQL │ PostgreSQL through async SQLAlchemy (asyncpg)          │
│ 2      │ MySQL      │ MySQL through async SQLAlchemy (aiomysql)              │
│ 3      │ MongoDB    │ MongoDB through PyMongo's async client                 │
│ 4      │ Redis      │ Redis as a key-value store (redis-py asyncio client)   │
│ 5      │ SQLite     │ SQLite file through async SQLAlchemy (aiosqlite), no   │
│        │            │ server needed                                          │
│ 6      │ None       │ No database                                            │
└────────┴────────────┴────────────────────────────────────────────────────────┘

Select database [6]:

Customise features? [y/N]:

                                Project summary
┌─────────────────┬────────────────────────────────────────────────────────────┐
│ Project name    │ my-first-api                                               │
│ Level           │ layered: Separate layers: routes, CRUD, schemas, core      │
│                 │ config.                                                    │
│ Template        │ fastapi-default                                            │
│ Database        │ None                                                       │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ Jane Doe <jane@example.com> (from git config)              │
│ Package manager │ uv                                                         │
│ Location        │ /home/jane/work/my-first-api                               │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
Creating virtual environment with UV...
Installing dependencies with UV...

---> 100%

╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ Created .env from .env.example with a unique SECRET_KEY (git-ignored; │
│ share .env.example instead)                                              │
╰──────────────────────────────────────────────────────────────────────────╯
╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ FastAPI project 'my-first-api' from 'fastapi-default' has been        │
│ created and saved to /home/jane/work!                                    │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd my-first-api                                                         │
│ 2. Review .env: fastkit wrote it from .env.example with a unique SECRET_KEY. │
│ 3. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 4. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 5. Add a resource with its route, schemas, data layer and tests.             │
│      fastkit addroute orders                                                 │
│ 6. Read `src/main.py`, then `src/api/routes/items.py`, `src/crud/items.py`   │
│    and `src/schemas/items.py`.                                               │
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level domain                                             │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

</div>

!!! note "Levels"
    We chose the `layered` level with no database to keep things simple. `hello` is one `main.py` for your very first app, and `domain` and `production` add structure and more built-in features. To add a database, pick one at the database question or pass `--database`.

## Step 3: Navigate to Your Project

Move into your newly created project directory:

<div class="termy">

```console
$ cd my-first-api
$ ls -la
total 32
drwxr-xr-x  8 user user  256 Dec  7 10:30 .
drwxr-xr-x  3 user user   96 Dec  7 10:30 ..
drwxr-xr-x  5 user user  160 Dec  7 10:30 .venv
-rw-r--r--  1 user user  156 Dec  7 10:30 README.md
-rw-r--r--  1 user user  243 Dec  7 10:30 requirements.txt
-rw-r--r--  1 user user 1245 Dec  7 10:30 pyproject.toml
drwxr-xr-x  8 user user  256 Dec  7 10:30 src
drwxr-xr-x  3 user user   96 Dec  7 10:30 tests
```

</div>

## Step 4: Activate Virtual Environment

Your project comes with a pre-configured virtual environment. Let's activate it:

<div class="termy">

```console
$ source .venv/bin/activate  # On Windows: .venv\Scripts\activate
(my-first-api) $
```

</div>

Notice how your terminal prompt now shows `(my-first-api)` indicating the virtual environment is active.

## Step 5: Start the Development Server

Now comes the exciting part - let's start your FastAPI server:

<div class="termy">

```console
$ fastkit runserver
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [28720] using StatReload
INFO:     Started server process [28722]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

</div>

🎉 **Congratulations!** Your FastAPI server is now running.

## Step 6: Test Your API

Let's test your API in several ways:

### Method 1: Browser

Open your web browser and visit:

- **Health endpoint**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

You should see:
```json
{"status": "ok"}
```

### Method 2: Interactive API Documentation

Visit the automatically generated API documentation:

- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

The Swagger UI is particularly useful - you can:

- See all available endpoints
- Test endpoints directly in your browser
- View request/response schemas
- Download OpenAPI specifications

### Method 3: Command Line

Open a new terminal (keep the server running) and test with curl:

<div class="termy">

```console
$ curl http://127.0.0.1:8000/health
{"status":"ok"}
```

</div>

## Step 7: Understand Your Project Structure

Let's explore what FastAPI-fastkit generated for you:

<div class="termy">

```console
$ tree src
src/
├── __init__.py
├── main.py                 # FastAPI application entry point
├── api/
│   ├── api.py              # API router collection
│   ├── deps.py
│   └── routes/items.py     # Example items route
├── core/
│   ├── config.py           # Application configuration (reads .env)
│   ├── pagination.py       # Page envelope for list endpoints
│   └── responses.py        # Documented error responses
├── crud/items.py           # Data operations for items
├── schemas/items.py        # Pydantic schemas for items
└── mocks/mock_items.json   # Sample data
```

</div>

### Key Files Explained

**`src/main.py`** - The heart of your application:
```python
app = FastAPI(title=settings.PROJECT_NAME)

# fastkit:routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Liveness probe: no authentication and no I/O."""
    return {"status": "ok"}
```

**`src/core/config.py`** - Application settings:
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

## Step 8: Add Your First Custom Route

Let's add a new API route to practice what you've learned:

<div class="termy">

```console
$ fastkit addroute users my-first-api
                       Adding New Route
┌──────────────────┬──────────────────────────────────────────┐
│ Project          │ my-first-api                             │
│ Route Name       │ users                                    │
│ Target Directory │ ~/my-first-api                           │
└──────────────────┴──────────────────────────────────────────┘

Do you want to add route 'users' to project 'my-first-api'? [Y/n]: y

✨ Successfully added new route 'users' to project 'my-first-api'
```

</div>

The server will automatically restart and now you have new endpoints:

- `GET /api/v1/users` - List users, one page at a time
- `POST /api/v1/users` - Create a new user (201)
- `GET /api/v1/users/{user_id}` - Get a specific user
- `PUT`, `PATCH` and `DELETE` on `/api/v1/users/{user_id}`

### Test Your New Route

<div class="termy">

```console
$ curl -X POST "http://127.0.0.1:8000/api/v1/users" \
     -H "Content-Type: application/json" \
     -d '{"name": "John Doe", "description": "Software Developer"}'
{
  "id": 1,
  "name": "John Doe",
  "description": "Software Developer"
}

$ curl http://127.0.0.1:8000/api/v1/users
{
  "items": [
    {
      "id": 1,
      "name": "John Doe",
      "description": "Software Developer"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

</div>

## Step 9: Explore and Modify the Code

Now let's make a small modification to understand how the code works.

### Add a Root Endpoint

Open `src/main.py` in your text editor and add a root endpoint below the health check:

```python
@app.get("/")
async def read_root() -> dict[str, str]:
    return {"message": "Welcome to my first FastAPI application!"}
```

Save the file. Thanks to auto-reload, your server automatically restarts.

### Test the Change

<div class="termy">

```console
$ curl http://127.0.0.1:8000
{"message":"Welcome to my first FastAPI application!"}
```

</div>

### Add a New Endpoint

Let's add a simple endpoint to `src/main.py`:

```python
@app.get("/hello/{name}")
def say_hello(name: str):
    return {"message": f"Hello, {name}!"}
```

### Test the New Endpoint

<div class="termy">

```console
$ curl http://127.0.0.1:8000/hello/World
{"message":"Hello, World!"}

$ curl http://127.0.0.1:8000/hello/FastAPI
{"message":"Hello, FastAPI!"}
```

</div>

## Step 10: Run Tests

Your project comes with pre-configured tests. Let's run them:

<div class="termy">

```console
$ python -m pytest -q
...                                                                  [100%]
... passed in 0.62s
```

</div>

## Understanding Core Concepts

### 1. FastAPI Application Structure

FastAPI-fastkit follows a **modular architecture**:

- **`main.py`**: Application entry point and global endpoints
- **`api/`**: API route organization
- **`core/`**: Application configuration and settings
- **`crud/`**: Business logic and data operations
- **`schemas/`**: Data validation and serialization
- **`tests/`**: Automated testing

### 2. Dependency Management

Your project uses modern Python dependency management:

- **Virtual environment**: Isolated Python environment
- **requirements.txt**: Lists all dependencies
- **Automatic installation**: Dependencies installed during project creation

### 3. Development Server

FastAPI-fastkit uses **Uvicorn** as the ASGI server:

- **Auto-reload**: Automatically restarts when code changes
- **Fast startup**: Quick development iteration
- **Production-ready**: Same server used in production

### 4. API Documentation

FastAPI automatically generates:

- **OpenAPI specification**: Industry-standard API documentation
- **Swagger UI**: Interactive testing interface
- **ReDoc**: Alternative documentation view

## Next Steps

Congratulations! You've successfully:

✅ Installed FastAPI-fastkit
✅ Created your first project
✅ Started the development server
✅ Tested your API endpoints
✅ Added a new route
✅ Modified existing code
✅ Run tests

### Continue Learning

1. **[Your First Project](first-project.md)**: Build a complete blog API with advanced features
2. **[Adding Routes](../user-guide/adding-routes.md)**: Learn to create complex API endpoints
3. **[Using Templates](../user-guide/using-templates.md)**: Explore pre-built project templates

### Experiment More

Try these challenges:

1. **Add validation**: Modify schemas to add data validation rules
2. **Custom responses**: Change response formats in routes
3. **Environment variables**: Use `.env` files for configuration
4. **Add middleware**: Implement CORS or authentication
5. **Database integration**: Create a project with a database, for example `fastkit init --level layered --database SQLite`

### Common Issues and Solutions

**Server won't start:**

- Check you're in the project directory
- Ensure virtual environment is activated
- Verify no syntax errors in your code

**Import errors:**

- Make sure all `__init__.py` files exist
- Check your import paths are correct
- Verify you're using the virtual environment

**Port already in use:**
```console
$ fastkit runserver --port 8080
```

## Best Practices You've Learned

1. **Virtual Environments**: Always use isolated environments
2. **Project Structure**: Follow organized, modular architecture
3. **Auto-reload**: Use development server for fast iteration
4. **API Documentation**: Leverage automatic documentation generation
5. **Testing**: Run tests regularly during development

!!! tip "Development Tips"
    - Keep the development server running while coding
    - Use the interactive docs (`/docs`) to test your APIs
    - Check the terminal for helpful error messages
    - Commit your code to version control regularly

You're now ready to build amazing APIs with FastAPI-fastkit! 🚀
