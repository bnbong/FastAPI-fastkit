# 生成的项目

本页介绍 `fastkit init` 创建的每个项目都具备的共同内容：

- 项目提供的 HTTP API；
- 设置；
- 依赖文件；
- 供其他 `fastkit` 命令读取的元数据块；
- fastkit 留在代码中的注释。

各个级别把文件放在哪里，请参阅[级别和功能](levels-and-features.md)页面。

## HTTP API {#http-api}

`layered`、`domain` 和 `production` 级别提供相同的示例 API，`fastkit addroute` 添加的每个资源也遵循同样的规则。以下是 `domain` 项目的路由：

| 方法和路径 | 成功 | 错误 |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200，返回一页条目 | 422 |
| `POST /api/v1/items` | 201，带有 `Location` 头 | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404、422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404、422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404、422 |
| `DELETE /api/v1/items/{item_id}` | 204，响应体为空 | 404、422 |

这张表背后的规则如下：

- 业务路由位于 `API_V1_PREFIX` 设置项指定的前缀之下，默认为 `/api/v1`。路径末尾不带斜杠。
- `GET /health` 位于根路径，无需认证即可响应，也不会访问数据库。
- 使用数据库或 Redis 缓存时，会在根路径添加 `GET /ready`。它返回 200 `{"status": "ok"}`；如果某项检查失败或耗时超过 2 秒，则返回 503 `{"status": "unavailable"}`。
- 列表端点接受 `limit`（1 到 100，默认 20）和 `offset`（0 或更大）参数，并返回 `{"items": [...], "total": 0, "limit": 20, "offset": 0}`。超出范围的值会得到 422 响应，而不会被自动限制到范围之内。
- `POST` 返回 201，并带有一个 `Location` 头，其中包含新条目的完整 URL。
- `PUT` 替换整个条目，接受与 `POST` 相同的请求体。`PATCH` 只修改你发送的字段。
- `DELETE` 返回 204，响应体为空。
- 条目不存在时返回 404 和 `{"detail": "Item not found"}`。每个 401 响应都带有 `WWW-Authenticate` 头。
- 请求体和响应体使用的 schema 是 `ItemCreate`（`POST`、`PUT`）、`ItemUpdate`（`PATCH`）和 `ItemRead`（响应）。列表响应为 `Page[ItemRead]`。

条目的字段因级别而异。`layered` 的条目包含 `name`、`description`、`price` 和 `category`；`domain` 和 `production` 的条目包含 `name`、`price` 和 `in_stock`。

`production` 还增加了：

- `POST /api/v1/auth/register`；
- `POST /api/v1/auth/token`（表单编码）；
- `GET /api/v1/users/me`；
- `GET /api/v1/users/{user_id}`。

有两个级别的规模更小。`hello` 在一个 `main.py` 中提供 `GET /`、`POST /items`（返回 201，不带 `Location` 头）和 `GET /items/{item_id}`（条目不存在时返回 404），没有前缀，也没有 `/health`。`single-file` 在你添加路由之前只提供 `GET /` 和 `GET /health`。

## 设置

除 `hello` 外，每个级别都有一个基于 pydantic-settings 的设置模块：

- `single-file` 中是 `src/main.py` 或 `src/core/config.py`；
- `layered` 中是 `src/core/config.py`；
- `domain` 和 `production` 中是 `src/app/core/config.py`。

它先读取环境变量，再读取 `.env`。

- `.env.example` 是可以共享的副本，其中使用占位值，每项设置都附有注释。
- `.env` 由 fastkit 根据 `.env.example` 创建，其中带有唯一的 `SECRET_KEY`。`.gitignore` 会把 `.env` 和 `.env.*` 排除在 git 之外，但允许提交 `.env.example`。
- `ENVIRONMENT` 的取值为 `development`、`staging` 或 `production`（默认为 `development`）。
- 当 `ENVIRONMENT=staging` 或 `production` 时，如果 `SECRET_KEY` 没有显式设置、使用的是 `changethis` 这类公开的示例值，或者长度不足 32 字节，应用会拒绝启动。在 `development` 中，示例值只会触发一条警告。
- `BACKEND_CORS_ORIGINS` 列出允许调用 API 的浏览器来源，可以用逗号分隔，也可以写成 JSON 列表。没有设置来源时不会安装 CORS 中间件；设置为 `*` 时会关闭凭据。

下面是在 `domain` 项目中因密钥过短而拒绝启动的情况：

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## 依赖文件

每个项目都以两种形式记录依赖，因此可以配合任何包管理器使用：

- `pyproject.toml`：`[project].dependencies` 存放运行时包，`dev` 依赖组（`[dependency-groups]`）存放测试和 lint 工具。在 `layered`、`domain` 和 `production` 级别，这些工具还会同时列在 `[project.optional-dependencies] dev` 下。
- `requirements.txt` 只包含运行时包，`Dockerfile` 安装的就是这个文件。`requirements-dev.txt` 以 `-r requirements.txt` 开头，再加上这些工具。

`uv sync`、`pdm install` 和 `poetry install` 读取 `pyproject.toml`；使用 pip 时，请运行 `pip install -r requirements-dev.txt`。项目的 `README.md` 列出了你所选包管理器对应的命令。

## 测试和工具设置

所有工具设置都在 `pyproject.toml` 中，没有 `pytest.ini` 或 `setup.cfg`。每个级别都用 `[tool.pytest.ini_options]` 配置 pytest。

从 `single-file` 开始：

- `[tool.coverage.run]` 和 `[tool.coverage.report]` 让 `pytest --cov` 测量 `src/` 中的代码，并列出测试从未执行过的行；
- `[tool.black]`、`[tool.isort]`、`[tool.mypy]` 和 `[tool.ruff]` 用于配置 lint 工具。

以 `layered` 项目为例：

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

使用 SQL 数据库时，`[tool.coverage.run]` 还会设置 `concurrency = ["greenlet", "thread"]`，这样 coverage 也能统计到 await 查询之后执行的代码行。

## `[tool.fastapi-fastkit]` 块 {#the-fastapi-fastkit-block}

`pyproject.toml` 的末尾有一个块，记录了项目是如何创建的。下面这个块来自一个 `production` 项目：

```toml title="pyproject.toml"
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT", "testing:Coverage", "migrations:Alembic", "logging:structured", "tooling:ruff", "tooling:github-actions", "deployment:Docker", "deployment:docker-compose"]
```

| 键 | 含义 |
| --- | --- |
| `managed` | 将该文件夹标记为 fastkit 项目。`fastkit addroute`、`fastkit doctor` 和 `fastkit deleteproject` 会查找这个键。 |
| `version` | 创建该项目的 fastkit 版本。 |
| `template` | 项目作为起点的模板。 |
| `preset` | 该级别的预设；`hello` 中没有这个键。 |
| `package_manager` | 项目配置时针对的包管理器；缺少 `.venv` 时，`fastkit runserver` 会在它打印的命令中使用这个值。 |
| `app_module` | `fastkit runserver` 运行的应用（`hello` 中为 `main:app`，`single-file` 和 `layered` 中为 `src.main:app`）。 |
| `features` | 以 `axis:option` 形式记录的所选选项；没有选择任何功能时为空。 |

此外，`[project]` 中的 `description` 以 `[FastAPI-fastkit templated]` 开头。

编辑 `pyproject.toml` 时请保留这个块：没有它，`fastkit doctor` 就需要加上 `--force`，并且会跳过依赖该块的检查项。

## README.md 中的后续步骤

每个生成的 `README.md` 都包含 `fastkit init` 最后打印的“Next steps”（后续步骤），这些步骤是为全新检出的项目编写的：

- 没有 `cd`；
- 包含一个创建环境的步骤；
- 用 uvicorn 启动服务器。

“Next steps”位于两个注释行之间：

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

选择了功能时，这个块中还会有一个“Selected features”（已选功能）部分，每个选项对应一个标题（例如 `### Database: PostgreSQL`），下面介绍：

- 该选项添加的内容；
- 它的文件；
- 它的设置；
- 文档链接。

两个注释行之外的文本由你自己管理；fastkit 再次写入 README 时，只会替换两行之间的内容。

## 概念注释

在由级别创建的项目中，模板的代码和功能添加的代码会在每个 FastAPI 概念首次出现的位置用两行注释加以解释：第一行是一句说明，第二行是讲解它的 FastAPI 文档页面地址。

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

示例模板中没有这类注释；介绍示例项目的操作指南页面列出了每个示例模板展示的概念。

一个项目中，每个概念最多只有一条注释，注释中的地址来自 [FastAPI 概念](levels-and-features.md#fastapi-concepts)中的列表。`fastkit addroute` 写入的代码不带概念注释。

## main.py 中的注释行

模板会在 `main.py` 以及汇集各资源路由器的路由器模块（`layered` 中为 `src/api/api.py`，`domain` 和 `production` 中为 `src/app/api/router.py`）中各标记两个位置：

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

`fastkit init` 会在这两行处添加所选功能的导入语句和路由器注册代码，`fastkit addroute` 则在这里添加新资源的导入语句和路由器注册代码。

编辑这些文件时，请保留这两行。

在 `single-file` 项目中，`src/main.py` 还用 `# fastkit:settings-start` 和 `# fastkit:settings-end` 包围设置部分；当生成的模块需要用到设置时，fastkit 会把这部分移到 `src/core/config.py`。
