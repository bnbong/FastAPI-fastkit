# Quick Start

Create your first FastAPI project with FastAPI-fastkit in under 5 minutes!

!!! tip "Not sure which starter to pick?"
    See [**Which starter should I choose?**](choosing-a-starter.md) for a
    beginner-friendly comparison of the levels (`hello` / `single-file` /
    `layered` / `domain` / `production`) and the bundled templates. The
    short answer: **`fastkit init` and pressing Enter at the level question
    creates the `hello` project, the smallest app to read first.**

## 1. Create Project

Use FastAPI-fastkit's `init` command to create a new project. This quick start uses the `layered` level, which has a route you can extend:

<div class="termy">

```console
$ fastkit init --level layered

⚡ Create a FastAPI project

Project name: my-first-app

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
│ Project name    │ my-first-app                                               │
│ Level           │ layered: Separate layers: routes, CRUD, schemas, core      │
│                 │ config.                                                    │
│ Template        │ fastapi-default                                            │
│ Database        │ None                                                       │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ Jane Doe <jane@example.com> (from git config)              │
│ Package manager │ uv                                                         │
│ Location        │ /home/jane/work/my-first-app                               │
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
│ ✨ FastAPI project 'my-first-app' from 'fastapi-default' has been        │
│ created and saved to /home/jane/work!                                    │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd my-first-app                                                         │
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

## 2. Activate Virtual Environment

Navigate to your project and activate the virtual environment:

<div class="termy">

```console
$ cd my-first-app
$ source .venv/bin/activate  # Linux/macOS
$ .venv\Scripts\activate     # Windows
```

</div>

## 3. Start Development Server

Start the FastAPI development server:

<div class="termy">

```console
$ fastkit runserver
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [28720]
INFO:     Started server process [28722]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

</div>

!!! success "Congratulations!"
    Your FastAPI server is now running! Open your browser to check it out.

## 4. Test Your API

Open your browser and visit these URLs:

### Health Endpoint

Visit [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

`GET /health` returns:

```json
{"status": "ok"}
```

### Interactive API Documentation

Visit [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

This is the automatically generated **Swagger UI** documentation where you can:

- See all your API endpoints
- Test endpoints directly in the browser
- View request/response schemas

### Alternative Documentation

Visit [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

This is the **ReDoc** documentation interface with a different, clean design.

## 5. Add Your First Route

Let's add a new API route to your project:

<div class="termy">

```console
$ fastkit addroute users my-first-app
                       Adding New Route
┌──────────────────┬──────────────────────────────────────────┐
│ Project          │ my-first-app                             │
│ Route Name       │ users                                    │
│ Target Directory │ ~/my-first-app                           │
└──────────────────┴──────────────────────────────────────────┘

Do you want to add route 'users' to project 'my-first-app'? [Y/n]: y

╭──────────────────────── Info ────────────────────────╮
│ ℹ Updated main.py to include the API router          │
╰──────────────────────────────────────────────────────╯
╭─────────────────────── Success ───────────────────────╮
│ ✨ Successfully added new route 'users' to project    │
│ `my-first-app`                                        │
╰───────────────────────────────────────────────────────╯
```

</div>

The server will automatically reload, and now you have new endpoints:

- `GET /api/v1/users` - List users, one page at a time (`limit`, `offset`)
- `POST /api/v1/users` - Create a new user (201)
- `GET /api/v1/users/{user_id}` - Get a specific user
- `PUT /api/v1/users/{user_id}` - Replace a user
- `PATCH /api/v1/users/{user_id}` - Update some fields of a user
- `DELETE /api/v1/users/{user_id}` - Delete a user (204)

## 6. Test the New API

### Using curl

**Get all users:**

<div class="termy">

```console
$ curl http://127.0.0.1:8000/api/v1/users
{"items": [], "total": 0, "limit": 20, "offset": 0}
```

</div>

**Create a new user:**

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
```

</div>

### Using the Interactive Docs

1. Visit [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
2. Expand the **"users"** section
3. Click on **"POST /api/v1/users"**
4. Click **"Try it out"**
5. Fill in the request body:
   ```json
   {
     "name": "Jane Smith",
     "description": "Product Manager"
   }
   ```
6. Click **"Execute"**

## 7. Explore Your Project Structure

Your generated project has a clean, organized structure:

```
my-first-app/
├── .venv/                    # Virtual environment
├── src/
│   ├── main.py              # FastAPI app entry point
│   ├── core/
│   │   ├── config.py        # App configuration (reads .env)
│   │   ├── pagination.py    # Page envelope for list endpoints
│   │   └── responses.py     # Documented error responses
│   ├── api/
│   │   ├── api.py          # API router collection
│   │   └── routes/
│   │       ├── items.py     # Default items route
│   │       └── users.py     # Your new users route
│   ├── crud/
│   │   ├── items.py         # Data operations for items
│   │   └── users.py         # Data operations for users
│   ├── schemas/
│   │   ├── items.py         # Pydantic schemas for items
│   │   └── users.py         # Pydantic schemas for users
│   └── mocks/
│       └── mock_items.json  # Sample data
├── tests/                   # Test files
├── scripts/                 # Utility scripts
├── requirements.txt         # Runtime dependencies
├── requirements-dev.txt     # Test and lint tools
├── pyproject.toml           # Project metadata
└── README.md               # Project documentation
```

## 8. Package Manager Options

FastAPI-fastkit supports multiple Python package managers to suit your preferences:

### Available Package Managers

| Manager | Description | Best For |
|---------|-------------|----------|
| **UV** | Fast Python package manager (default) | Speed and performance |
| **PDM** | Modern Python dependency management | Advanced dependency resolution |
| **Poetry** | Python dependency management and packaging | Poetry-based workflows |
| **PIP** | Standard Python package manager | Traditional Python development |

### Specifying Package Manager

You can specify your preferred package manager in several ways:

#### 1. Guided Selection (Default)

Choose "Customise" in the guided setup and you'll be asked for the package manager. Without it, fastkit uses uv when it is installed, otherwise pip:

<div class="termy">

```console
$ fastkit init
# ... after the level question, answer yes to "Customise ..." ...

📦 Package Manager Selection
Choose your preferred package manager

                        Package Managers
┏━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name   ┃ Description                                ┃
┡━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ pip    │ Standard Python package manager            │
│ 2      │ uv     │ Fast Python package manager                │
│ 3      │ pdm    │ Modern Python dependency management        │
│ 4      │ poetry │ Python dependency management and packaging │
└────────┴────────┴────────────────────────────────────────────┘

Select package manager [2]:
```

</div>

#### 2. Command Line Option

Skip the question by specifying the package manager directly:

<div class="termy">

```console
$ fastkit init --package-manager poetry
$ fastkit init --template fastapi-default --package-manager pdm
```

</div>

### Dependency Files Generated

Each package manager creates its appropriate dependency files:

- **UV/PDM**: `pyproject.toml` (PEP 621 format)
- **Poetry**: `pyproject.toml` (Poetry format)
- **PIP**: `requirements.txt` and `requirements-dev.txt` (test and lint tools)

## 9. What's Next?

Congratulations! You've successfully:

✅ Created your first FastAPI project
✅ Started the development server
✅ Added a new API route
✅ Tested your APIs

### Continue Learning

1. **[Your First Project](../tutorial/first-project.md)**: Build a more complex blog API
2. **[Creating Projects](creating-projects.md)**: Learn about the levels and options
3. **[Adding Routes](adding-routes.md)**: Master the art of API development
4. **[Using Templates](using-templates.md)**: Explore pre-built project templates

### Experiment More

Try these commands to explore more features:

<div class="termy">

```console
# List available templates
$ fastkit list-templates

# Create a project from a template
$ fastkit init --template fastapi-default

# Add more routes (route name first, project dir second)
$ fastkit addroute products my-first-app
$ fastkit addroute orders my-first-app
```

</div>

!!! tip "Development Tips"
    - The server automatically reloads when you change files
    - Always check the interactive docs at `/docs` when adding new features
    - Use the virtual environment to keep dependencies isolated
    - Explore the generated code to understand the project structure
