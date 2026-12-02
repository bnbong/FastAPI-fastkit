# Using Templates

FastAPI-fastkit provides pre-built project templates to help you get started quickly with different technology stacks.

## Available Templates

Check the available templates with the `list-templates` command:

<div class="termy">

```console
$ fastkit list-templates
                              Available Templates
┌───────────────────────────┬──────────────────────────────────────────────────┐
│fastapi-hello              │ Smallest FastAPI app: three endpoints, one model,│
│                           │ their tests                                      │
│fastapi-single-module      │ FastAPI Single Module Template                   │
│fastapi-default            │ Simple FastAPI Project                           │
│fastapi-domain-starter     │ FastAPI Domain Starter                           │
│fastapi-custom-response    │ Async Item Management API with Custom Response   │
│                           │ System                                           │
│fastapi-auth-jwt           │ FastAPI JWT Authentication                       │
│fastapi-sqlmodel           │ FastAPI SQLModel                                 │
│fastapi-mcp                │ FastAPI MCP Project                              │
│fastapi-llm-agent          │ FastAPI LLM Agent                                │
└───────────────────────────┴──────────────────────────────────────────────────┘
```

</div>

## Template Descriptions

### 1. `fastapi-hello`

**Smallest FastAPI app**

- One `main.py` with three endpoints: `GET /` (optional `name` query parameter), `POST /items` (stores the item in memory, returns 201), `GET /items/{item_id}` (404 if missing)
- One pydantic model, one test file, no settings module
- The first template to generate when you are new to FastAPI

### 2. `fastapi-default`

**Simple FastAPI Project**

- Basic FastAPI setup with essential features
- Item management with mock data
- Perfect for learning and simple APIs
- Includes basic CRUD operations

**Best for:**

- FastAPI beginners
- Simple web APIs
- Learning and prototyping

### 3. `fastapi-custom-response`

**Async Item Management API with Custom Response System**

- Custom response models and formatting
- Advanced error handling
- Pagination support
- Custom HTTP status codes and responses

**Best for:**

- APIs requiring specific response formats
- Advanced error handling needs
- Custom business logic in responses

## Creating a Project from Template

Use `init --template` to create a project from a template:

<div class="termy">

```console
$ fastkit init --template fastapi-default

⚡ Create a FastAPI project

Project name: my-blog-api

Customise package manager and project details? [y/N]:

Project summary
┌─────────────────┬───────────────────────────────────────────────┐
│ Project name    │ my-blog-api                                   │
│ Template        │ fastapi-default (Simple FastAPI Project)      │
│ Author          │ Jane Doe <jane@example.com> (from git config) │
│ Package manager │ uv                                            │
│ Location        │ /home/jane/work/my-blog-api                   │
│ Environment     │ .venv with dependencies installed             │
└─────────────────┴───────────────────────────────────────────────┘

Create the project? [Y/n]:
```

</div>

The template name is checked first: an unknown name prints the closest matches and points to `fastkit list-templates`. `init --template` asks for the project name and whether to customise the package manager and project details; it does not ask for author, email or description (pass `--author`, `--author-email` and `--description`, or let git config fill them). `fastkit startdemo` is the 1.x name of this command and still works.

## Template Features Comparison

| Feature | Hello | Default | Custom Response |
| --------- | --------- | --------- | --------- |
| **Basic FastAPI** | ✅ | ✅ | ✅ |
| **Mock Data** | ❌ | ✅ | ✅ |
| **Async Support** | Basic | Basic | ✅ |
| **Custom Responses** | ❌ | ❌ | ✅ |
| **Docker** | ❌ | ❌ | ❌ |
| **Database** | None | Mock | Mock |
| **ORM** | ❌ | ❌ | ❌ |
| **Migrations** | ❌ | ❌ | ❌ |
| **Testing** | ✅ | ✅ | ✅ |
| **Best For** | First run | Learning | Custom APIs |

## Template-Specific Setup

### Using `fastapi-sqlmodel`

`fastapi-sqlmodel` works with SQLite, PostgreSQL or MySQL through one `DATABASE_URL`.

### Using `fastapi-custom-response`

This template includes advanced response handling:

1. **Every response uses one envelope** (`timestamp`, `status`, `code`,
   `path`, `message`). A list returns a page in `message`:

```python
@router.get("", summary="List items")
async def list_items(
    request: Request,
    store: ItemStoreDep,
    limit: LimitParam = DEFAULT_LIMIT,
    offset: OffsetParam = 0,
) -> ResponseSchema[Page[ItemRead]]:
    items, total = await store.list_page(offset=offset, limit=limit)
    page = Page[ItemRead](
        items=[ItemRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
    return success_response(request, page)
```

2. **Errors use the same envelope**, including validation errors (422) and
   unhandled exceptions (500, without exception text):

```python
def item_not_found() -> InternalException:
    return InternalException(message="Item not found", error_code=ErrorCode.ITEM_NOT_FOUND)
```

## Template Project Structure

Each template follows a consistent but customized structure:

### `fastapi-default` Structure
```
my-project/
├── src/
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── pagination.py
│   │   └── responses.py
│   ├── api/
│   │   ├── api.py
│   │   ├── deps.py
│   │   └── routes/items.py
│   ├── crud/items.py
│   ├── schemas/items.py
│   └── mocks/mock_items.json
├── tests/
├── scripts/
└── requirements.txt
```

## Customizing Templates

After creating a project from a template, you can customize it:

### 1. Add New Routes

<div class="termy">

```console
$ fastkit addroute posts my-blog-api
$ fastkit addroute users my-blog-api
$ fastkit addroute comments my-blog-api
```

</div>

### 2. Modify Configuration

Edit `src/core/config.py` to match your needs:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    PROJECT_NAME: str = "My Blog API"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"

    # Security settings: staging and production refuse a missing, example or
    # short key
    SECRET_KEY: str = secrets.token_urlsafe(32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

settings = Settings()
```

Keep every setting in this one module; generated code reads its configuration
from it.

### 3. Add Environment Variables

fastkit already created a git-ignored `.env` from the template's
`.env.example` (see [Generated `.env` file](cli-reference.md#generated-env-file)). Add your
own settings to `.env`:

```env
# .env
PROJECT_NAME=My Blog API
VERSION=1.0.0
DEBUG=True

# Database (fastapi-sqlmodel)
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/myblogdb

# Security
SECRET_KEY=<generated by fastkit>
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Template Testing

Each template comes with pre-configured tests:

<div class="termy">

```console
$ cd my-blog-api
$ source .venv/bin/activate
$ python -m pytest

======================== test session starts ========================
tests/test_items.py::test_create_item PASSED
tests/test_items.py::test_read_items PASSED
tests/test_items.py::test_read_item PASSED
tests/test_items.py::test_update_item PASSED
tests/test_items.py::test_delete_item PASSED
======================== 5 passed in 0.23s ========================
```

</div>

## Template Development Workflow

### 1. Choose the Right Template

- **Learning/Simple APIs**: `fastapi-hello`, `fastapi-default`
- **Custom Response Formats**: `fastapi-custom-response`
- **Database Applications**: `fastapi-sqlmodel`
- **One module, no package boundaries**: `fastapi-single-module`

### 2. Create and Setup

<div class="termy">

```console
$ fastkit init --template fastapi-default
# Follow the prompts
$ cd your-project
$ source .venv/bin/activate
```

</div>

### 3. Development

<div class="termy">

```console
# Start development server
$ fastkit runserver

# Run tests
$ python -m pytest

# Add new features
$ fastkit addroute new-resource your-project
```

</div>

### 4. Deployment

For production templates (`fastapi-sqlmodel`):

<div class="termy">

```console
# Build for production
$ docker build -t your-app .
```

</div>

## Best Practices

### 1. Choose Templates Wisely

- Start with simpler templates for learning
- Use database templates for data-driven apps
- Use a template with a `Dockerfile` (`fastapi-sqlmodel`, `fastapi-auth-jwt`, `fastapi-llm-agent`) or select Docker in `init` for production deployments

### 2. Environment Management

- Always use `.env` files for configuration
- Never commit sensitive data to version control: commit `.env.example`,
  not `.env`
- Use different environments for development/production

### 3. Customization Strategy

- Add new routes using `fastkit addroute`
- Modify existing code to fit your business logic
- Keep the project structure organized

### 4. Testing

- Run tests regularly during development
- Add tests for new features you implement
- Use the provided test structure as a guide

## Troubleshooting

### Database Connection Issues (PostgreSQL templates)

If you can't connect to PostgreSQL:

1. **Check Docker is running:**

   <div class="termy">
   ```console
   $ docker ps
   ```
   </div>

2. **Check environment variables:**

   ```env
   DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname
   ```

### Docker Build Failures

If Docker build fails:

1. **Check Dockerfile syntax**
2. **Verify all files are present**
3. **Check Docker daemon is running**

### Missing Dependencies

If you get import errors:

1. **Activate virtual environment:**
   <div class="termy">
   ```console
   $ source .venv/bin/activate
   ```
   </div>

2. **Install dependencies:**
   <div class="termy">
   ```console
   $ pip install -r requirements.txt
   ```
   </div>

## Next Steps

Now that you understand templates:

1. **[Your First Project](../tutorial/first-project.md)**: Build a complete application
2. **[Adding Routes](adding-routes.md)**: Expand your template-based project
3. **[CLI Reference](cli-reference.md)**: Master all available commands

!!! tip "Template Tips"
    - Templates provide excellent starting points, not final solutions
    - Customize templates to match your specific requirements
    - Study template code to learn FastAPI best practices
    - Use version control to track your customizations
