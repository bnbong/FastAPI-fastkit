# 开发环境搭建

本页介绍如何：

- 搭建 FastAPI-fastkit 仓库的开发环境；
- 运行测试和检查；
- 遵守代码规则；
- 构建包含网页生成器的文档；
- 准备发布。

拉取请求的流程请阅读仓库中的 `CONTRIBUTING.md`。

## 环境要求

- Python 3.12 或更高版本（`requires-python = ">=3.12"`）。
- git。
- CI 工作流使用的 PDM，或者 uv。也可以使用 pip。
- Node.js（CI 使用 22 版），仅在比较网页生成器与命令行的输出时需要。

## 安装

克隆仓库，并以可编辑模式安装 fastkit 及其开发工具：

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

使用 uv 时，运行 `uv sync --extra dev --group test-runtime`。

使用 pip 时：

1. 创建并激活虚拟环境。
2. 运行 `make dev-setup`，它会：
    - 升级 pip；
    - 用 `pip install -e ".[dev]"` 安装 fastkit；
    - 从 `requirements-docs.txt` 安装文档所需的依赖；
    - 运行 `pre-commit install`。
3. 如果要运行运行时测试，再执行 `pip install --group test-runtime`（需要 pip 25.1 或更高版本）。

开发工具在 `pyproject.toml` 和两个锁文件中的版本相同：

- black 26.10.1；
- isort 9.0.1；
- mypy 2.3.1；
- ruff 0.17.6。

pre-commit 钩子也把 black、isort 和 mypy 固定在相同的版本。

拉取最新代码后，用 `pdm sync -G dev --clean`（或 `uv sync --extra dev`）让你的环境与之保持一致。

启动生成的应用的那些测试需要 FastAPI 和另外几个包，这些包由 `test-runtime` 依赖组提供；缺少它们时，这些测试会被跳过。

CI 用 `pdm install -G dev -G test-runtime` 安装该依赖组。在本地，你可以使用：

- `pdm sync -G dev -G test-runtime --clean`；
- `uv sync --extra dev --group test-runtime`；
- `pip install --group test-runtime`（需要 pip 25.1 或更高版本）。

## 运行测试

在仓库根目录运行 `pytest` 即可执行整个测试套件（`testpaths = ["tests"]`）。

标记为 `extended` 的测试是较慢的端到端测试，反复修改代码期间可以先排除它们：

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` 运行 `pytest`；`make test-coverage` 在运行时统计覆盖率（`--cov-fail-under=80`），并生成 `htmlcov/` 和 `coverage.xml`。

Test and Coverage 工作流在 Ubuntu 上用 Python 3.12、3.13 和 3.14 运行测试套件，在 Windows 上用 Python 3.12 和 3.14 运行。另一个作业会把隐式文本编码视为错误来运行测试套件，并在非 UTF-8 的 C locale 下再运行一次。

## 检查

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| 命令 | 作用 |
| --- | --- |
| `make format` | 用 isort 整理导入顺序，并用 black 格式化代码。 |
| `make format-check` | 显示 `make format` 会做哪些修改，但不实际修改文件。 |
| `make lint` | 以检查模式运行 isort 和 black，然后运行 `mypy src`（严格模式）。 |
| `make dev-check` | 依次运行 `make format-check`、`make lint` 和 `make test`。 |
| `make dev-setup` | 用 pip 安装 fastkit 及其开发工具、文档所需的依赖和 pre-commit 钩子。 |
| `make help` | 列出所有目标。 |

pre-commit 钩子运行同样的 isort、black 和 mypy 命令，此外还会检查行尾空白、文件末尾换行、YAML 和 TOML。

## 代码规则

- `src/fastapi_fastkit/` 下的代码（模板除外）通过 `src/fastapi_fastkit/utils/textio.py` 读写文本文件，该模块会设置 UTF-8 编码，并显式地保留或设置换行符。
- 每次调用 `subprocess` 都要传入 `encoding="utf-8", errors="replace"`。
- 平台差异（虚拟环境的 Windows 路径、可执行文件、控制台编码、文件删除）统一通过 `src/fastapi_fastkit/utils/platform.py` 处理。
- 测试必须能在 Windows 上通过：不要写死 `/tmp`，预期路径不要用 `/` 拼接，`chmod` 相关的测试要标记为仅在 POSIX 上运行。要测试 Windows 分支，请 patch `src/fastapi_fastkit/utils/platform.py` 中的判断；绝不要 patch `os.name`。
- 保留每个文件原有的换行符。
- 新代码要附带针对其行为的测试。

### 选项和生成的代码

`fastkit init` 提供的选项、它们的依赖包以及选项之间的规则都来自 `src/fastapi_fastkit/catalog/catalog.toml`。

新选项要加到该文件中对应的功能类别（axis）下，同时加到 `src/fastapi_fastkit/core/settings.py` 中对应的选项列表里；两者不一致时，`tests/test_catalog/test_agreement.py` 会失败。

功能向项目添加的文件是 `src/fastapi_fastkit/fragments/` 下的 Jinja2 模板，绝不是在 Python 中拼接出来的字符串。`src/fastapi_fastkit/fragments/README.md` 说明了目录结构和添加功能的步骤。每个片段都以换行符结尾。

## 文档

本站用 MkDocs 和 Material 构建。先用 `pdm install -G docs` 或 `pip install -r requirements-docs.txt` 安装文档所需的依赖，再按 CI 的方式构建站点：

```console
$ mkdocs build --strict -d site
```

编辑期间，`make serve-docs` 会在 `http://127.0.0.1:8000/` 提供站点；`make build-docs` 构建时不加 `--strict`。

英文页面位于 `docs/en/`；其他语言请参阅[翻译指南](translation-guide.md)。

### 生成块

参考表格和帮助文本位于页面中的两行注释之间，由 catalog 和 CLI 渲染生成：

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

绝不要编辑块内的内容。

修改 catalog、某个命令的帮助文本或 doctor 检查之后，或者添加了一个块（两行注释，中间不留内容）之后，运行以下脚本：

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

第一条命令会重写所有过期的块；`--check` 会列出过期的块，并以状态码 1 退出。加上 `--lang ko` 后，两者都只处理一种语言。

只要还有过期的块，`tests/test_docs` 就会失败。

### 页面规则

`tests/test_docs` 还会检查英文页面：

- `docs/en/` 下的每个页面都在 `mkdocs.yml` 的 `nav` 中，并且 `nav` 中的每个条目都存在。
- 指向 FastAPI 文档的链接使用 catalog 中概念的地址（即生成的 `concepts` 块），或 `tests/test_docs/test_site_structure.py` 中列出的地址。
- 不写拉取请求或 issue 的编号。
- 正文段落最多 50 个单词；更长的段落要拆开，或改写成列表。
- 在所有语言中，每个提示框都有用引号括起的标题（`!!! note "Title"`），并且每个页面最多有四个提示框。

在 ```` ```console ```` 块中，每条命令前都加上 `$ `，并且任何一行都不要以 `# ` 开头：复制按钮会把这样的行当作命令复制。请把注释写在命令后面。

### 移动或删除页面时

把旧路径添加到 `scripts/mkdocs_hooks/redirects.py` 的 `REDIRECTS` 中，值为新地址。每次构建后，该钩子都会在旧地址上为每种语言写入一个页面，把读者引导到新地址。

`tests/test_docs/test_redirects.py` 会检查旧路径不再作为页面存在，并且每个目标都存在。

### 网页生成器页面

`docs/en/start/web-generator.md` 页面用 Pyodide 在浏览器中运行 fastkit。它加载的文件由 `scripts/web_generator/build_assets.py` 根据 fastkit 的 wheel 构建，因此在预览该页面之前要先构建这些文件。

!!! note "Node.js 和虚拟环境"
    进行下文的比较需要 Node.js（CI 使用 22 版），还需要一个可以重新安装 fastkit 的虚拟环境，因为 wheel 会替换掉可编辑安装。

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

然后在本地服务器上打开 `/start/web-generator/`。

第一次构建会把 Pyodide 下载到 `.cache/web-generator`，并用固定的校验和检查每个文件（`--no-cache` 会跳过缓存）。`docs/en/assets/fastkit-generator/` 和 `.cache/web-generator/` 已被 git 忽略，绝不会被提交。

没有这些资源文件时，页面会显示一条消息，说明生成器文件尚未构建。

要确认该页面生成的项目与命令行相同，请把 fixture 文件中的每个用例分别交给在 Node 中运行的页面生成器和已安装 wheel 的 `fastkit` 命令处理：

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

加上 `--only 01-hello,03-layered` 可以只运行部分用例（使用 fixture 中的 id），加上 `--keep DIR` 可以保留两边的输出。

要把从页面下载的某个 zip 与页面上显示的对应命令进行比较，请使用 `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`。

要检查构建好的站点，先运行 `mkdocs build --strict -d site`，再运行 `python scripts/web_generator/check_site.py site`。

每种语言的页面字符串位于 `docs/js/web-generator-strings/<lang>.json`，级别和功能的文本来自 `src/fastapi_fastkit/catalog/i18n/` 中的 catalog 覆盖文件。`tests/test_docs` 会检查每种语言的键和占位符是否一致。

在 CI 中，推送到 `main` 的代码会触发 Web generator 工作流；修改了以下任一内容的拉取请求也会触发它：

- `src/`、`docs/`、`README.md` 或 `CHANGELOG.md`；
- 文档和网页生成器的脚本；
- `pyproject.toml` 或 `mkdocs.yml`。

该工作流会：

- 构建 wheel 和资源文件；
- 把每个用例与命令行的输出进行比较；
- 以严格模式构建文档站点；
- 检查全部七种语言的该页面。

文档部署在用 `mkdocs gh-deploy --strict` 发布之前，会再执行一遍构建和比较。

## 拉取请求

拉取请求的标题以 `CONTRIBUTING.md` 中的某个标签开头：`[FEAT]`、`[FIX]`、`[DOCS]`、`[STYLE]`、`[TEST]`、`[REFACTOR]` 或 `[CHORE]`，例如 `[FIX] Fix virtual environment activation in Windows`。

推送之前运行 `make dev-check`。

修改了模板的拉取请求还会运行[模板指南](template-creation-guide.md#checks)中介绍的模板检查。

## 发布

1. 在 `src/fastapi_fastkit/__init__.py` 中设置 `__version__`；包的版本号从这里读取。
2. 在 `CHANGELOG.md` 中以 `## vX.Y.Z` 标题添加该版本。每个条目写一到两句话，不写拉取请求编号，也不写内部函数名。
3. 发布一个 GitHub release。随后 Distribute 工作流会把发布标签写入 `src/fastapi_fastkit/__init__.py`，用 PDM 构建包并发布到 PyPI。
