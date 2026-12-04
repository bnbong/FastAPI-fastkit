# --------------------------------------------------------------------------
# Test cases for the web generator page files: the locale pages, the page
# strings, the JavaScript modules, the stylesheet and the mkdocs.yml entries.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Set

import pytest

from fastapi_fastkit.generation import browser

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
JS = DOCS / "js"
STRINGS = JS / "web-generator-strings"
CSS = DOCS / "css" / "web-generator.css"
LOCALES = ("en", "ko", "ja", "zh", "es", "fr", "de")
JS_FILES = (
    JS / "web-generator.mjs",
    JS / "web-generator-worker.mjs",
    JS / "web-generator-core.mjs",
)

MOUNT_LINE = '<div id="fastkit-generator" class="fkg" data-fkg-schema="1">'
SCRIPT_LINE = '<script type="module" src="../../js/web-generator.mjs"></script>'
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _pages() -> List[Path]:
    return [
        DOCS / lang / "start" / "web-generator.md"
        for lang in LOCALES
        if (DOCS / lang / "start" / "web-generator.md").is_file()
    ]


def _strings(path: Path) -> Dict[str, str]:
    data = json.loads(_read(path))
    assert isinstance(data, dict)
    return data


def _string_files() -> List[Path]:
    return sorted(STRINGS.glob("*.json"))


def _strip_js_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return re.sub(r"(^|[^:\"'\\])//[^\n]*", r"\1", source)


# ------------------------------------------------------------------
# Locale pages
# ------------------------------------------------------------------


def test_english_page_exists() -> None:
    assert (DOCS / "en" / "start" / "web-generator.md").is_file()


@pytest.mark.parametrize("page", _pages(), ids=lambda p: p.parts[-3])
def test_page_has_mount_noscript_and_module_script(page: Path) -> None:
    text = _read(page)
    lines = text.splitlines()
    assert text.startswith("---\nhide:\n  - toc\n---\n")
    assert lines.count(MOUNT_LINE) == 1
    assert lines.count(SCRIPT_LINE) == 1
    start = lines.index(MOUNT_LINE)
    end = lines.index("</div>", start)
    block = lines[start : end + 1]
    # A blank line would end the raw HTML block in Markdown.
    assert all(line.strip() for line in block)
    inner = "\n".join(block)
    assert inner.count("<noscript>") == 1 and inner.count("</noscript>") == 1
    assert '<a href="../installation/">' in inner
    assert re.search(r'<p class="fkg-static">[^<]+</p>', inner)
    # Shown by the script when even its strings cannot be loaded; must stay
    # hidden until then and needs no strings file.
    failed = re.findall(r'<p class="fkg-static-failed" hidden>(.+?)</p>', inner)
    if page.parts[-3] == "en" or failed:
        assert len(failed) == 1
        assert "<code>fastkit init</code>" in failed[0]
        assert '<a href="../installation/">' in failed[0]
    assert lines.index(SCRIPT_LINE) == end + 1
    # No inline event handlers.
    assert not re.search(r"\son[a-z]+\s*=", text)


# ------------------------------------------------------------------
# Strings
# ------------------------------------------------------------------


def test_english_strings_are_non_empty_text() -> None:
    english = _strings(STRINGS / "en.json")
    assert english
    for key, value in english.items():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", key), key
        assert isinstance(value, str) and value.strip(), key


@pytest.mark.parametrize("path", _string_files(), ids=lambda p: p.stem)
def test_every_strings_file_has_english_keys_and_placeholders(path: Path) -> None:
    assert path.stem in LOCALES
    english = _strings(STRINGS / "en.json")
    strings = _strings(path)
    assert set(strings) == set(english)
    for key, text in english.items():
        assert isinstance(strings[key], str) and strings[key].strip(), key
        assert set(PLACEHOLDER.findall(strings[key])) == set(
            PLACEHOLDER.findall(text)
        ), key


def test_strings_have_no_markup() -> None:
    for path in _string_files():
        for key, text in _strings(path).items():
            assert "<" not in text and ">" not in text.replace(">=", ""), (path, key)


def test_ui_uses_exactly_the_english_keys() -> None:
    english: Set[str] = set(_strings(STRINGS / "en.json"))
    source = _strip_js_comments(_read(JS / "web-generator.mjs"))
    called = set(re.findall(r"\bt\(\s*\"([a-z0-9_]+)\"", source))
    assert called, "no t() calls found"
    assert called <= english, sorted(called - english)
    literals = set(re.findall(r"\"([a-z][a-z0-9_]*)\"", source))
    unused = english - literals
    assert not unused, sorted(unused)


# ------------------------------------------------------------------
# JavaScript modules
# ------------------------------------------------------------------


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: p.name)
def test_js_requests_stay_on_the_docs_site(path: Path) -> None:
    source = _read(path)
    assert not re.search(r"https?://", source), "absolute URL in " + path.name
    assert not re.search(r"[\"'`]//", source), "protocol-relative URL in " + path.name
    code = _strip_js_comments(source)
    for match in re.finditer(r"\bimport\(\s*([^)]*)\)", code):
        argument = match.group(1).strip()
        assert argument.startswith(("assetsURL", '"node:')), argument
    for match in re.finditer(r"\bnew Worker\(\s*([^;]*)", code):
        assert match.group(1).startswith(
            'new URL("./'
        ) and "import.meta.url" in match.group(1)
    for match in re.finditer(r"\bfetch\(\s*([^,)]*)", code):
        # fetch() only receives URLs built by the module (assetsURL,
        # import.meta.url); never a literal.
        assert re.fullmatch(r"[A-Za-z_]\w*", match.group(1).strip()), match.group(1)
    for match in re.finditer(r"\bnew URL\(\s*([^)]*)\)", code):
        argument = match.group(1)
        assert re.match(r"\"(\./|\.\./|assets/|en\.json)|[A-Za-z_]", argument), argument


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: p.name)
def test_js_never_injects_html(path: Path) -> None:
    code = _strip_js_comments(_read(path))
    for pattern in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
    ):
        assert pattern not in code, pattern
    assert not re.search(r"setAttribute\(\s*\"on", code)


def test_core_module_has_no_dom_access() -> None:
    code = _strip_js_comments(_read(JS / "web-generator-core.mjs"))
    for name in ("document", "window", "self", "localStorage", "navigator"):
        assert not re.search(r"\b%s\b" % name, code), name
    for export in (
        "startGenerator",
        "GeneratorError",
        "makeSecret",
        "sha256Hex",
        "MANIFEST_SCHEMA",
        "splitExtraPackages",
    ):
        assert re.search(
            r"export (async function|function|class|const) %s\b" % export, code
        ), export


def test_worker_uses_the_core() -> None:
    code = _read(JS / "web-generator-worker.mjs")
    assert 'from "./web-generator-core.mjs"' in code


# ------------------------------------------------------------------
# Stylesheet
# ------------------------------------------------------------------


def test_stylesheet_is_scoped_and_themed() -> None:
    css = re.sub(r"/\*.*?\*/", "", _read(CSS), flags=re.S)
    # Drop keyframe bodies; their "selectors" are percentages.
    css = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
    preludes = re.findall(r"([^{}]+)\{", css)
    assert preludes
    for prelude in preludes:
        prelude = prelude.strip()
        if prelude.startswith("@"):
            continue
        for selector in prelude.split(","):
            assert ".fkg" in selector, selector
    assert "prefers-reduced-motion" in css
    assert '[data-md-color-scheme="slate"] .fkg' in css
    # Colours come from Material's variables, except the error colour pair.
    colours = re.findall(r"#[0-9a-fA-F]{3,8}\b", css)
    assert len(colours) <= 2, colours


# ------------------------------------------------------------------
# mkdocs.yml
# ------------------------------------------------------------------


def _mkdocs() -> str:
    return _read(ROOT / "mkdocs.yml")


def test_nav_lists_the_page_in_the_start_section() -> None:
    lines = [line.rstrip() for line in _mkdocs().splitlines()]
    home = lines.index("  - Home: index.md")
    assert lines[home + 1] == "  - Start:"
    section = []
    for line in lines[home + 2 :]:
        if not line.startswith("    "):
            break
        section.append(line)
    assert "    - Web Generator: start/web-generator.md" in section


def test_stylesheet_is_in_extra_css_and_script_is_not_global() -> None:
    text = _mkdocs()
    extra_css = text.split("extra_css:", 1)[1].split("extra_javascript:", 1)[0]
    assert "  - css/web-generator.css" in [
        line.rstrip() for line in extra_css.splitlines()
    ]
    extra_js = (
        text.split("extra_javascript:", 1)[1] if "extra_javascript:" in text else ""
    )
    assert "web-generator" not in extra_js


def test_every_locale_translates_the_nav_entry() -> None:
    text = _mkdocs()
    blocks = re.split(r"\n\s*- locale: ", text)[1:]
    found = {}
    for block in blocks:
        locale = block.split(None, 1)[0]
        match = re.search(r"^\s+Web Generator: (.+?)\s*$", block, flags=re.M)
        found[locale] = match.group(1) if match else None
    assert set(found) == set(LOCALES)
    for locale in LOCALES[1:]:
        assert found[locale] and found[locale] != "Web Generator", locale


# ------------------------------------------------------------------
# Asset names shared with scripts/web_generator/build_assets.py
# ------------------------------------------------------------------


def test_notice_link_names_the_file_build_assets_writes() -> None:
    script = _read(ROOT / "scripts" / "web_generator" / "build_assets.py")
    written = set(re.findall(r"\"(NOTICE\.[a-z]+)\"", script))
    assert len(written) == 1, written
    linked = set(
        re.findall(
            r"assetsURL \+ \"(NOTICE\.[a-z]+)\"", _read(JS / "web-generator.mjs")
        )
    )
    assert linked == written


# ------------------------------------------------------------------
# Behaviour pinned in the UI source (review findings)
# ------------------------------------------------------------------


def _method(source: str, name: str) -> str:
    """The body of a class method ``name(...) {`` up to the next method."""
    match = re.search(
        r"\n  (?:async )?%s\([^)]*\) \{\n(.*?)\n  \}\n" % name, source, flags=re.S
    )
    assert match, name
    return match.group(1)


def test_an_edit_invalidates_checks_in_flight() -> None:
    source = _read(JS / "web-generator.mjs")
    assert "this.checkSeq += 1" in _method(source, "scheduleCheck")
    run_check = _method(source, "runCheck")
    # runCheck uses the sequence of the edit that scheduled it and drops a
    # result when the form changed since the request was sent.
    assert "++this.checkSeq" not in run_check
    assert "JSON.stringify(this.formData())" in run_check


def test_generate_builds_only_the_checked_form() -> None:
    source = _read(JS / "web-generator.mjs")
    assert "checkedCurrentForm()" in _method(source, "blockedReason")
    generate = _method(source, "generate")
    assert "const form = this.lastForm;" in generate
    assert 'this.request("build", this.formData())' not in generate


def test_worker_crash_is_not_overwritten_by_late_rejections() -> None:
    source = _read(JS / "web-generator.mjs")
    crashed = _method(source, "workerCrashed")
    assert crashed.index('this.phase = "failed"') < crashed.index("pending.reject")
    assert 'this.phase !== "ready"' in _method(source, "generate")
    assert 'this.phase === "ready"' in _method(source, "runCheck")


def test_windows_toggle_switches_the_command_box() -> None:
    source = _read(JS / "web-generator.mjs")
    show = _method(source, "showCommand")
    assert "command_text_windows" in show and "command_text" in show
    assert "this.commandCode.textContent" in _method(source, "copyCommand")
    assert "this.showCommand()" in _method(source, "setWindows")


def test_core_keeps_the_package_loading_error() -> None:
    code = _read(JS / "web-generator-core.mjs")
    assert "errorCallback() {}" not in code
    assert re.search(r"errorCallback\(message\)", code)


# ------------------------------------------------------------------
# The extra packages field (splitExtraPackages in the core module)
# ------------------------------------------------------------------

#: Field text -> the form's ``extra_packages``. Commas inside [extras] and
#: before a version operator stay in the entry; spaces there are dropped.
EXTRA_PACKAGES = [
    ("orjson, httpx", ["orjson", "httpx"]),
    ("httpx>=0.27,<1", ["httpx>=0.27,<1"]),
    ("httpx>=0.27, <1", ["httpx>=0.27,<1"]),
    ("httpx>=0.27 , <1", ["httpx>=0.27,<1"]),
    ("httpx>=0.27, !=0.27.1", ["httpx>=0.27,!=0.27.1"]),
    ("httpx~=0.27, <1", ["httpx~=0.27,<1"]),
    ("pydantic[email,timezone]", ["pydantic[email,timezone]"]),
    ("pydantic[email, timezone]", ["pydantic[email,timezone]"]),
    (
        "pydantic[email,timezone]>=2,<3, orjson",
        ["pydantic[email,timezone]>=2,<3", "orjson"],
    ),
    ("orjson\nhttpx\r\n  fastapi-users", ["orjson", "httpx", "fastapi-users"]),
    ("orjson httpx", ["orjson", "httpx"]),
    ("", []),
    (" , ,", []),
    (",orjson,, httpx,", ["orjson", "httpx"]),
]
#: Broken input stays in entries the Python check then names.
EXTRA_PACKAGES_INVALID = [
    (",<1", ["<1"]),
]
#: Splitting only: the Python check accepts an unclosed "[" (it reads only
#: the name part), which is not the page's call.
EXTRA_PACKAGES_SPLIT_ONLY = [
    ("pydantic[email, orjson", ["pydantic[email,orjson"]),
]


def test_extra_packages_field_uses_the_core_parser() -> None:
    source = _read(JS / "web-generator.mjs")
    assert 'import { splitExtraPackages } from "./web-generator-core.mjs";' in source
    form_data = _method(source, "formData")
    assert (
        "form.extra_packages = splitExtraPackages(this.fields.extra_packages.value);"
        in form_data
    )
    assert '.split(",")' not in form_data


@pytest.fixture(scope="module")
def split_by_node() -> Dict[str, List[str]]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    script = (
        "import { readFileSync } from 'node:fs';"
        "import { pathToFileURL } from 'node:url';"
        "const [core] = process.argv.slice(1);"
        "const { splitExtraPackages } = await import(pathToFileURL(core).href);"
        "const texts = JSON.parse(readFileSync(0, 'utf8'));"
        "const out = Object.fromEntries(texts.map((t) => [t, splitExtraPackages(t)]));"
        "process.stdout.write(JSON.stringify(out));"
    )
    result = subprocess.run(
        [node, "--input-type=module", "-e", script, str(JS / "web-generator-core.mjs")],
        input=json.dumps(
            [
                text
                for text, _ in EXTRA_PACKAGES
                + EXTRA_PACKAGES_INVALID
                + EXTRA_PACKAGES_SPLIT_ONLY
            ]
        ),
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    "text, expected",
    EXTRA_PACKAGES + EXTRA_PACKAGES_INVALID + EXTRA_PACKAGES_SPLIT_ONLY,
)
def test_split_extra_packages_under_node(
    text: str, expected: List[str], split_by_node: Dict[str, List[str]]
) -> None:
    assert split_by_node[text] == expected


def _extra_packages_form(packages: List[str]) -> Dict[str, object]:
    return {
        "schema": 1,
        "project_name": "extra_app",
        "level": "single-file",
        "customise": True,
        "extra_packages": packages,
    }


@pytest.mark.parametrize(
    "packages", [expected for _, expected in EXTRA_PACKAGES if expected]
)
def test_split_extra_packages_pass_the_python_check(packages: List[str]) -> None:
    check = browser.check_form(_extra_packages_form(packages))
    assert check["ok"], check["problems"]
    assert check["command"].count("--extra-package") == len(packages)
    # The bash command line gives back each entry as one argument.
    shown = shlex.split(check["command_text"])
    assert shown.count("--extra-package") == len(packages)
    for package in packages:
        assert shown[shown.index(package) - 1] == "--extra-package"


@pytest.mark.parametrize("text, packages", EXTRA_PACKAGES_INVALID)
def test_broken_extra_packages_fail_the_python_check(
    text: str, packages: List[str]
) -> None:
    check = browser.check_form(_extra_packages_form(packages))
    assert not check["ok"]
    assert check["problems"] == [
        {
            "field": "extra_packages",
            "code": "package",
            "params": {"package": packages[0]},
        }
    ]


def test_multi_constraint_requirement_is_quoted_for_both_shells() -> None:
    check = browser.check_form(
        _extra_packages_form(["httpx>=0.27,<1", "pydantic[email,timezone]>=2,<3"])
    )
    assert check["ok"], check["problems"]
    bash, powershell = check["command_text"], check["command_text_windows"]
    assert '--extra-package "httpx>=0.27,<1"' in bash
    assert '--extra-package "pydantic[email,timezone]>=2,<3"' in bash
    assert "--extra-package 'httpx>=0.27,<1'" in powershell
    assert "--extra-package 'pydantic[email,timezone]>=2,<3'" in powershell
