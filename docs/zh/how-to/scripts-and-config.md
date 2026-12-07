# 通过脚本和配置文件创建项目

在没有终端的环境中，例如脚本或 CI 作业里，`fastkit init` 会直接运行，不提出任何问题。它还可以把一个项目的选择保存到文件中，之后再根据这个文件创建出同样的项目。

## 没有终端时

没有终端时，`init` 不会询问任何问题。它需要一个项目名称，没有项目名称就拒绝运行：

```console
$ fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

请传入 `--project-name` 和你需要的选项，其余每项选择都使用默认值。通过管道传给标准输入的回答不会被读取。

在终端中，`-y` 的效果相同：它对选项没有回答的每个问题都保留默认值，并且不经询问直接创建项目。

## 保存配置

`--save-config PATH` 把一次运行中的选择写入文件。除了 `--dry-run` 之外，它适用于所有 `init` 运行方式：

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT --no-venv --save-config shop.toml
...
╭──────────────────── Success ─────────────────────╮
│ ✨ Saved project configuration to 'shop.toml'    │
╰──────────────────────────────────────────────────╯
...
$ cat shop.toml
async_tasks = "None"
authentication = "JWT"
author = ""
author_email = ""
caching = "None"
custom_packages = []
database = "SQLite"
deployment = []
description = ""
level = "domain"
logging = "None"
migrations = "None"
monitoring = "None"
package_manager = "uv"
project_name = "shop"
testing = "Coverage"
tooling = []
utilities = []
```

文件格式由扩展名决定：`.json` 和 `.toml` 始终可用，`.yaml` 需要安装 PyYAML 才能使用。`project_name` 是唯一的必填键。一个文件要么指定 `level`，要么指定 `template`。

## 根据配置创建项目

`--config PATH` 根据文件创建项目，不询问任何问题。`--project-name`、`--author`、`--author-email` 和 `--description` 会覆盖文件中的值：

```console
$ fastkit init --config shop.toml --project-name shop2 --no-venv
╭─────────────────────── Info ────────────────────────╮
│ ℹ Loaded project configuration from 'shop.toml'     │
╰─────────────────────────────────────────────────────╯

...
│ Project name    │ shop2                                                      │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage                     │
...
```

## 设置项目版本

配置中可以设置 `version`，取值为符合 PEP 440 的版本号，例如 `1.2.0`（在 YAML 中要加引号）。这样，生成的项目就从这个版本开始，而不是从 `0.1.0` 开始。

下面的 `release.toml` 就是在 `shop.toml` 中加上了 `version = "1.2.0"` 这一行：

```console
$ fastkit init --config release.toml --project-name shop3 --no-venv
...
$ head -4 shop3/pyproject.toml
[project]
name = "shop3"
version = "1.2.0"
description = "[FastAPI-fastkit templated]"
```

无效的值会被报告出来（`Config key 'version' must be a PEP 440 version such as 1.0.0, got 'one'`），并且不会写入任何文件。

## fastkit 1.x 保存的配置 {#configurations-saved-by-fastkit-1x}

fastkit 1.x 写入的文件仍然可以使用。`minimal` 预设（或者没有预设）会创建 `fastapi-single-module` 项目；CORS 和 Pagination 这两个实用工具现在每个项目都已包含，配置中出现它们也会被接受。

例如，对于一个包含 `"architecture_preset": "minimal"` 和 `"utilities": ["CORS", "Pagination"]` 的 1.x 文件 `old.json`：

```console
$ fastkit init --config old.json --no-venv --dry-run
...
│ Template        │ fastapi-single-module                                      │
│ Database        │ None                                                       │
│ Features        │ Utilities: CORS, Pagination                                │
...
```

## 示例：CI 作业

下面的作业只是一个示例，并不是 fastkit 自带的文件。它根据已提交的配置创建项目，并运行项目的测试：

```yaml
name: generate
on: workflow_dispatch
jobs:
  generate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install fastapi-fastkit
      - run: fastkit init --config shop.toml --no-venv
      - run: cd shop && uv sync && uv run pytest
```
