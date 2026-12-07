# 翻译指南

本文档以七种语言发布：英语（`en`）、韩语（`ko`）、日语（`ja`）、中文（`zh`）、西班牙语（`es`）、法语（`fr`）和德语（`de`）。

本页说明：

- 哪些内容需要翻译；
- 哪些内容保留英文；
- 如何翻译生成的表格、catalog 文本和网页生成器页面；
- 测试如何检查译文。

## 英文是源文本

每个页面都先用英文写在 `docs/en/` 中。每种语言在 `docs/<lang>/` 下的相同路径都有对应的同一页面，例如 `docs/en/learn/generate.md` 对应 `docs/ko/learn/generate.md`。

每个页面都要有全部七种语言的版本；添加或修改英文页面时，六种译文要在同一个拉取请求或紧接着的下一个拉取请求中跟进。

如果某种语言缺少某个页面的文件，站点会在该语言的菜单中显示英文页面。请把这种情况视为有待填补的空缺，而不是正常状态。

`CHANGELOG.md` 保持英文。每个 `docs/<lang>/changelog.md` 只包含 `\{!CHANGELOG.md!}`，用来引入英文文件。

## 保留英文的内容

- 命令行打印或询问的所有内容：提问、消息、表格、帮助文本和其他输出。读者会拿页面与自己的终端进行对照。
- 命令、选项、文件名、路径、代码、配置键和包名，无论是否位于代码块中。
- 代码块。每个围栏代码块都与英文完全相同，包括其中的注释和示例输出。
- `cli` 生成块（CLI 参考页面上的 `--help` 文本）和 `doctor-checks` 表格中的检查标题。脚本在每种语言中都以英文渲染它们。
- 图片中的文字。图片是 `docs/img/` 中的共享文件，每种语言都使用同一张图片，因此请直接链接它，不要制作翻译版本的副本。
- 链接目标和标题 id。有些标题以 `{#features}` 这样的 id 结尾，因为其他页面和重定向会链接到它。翻译标题文本，保留 id。示例项目页面上以模板 id 为标题的那些标题（`## fastapi-auth-jwt {#fastapi-auth-jwt}` 等）保持原样。

需要翻译的是它们周围的正文、标题、提示框文本、链接文本以及每张图片的替代文本。相对链接保持原样：所有语言中的路径都相同。

## 生成块

有些表格由 catalog 和 CLI 生成。它们在页面中位于两行注释之间：

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. 从英文页面复制这两行注释，并且绝不要翻译或编辑两行之间的内容。
2. 渲染你所翻译语言的块：

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

catalog 块（`levels`、`features`、`rules`、`package-managers`、`examples`、`concepts`）从页面所属语言的 catalog 覆盖文件中获取文本，覆盖文件见下文。

表格中固定的词语来自 `scripts/docs_blocks.py` 开头的 `HEADINGS` 表：

- 列标题；
- `{when} needs {require}.` 这样的短句；
- 列表的标点和连接方式（`separator`、`join_or`、`join_and`），这样日语等语言就可以去掉其两侧的空格。

已翻译的语言需要一个条目，包含 `en` 的每个键和相同的 `{placeholders}`；没有条目的语言使用英文词语。

`cli` 块和 `doctor-checks` 表格中的检查标题保持英文，因为它们是命令行自身的文本。

## Catalog 覆盖文件 {#catalog-overlays}

以下文本来自 catalog：

- 级别说明；
- 功能的标签和简介；
- 规则消息；
- 概念标题；
- Next steps 的文本。

英文文本位于 `src/fastapi_fastkit/catalog/catalog.toml`。每种语言在 `src/fastapi_fastkit/catalog/i18n/<lang>.toml` 都有一个键相同的覆盖文件：

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

覆盖文件为生成块和网页生成器页面提供文本。

要查看所有需要翻译的键，请打印英文骨架：

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

`tests/test_catalog` 检查的规则：

- 覆盖文件要翻译骨架中的每一条文本，并且不能包含 catalog 中没有的键。
- id、包名和 URL 绝不翻译，反引号中的代码片段与英文完全相同。
- `{services}` 这样的占位符保留，名称不变。
- 只有 `tests/test_catalog/test_overlays.py` 中列出的少数名称（例如 `Hello` 级别的标签）可以与英文相同。

## 网页生成器页面

`docs/<lang>/start/web-generator.md` 是英文页面的副本，其中只翻译以下内容：

- H1 和介绍段落（保留 Pyodide 链接和 `fastkit init ... --no-venv` 代码片段）；
- `<noscript>` 文本，保留 `<code>fastkit init</code>` 和链接的 `href`，并翻译链接文本；
- `fkg-static` 段落的文本；
- 隐藏的 `fkg-static-failed` 段落中的句子和链接文本，保留 `hidden`、class、`<code>fastkit init</code>` 和 `href`。

front matter、`<div id="fastkit-generator" class="fkg" data-fkg-schema="1">` 这一行、每个标签以及 `<script>` 这一行都要逐字节保持不变，并且 `<div>` 内部不能有空行。

页面自身的字符串位于 `docs/js/web-generator-strings/<lang>.json`：这是一个扁平的 `{"key": "text"}` 文件，使用 UTF-8 编码、LF 换行符和两个空格的缩进。每种语言的文件都遵循以下规则：

- 与 `en.json` 拥有完全相同的键，顺序也相同。
- 每条文本都保留英文文本中的 `{placeholder}` 名称（`{name}`、`{package}`、`{max}`、`{count}`、`{filename}`、`{version}`、`{commit}`）。
- 文本中不包含 HTML。

不要翻译：

- `fastkit`、`fastkit init`、`--author`、`--author-email` 和 `git config`；
- `Pyodide`、`MPL-2.0`、`PyPI` 和 `PowerShell`；
- `Ctrl+C` / `⌘C`；
- 示例 `orjson, httpx>=0.28`；
- `(_)` / `(-)`。

`tests/test_docs/test_web_generator_page.py` 会检查键和占位符。

## 导航标签

菜单标签来自 `mkdocs.yml` 中的 `nav`。每种语言都在 `nav_translations` 下列出翻译后的标签：

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

没有列出的标签会保持英文，因此已翻译的语言要列出 `nav` 中的每个栏目和页面标签；`tests/test_docs/test_locale_parity.py` 会检查这一点。

英文 `nav` 新增标签时，要把它添加到每种已翻译的语言中。保持 `mkdocs.yml` 原有的换行符。

## 机器翻译

`scripts/translate.py` 把英文页面发送给 OpenAI API，并把结果写入 `docs/<lang>/` 下的相同路径。其他兼容 OpenAI 的 API 也可以使用：用 `--api-base-url` 传入它的地址。

该脚本需要 `translation` 依赖组（`pdm install -G translation`），以及通过 `--api-key` 或 `TRANSLATION_API_KEY` 提供的 API 密钥。

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG] [--api-provider {openai}]
                    [--api-key API_KEY] [--api-base-url API_BASE_URL]
                    [--model MODEL] [--no-pr] [--files FILES [FILES ...]]
                    [--docs-dir DOCS_DIR] [--max-retries MAX_RETRIES]
                    [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

使用时请注意：

- 不指定 `--files` 时，它会翻译 `docs/en/` 下的每个 `.md` 文件，并覆盖已有的译文。请用 `--files` 传入你要翻译的页面（相对于 `docs/en/` 的路径）。
- 它从不翻译 `start/web-generator.md`（其规则见上文）和 `changelog.md`。
- 代码块、生成块和 front matter 不会发送给 API，并以原样返回，保留文件原有的换行符。之后请运行 `python scripts/docs_blocks.py --lang <lang>`，以你的语言渲染生成块。
- 如果某个页面无法翻译，例如返回结果丢失了代表代码的某一行占位符，脚本会先写入其他页面，然后以状态码 1 退出。
- 不指定 `--no-pr` 时，它会用 `gh` 创建分支、提交、推送并打开拉取请求，然后切换到 `main`。要先在本地审阅文件，请传入 `--no-pr`。
- 每一份机器翻译在合并之前都要由熟练掌握该语言的人审阅。

`make translate LANG=ko MODEL=gpt-4o-mini` 运行同一个脚本。GitHub 上的“Translate Documentation”工作流会运行该脚本，渲染生成块，并打开拉取请求。

## 翻译一种语言

一种语言要么处于待翻译状态，仍保留旧的 1.x 页面，要么已经翻译完成。待翻译的语言列在 `tests/test_docs/docs_support.py` 的 `PENDING_LOCALES` 中。

翻译一种语言的拉取请求要：

1. 把 `docs/en/` 中的每个页面翻译到 `docs/<lang>/` 下的相同路径，包括每张图片的替代文本。
2. 删除 `docs/<lang>/` 中没有对应英文页面的页面。它们的旧地址会重定向到新页面。
3. 在 `scripts/docs_blocks.py` 的 `HEADINGS` 中添加该语言的条目，包含 `en` 的每个键。
4. 用 `python scripts/docs_blocks.py --lang <lang>` 渲染生成块。
5. 把该语言从 `PENDING_LOCALES` 中移除，让下面的检查对它生效。

## 检查译文

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

对于每种不处于待翻译状态的语言，`tests/test_docs/test_locale_parity.py` 会把每个页面与英文页面进行比较，并指出出问题的页面和问题所在：

- 页面与 `docs/en/` 中的页面一一对应，不多也不少，并且 `changelog.md` 与英文文件完全一致；
- 生成块相同且顺序相同，并且按该语言渲染，front matter 也相同；
- 代码块相同，内容完全一致；
- 标题层级相同且顺序相同，标题 id 相同，提示框和选项卡（`!!!`、`???`、`===`）及其类型也相同；
- 页面中的段落数和列表项数相同，表格的行数相同，并且每行的单元格数也相同；
- 图片相同且顺序相同，每张图片都有替代文本，链接目标也相同；
- 每个指向 `#fragment` 的链接都能到达该语言页面中的某个标题；
- 正文已翻译：与英文文本相同的页面无法通过检查，留有四个或更多单词的英文句子（表格之外）也无法通过。

如果某个链接指向的页面既不存在于你的语言中，也不存在于英文中，严格模式的构建就会失败。

请打开所构建的你的语言的页面，检查：

- 菜单标签；
- 生成的表格；
- 网页生成器页面。
