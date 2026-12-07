# 模板指南

本页介绍：

- 内置模板的目录结构；
- 如何在 catalog 中注册模板；
- 每个模板都要遵守的约定；
- 对模板运行的检查。

请先按照[开发环境搭建](development-setup.md)搭建好仓库。

## 模板的目录结构

每个模板都是 `src/fastapi_fastkit/fastapi_project_template/` 下的一个文件夹，以模板 id 命名（`fastapi-<purpose>`，例如 `fastapi-auth-jwt`）。

同一目录下的 `modules/` 不是模板：其中存放的是 `fastkit addroute` 写入的文件。

fastkit 复制模板时，以 `-tpl` 结尾的文件会去掉这个后缀：`src/main.py-tpl` 变成 `src/main.py`，`.env.example-tpl` 变成 `.env.example`。

每个 Python 文件都必须以 `.py-tpl` 结尾；只要有一个不带 `-tpl` 后缀的 `.py` 文件，检查就会失败。

生成项目时，会替换复制后文件中的四个占位符：

- `<project_name>`；
- `<author>`；
- `<author_email>`；
- `<description>`。

一个模板至少需要：

- `README.md-tpl`，以及一个创建 `FastAPI` 应用的 `main.py-tpl`，它位于模板根目录、`src/` 或 `src/app/` 中。
- `pyproject.toml-tpl`，并且其 `[project].dependencies` 中包含 `fastapi`。
- `tests/` 文件夹，其中至少有一个 `test_*.py-tpl` 模块。

大多数模板还带有以下文件；可以从 `fastapi-default` 复制过来再加以修改：

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl` 是可选的，只有检查脚本会读取它。例如，`requires_docker: true` 会在模板的 Docker Compose 环境中运行模板的测试，`app_module` 则指定冒烟测试要启动的应用。它永远不会被复制到生成的项目中。

## 在 catalog 中注册模板

在 `src/fastapi_fastkit/catalog/catalog.toml` 中添加一个 `[[templates]]` 条目。条目的顺序就是 `fastkit list-templates` 列出模板的顺序。

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| 键 | 含义 |
| --- | --- |
| `id` | 文件夹名称。条目和文件夹必须一一对应。 |
| `kind` | `level`（通过级别使用）、`example`（通过 `fastkit init --template` 使用）或 `internal`（随包附带但不提供给用户选择）。新的示例项目使用 `example`。 |
| `description` | `README.md-tpl` 的第一个标题，不含 `# `。 |
| `read_first` | “Next steps”列表中“首先阅读”这一步的文本；`level` 和 `example` 必须提供。反引号中的每个路径都必须在模板中存在。 |
| `extend` | “扩展”这一步的文本，可选。 |
| `concepts` | 模板中带有注释的 `[[concepts]]` 条目的 id；没有时省略。 |
| `addroute` | 当“Next steps”列表不应建议运行 `fastkit addroute` 时设为 `false`；默认值为 `true`。 |

catalog 加载器会拒绝未知的键和未知的概念 id。条目与其文件夹或 README 标题不一致时，`tests/test_catalog/test_agreement.py` 会失败。

还要把翻译后的 `description`、`read_first` 和 `extend` 添加到每个 `src/fastapi_fastkit/catalog/i18n/<lang>.toml` 覆盖文件中；在所有语言都补齐之前，覆盖文件的测试会一直失败（参阅[翻译指南](translation-guide.md#catalog-overlays)）。

## 约定

### HTTP API

带有业务路由的模板遵循[生成的项目](../reference/generated-projects.md#http-api)中描述的 API：

- 路由位于 `settings.API_V1_PREFIX` 之下；
- 根路径的 `GET /health` 返回 `{"status": "ok"}`；
- 列表接收 `limit` 和 `offset` 并返回 `Page[XRead]`；
- 创建时返回 201 和 `Location`；
- 删除时返回 204；
- `PUT` 整体替换、`PATCH` 部分更新；
- 找不到时返回 404 `{"detail": "<Resource> not found"}`；
- schema 命名为 `XCreate`、`XUpdate`、`XRead`。

路由器只带有自身资源的前缀（`APIRouter(prefix="/items", tags=["items"])`）。

模板中如果带有 `core/pagination.py-tpl` 和 `core/responses.py-tpl`，它们必须与 `fastapi_project_template/modules/core/` 中的文件完全相同；仓库中的一个测试会比较每一份副本。

### 设置和密钥

- 由一个基于 pydantic-settings 的设置模块读取环境变量和 `.env`。从 `fastapi-default/src/core/config.py-tpl` 复制 `SECRET_KEY` 的检查和公开示例密钥的列表：当 `ENVIRONMENT=staging` 或 `production` 时，如果 `SECRET_KEY` 缺失、属于公开的示例或过短（少于 32 字节），应用会拒绝启动。
- 提供带有占位值的 `.env.example-tpl`，绝不要提供 `.env-tpl`。fastkit 会根据它创建带有唯一 `SECRET_KEY` 的 `.env`。
- `.gitignore-tpl` 忽略 `.env` 和 `.env.*`，并用 `!.env.example` 重新包含示例文件。
- `.gitattributes-tpl` 把 shell 脚本、Docker 相关文件、`Makefile` 和 env 文件的换行符固定为 LF。
- CORS 允许的源只来自 `BACKEND_CORS_ORIGINS`，并且设为 `*` 时会关闭凭据。

### 依赖和工具

- 所有地方都以 Python 3.12 为目标：`requires-python = ">=3.12"`、black 的 `target-version = ["py312"]`、mypy 的 `python_version = "3.12"`，以及作为 Docker 基础镜像的 `python:3.12-slim`。检查脚本会检查前三项。
- 运行时依赖包放在 `[project].dependencies` 和 `requirements.txt-tpl` 中；测试和 lint 工具放在 `dev` 依赖组和 `requirements-dev.txt-tpl` 中，后者以 `-r requirements.txt` 开头。`Dockerfile-tpl` 只安装 `requirements.txt`。如果 `[project].dependencies` 中的某个包没有出现在 `requirements.txt-tpl` 中，检查就会失败。
- 绝不要把 `FastAPI-fastkit` 列为生成的项目的依赖。
- 保留 `managed = true` 的 `[tool.fastapi-fastkit]` 表，以及 `description` 中的 `[FastAPI-fastkit templated]` 前缀；该块的其余内容由 fastkit 在生成时填写。
- 把所有工具的设置都放在 `pyproject.toml-tpl` 中（`[tool.pytest.ini_options]`、`[tool.coverage.*]`、`[tool.black]`、`[tool.isort]`、`[tool.mypy]`、`[tool.ruff]`）；任何模板都不提供 `setup.cfg-tpl` 或 `pytest.ini-tpl`。
- 除 `fastapi-hello` 之外，每个模板都带有与 `fastkit init --feature tooling=ruff` 写入的内容相同的 `[tool.ruff]` 块，生成的项目必须通过 black、isort、`ruff check` 和 `ruff format --check`。
- `fastapi-hello` 之后的各级别模板还会在 `dev` 组中列出 pytest-cov、black、isort、mypy 和 ruff，并带有覆盖率设置，因此在由它们生成的每个项目中都能使用 `pytest --cov`。

### 注释行和 README 标记

- `main.py-tpl` 以及汇总各资源路由器的模块要保留 `# fastkit:imports` 和 `# fastkit:routes` 这两行注释：`fastkit init` 和 `fastkit addroute` 会在这些位置插入代码。
- `README.md-tpl` 中恰好有一行 `<!-- fastkit:next-steps -->`，位于简介之后、下一个 `##` 标题之前，上下各留一个空行。生成项目时，这一行会被替换为“Next steps”列表。

### 概念注释

概念注释在 FastAPI 的某个构造第一次出现在模板中的位置对它进行解释，由紧贴在代码上方的两行组成：

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- 第一行是一句话，并且不提及 fastkit；第二行只有 URL，并且必须是 catalog 中某个 `[[concepts]]` 条目的 URL。两行都不超过 88 列。
- 一个模板中每个概念最多链接一次。`level` 模板中注释的 id 必须与它在 catalog 中的 `concepts` 列表完全一致；`example` 模板中注释的 id 必须包含在它的列表中。
- 该注释块紧贴在代码上方：不能放在 import 块内部，也不能放在装饰器和它所装饰的函数之间。
- `modules/` 下的文件不带概念注释。

`tests/test_templates/test_concept_comments.py` 会检查本节中的每一条规则。

## 检查 {#checks}

### 在本地检查模板

`scripts/inspect-templates.py` 会用模板创建一个真实的项目（不创建虚拟环境），对它依次运行一系列检查，并在第一个失败处停止：

| 步骤 | 检查内容 |
| --- | --- |
| File structure | `tests/`、`README.md-tpl` 和 `pyproject.toml-tpl` 存在。 |
| File extensions | 没有不带 `-tpl` 的 `.py` 文件。 |
| Test suite presence | `tests/` 下至少有一个 `test_*.py-tpl`。 |
| Junk files | 没有 `.DS_Store`、`__pycache__`、`.venv`、`.pyc` 之类的文件。 |
| Dependencies | 声明了 `fastapi`。 |
| Configuration consistency | 固定了 Python 3.12，`[project].dependencies` 中的包在 `requirements.txt-tpl` 中都有列出，并且没有对 `FastAPI-fastkit` 的依赖。 |
| FastAPI implementation | 生成的项目在根目录、`src/` 或 `src/app/` 中有一个 `main.py`，并且它创建了一个 `FastAPI(...)` 应用。 |
| Placeholder substitution | 生成的项目中没有残留任何 `<placeholder>`。 |
| Compile check | 每个 Python 文件都能编译。 |
| Template tests | 创建虚拟环境，安装依赖，然后运行 `scripts/test.sh`；没有该脚本时运行 `pytest tests/ -v`。 |
| Type check | 在生成的项目中，使用模板的 mypy 设置对包括测试在内的代码运行 `mypy .`（仅在指定 `--mypy` 时）。 |
| Smoke test | 用 uvicorn 启动应用；`/docs` 必须返回 200，`/health` 存在时也必须返回 200。 |
| Dependency freshness | 当固定的版本落后于 PyPI 上的最新版本时发出警告（指定 `--offline` 时跳过）。 |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

模板测试需要 `PATH` 中有 uv。不指定 `--output` 时，结果写入 `template_inspection_results.json`。

检查单个模板的示例：

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

使用 `make`：

- `make inspect-templates` 检查所有模板。
- `make inspect-templates-verbose` 会加上 `--verbose`。
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` 只检查你指定的模板。

反复修改期间，`--offline --no-smoke` 可以跳过网络访问和最慢的步骤。

!!! note "--mypy 比项目自身的检查更严格"
    `--mypy` 比生成的项目自身运行的检查更严格：项目的 `scripts/lint.sh` 只检查 `mypy src`，而 `--mypy` 还会对测试进行类型检查。`fastapi-domain-starter` 能通过其他所有步骤，但无法通过 `--mypy`，因为它的测试没有类型注解。

### 仓库测试

`pytest` 同样覆盖模板。`tests/test_templates/` 中的测试会：

- 用每个模板创建项目；
- 对生成的项目运行 linter；
- 把依赖文件与 `pyproject.toml-tpl` 进行比较；
- 检查概念注释和 README 标记。

新的模板文件夹会被其中大多数测试自动发现；但 `tests/test_templates/test_template_requirements_split.py` 按名称列出了每个模板，因此要把你的模板也加到那里。

### CI 中的检查

- 每当拉取请求修改了 `src/fastapi_fastkit/fastapi_project_template/` 下的文件时，Template PR Inspection 工作流都会运行 `scripts/inspect-changed-templates.py --offline`，并把结果作为评论发布到该拉取请求上。
- Weekly Template Inspection 工作流每周三 00:00 UTC 检查所有模板，并包含依赖新鲜度检查；某个模板失败时，它会创建一个 issue。也可以手动启动该工作流，只检查选定的模板。
