# --------------------------------------------------------------------------
# Concept comments: two-line comments in the template and fragment sources
# that explain a FastAPI construct and link the official docs page of a
# catalog concept. The sources are checked for the comment format; generated
# projects for "each concept at most once" and for carrying the concepts the
# catalog lists for their level and selected options. Also the README marker
# that generation replaces with the next steps.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Set, Tuple

import pytest

from fastapi_fastkit.backend.main import add_new_route
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ChoiceError,
    ProjectChoice,
    ProjectInfo,
    choice_spec,
    generate,
    level_ids,
    seeded_secret_factory,
)

PACKAGE = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT).parent
TEMPLATE_ROOT = PACKAGE / "fastapi_project_template"
FRAGMENT_ROOT = PACKAGE / "fragments"
MODULES = TEMPLATE_ROOT / "modules"

README_MARKER = "<!-- fastkit:next-steps -->"
MAX_COLUMNS = 88

_DOCS_URL = re.compile(r"https://fastapi\.tiangolo\.com/[^\s)>\]\"'`]*")
#: Any link whose host is exactly the FastAPI docs site (http or https).
_DOCS_LINK = re.compile(r"https?://fastapi\.tiangolo\.com(?![\w.-])")
#: A sentence ends inside the comment text: two sentences in one line.
_SECOND_SENTENCE = re.compile(r"[.!?] +[A-Z`]")

PROJECT = ProjectInfo("conceptapp", "bnbong", "bbbong9@gmail.com", "concept test")
CATALOG = load_catalog()
CONCEPT_BY_URL = {concept.url: concept.id for concept in CATALOG.concepts}


# --------------------------------------------------------------------------
# Sources
# --------------------------------------------------------------------------


def _is_python_source(path: Path) -> bool:
    return path.name.endswith((".py", ".py-tpl", ".py.j2"))


def _is_dockerfile(path: Path) -> bool:
    return path.name.lower().startswith("dockerfile")


def _source_files(root: Path, *, skip: Optional[Path] = None) -> List[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and (skip is None or skip not in path.parents)
        and (_is_python_source(path) or _is_dockerfile(path))
    )


def _templates() -> List[Path]:
    return sorted(
        path
        for path in TEMPLATE_ROOT.iterdir()
        if path.is_dir() and path.name not in {"__pycache__", "modules"}
    )


def _checked_sources() -> List[Path]:
    return _source_files(TEMPLATE_ROOT, skip=MODULES) + _source_files(FRAGMENT_ROOT)


def _lines(path: Path) -> List[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _urls(path: Path) -> List[str]:
    return [url for line in _lines(path) for url in _DOCS_URL.findall(line)]


def _relative(path: Path) -> str:
    return path.relative_to(PACKAGE).as_posix()


def _check_block(lines: List[str], index: int) -> List[str]:
    """Problems of the concept comment whose URL line is ``lines[index]``."""
    problems: List[str] = []
    url_line = lines[index]
    indent = url_line[: len(url_line) - len(url_line.lstrip())]
    urls = _DOCS_URL.findall(url_line)
    if len(urls) != 1 or url_line != f"{indent}# {urls[0]}":
        return [f"the URL line must be '# <url>' and nothing else: {url_line!r}"]
    if urls[0] not in CONCEPT_BY_URL:
        problems.append(f"not a catalog concept URL: {urls[0]}")
    if len(url_line) > MAX_COLUMNS:
        problems.append(f"URL line longer than {MAX_COLUMNS} columns")

    text = lines[index - 1] if index > 0 else ""
    if not text.startswith(f"{indent}# ") or text.strip() == "#":
        return problems + [f"no comment sentence right above the URL: {text!r}"]
    sentence = text[len(indent) + 2 :]
    if len(text) > MAX_COLUMNS:
        problems.append(f"sentence longer than {MAX_COLUMNS} columns: {text!r}")
    if _SECOND_SENTENCE.search(sentence) or not sentence[:1].strip():
        problems.append(f"not one sentence: {sentence!r}")
    if "fastkit" in sentence.lower():
        problems.append(f"the sentence names fastkit: {sentence!r}")

    above = lines[index - 2].strip() if index > 1 else ""
    if above.startswith("#"):
        problems.append("the block has more than two lines")
    if above.startswith("@"):
        problems.append("the block sits between a decorator and its function")

    below = lines[index + 1] if index + 1 < len(lines) else ""
    if not below.strip() or below.lstrip().startswith("#"):
        problems.append("the block is not directly followed by code")
    elif below.startswith(("import ", "from ")):
        problems.append("the block sits inside an import block")
    return problems


def _blocks(path: Path) -> Iterator[Tuple[int, List[str]]]:
    lines = _lines(path)
    for index, line in enumerate(lines):
        if _DOCS_URL.search(line):
            yield index + 1, _check_block(lines, index)


def test_sources_carry_concept_comments() -> None:
    """The format test below would pass vacuously on a source tree without them."""
    files = {_relative(p) for p in _checked_sources() if _urls(p)}

    assert "fragments/db/sqlalchemy.py.j2" in files
    assert "fastapi_project_template/fastapi-default/src/main.py-tpl" in files


@pytest.mark.parametrize("path", _checked_sources(), ids=_relative)
def test_concept_comments_follow_the_format(path: Path) -> None:
    problems = [
        f"{_relative(path)}:{line}: {problem}"
        for line, found in _blocks(path)
        for problem in found
    ]

    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("template", _templates(), ids=lambda p: p.name)
def test_a_template_links_each_concept_at_most_once(template: Path) -> None:
    counts = Counter(url for path in _source_files(template) for url in _urls(path))

    assert not [url for url, count in counts.items() if count > 1], counts


@pytest.mark.parametrize("path", _source_files(FRAGMENT_ROOT), ids=_relative)
def test_a_fragment_links_each_concept_at_most_once(path: Path) -> None:
    counts = Counter(_urls(path))

    assert not [url for url, count in counts.items() if count > 1], counts


def test_addroute_modules_carry_no_concept_comment() -> None:
    texts = {
        _relative(path): path.read_text(encoding="utf-8")
        for path in MODULES.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }

    assert texts
    assert not [name for name, text in texts.items() if _DOCS_LINK.search(text)]


def _template_concepts(template: Path) -> Set[str]:
    return {
        CONCEPT_BY_URL.get(url, url)
        for path in _source_files(template)
        for url in _urls(path)
    }


@pytest.mark.parametrize(
    "template", [t for t in CATALOG.templates if t.kind == "level"], ids=lambda t: t.id
)
def test_level_template_carries_exactly_its_catalog_concepts(template: Any) -> None:
    assert _template_concepts(TEMPLATE_ROOT / template.id) == set(template.concepts)


@pytest.mark.parametrize(
    "template", [t for t in CATALOG.templates if t.kind != "level"], ids=lambda t: t.id
)
def test_example_template_concepts_are_in_its_catalog_list(template: Any) -> None:
    assert _template_concepts(TEMPLATE_ROOT / template.id) <= set(template.concepts)


def test_hello_main_starts_with_the_first_steps_concept() -> None:
    urls = _urls(TEMPLATE_ROOT / "fastapi-hello" / "main.py-tpl")

    assert urls[0] == CATALOG.concept("first-steps").url


# --------------------------------------------------------------------------
# READMEs
# --------------------------------------------------------------------------


def _readme(template: str) -> str:
    return (TEMPLATE_ROOT / template / "README.md-tpl").read_text(encoding="utf-8")


@pytest.mark.parametrize("template", _templates(), ids=lambda p: p.name)
def test_readme_has_the_next_steps_marker_after_its_introduction(
    template: Path,
) -> None:
    lines = _readme(template.name).splitlines()

    assert lines.count(README_MARKER) == 1
    index = lines.index(README_MARKER)
    headings = [line for line in lines[:index] if line.startswith("## ")]
    # Only an introduction ("When to choose this starter") comes before it.
    assert headings in ([], ["## When to choose this starter"]), headings
    assert lines[index - 1] == lines[index + 1] == ""
    assert lines[index + 2].startswith("## ")


def test_hello_readme_leaves_the_next_steps_to_generation() -> None:
    readme = _readme("fastapi-hello")

    assert "## Next steps" not in readme
    assert "startdemo" not in readme
    assert not _DOCS_LINK.search(readme)


def test_domain_starter_readme_keeps_the_memory_store_lines() -> None:
    """The SQL-items overlay replaces exactly these lines of the structure tree."""
    from fastapi_fastkit.backend.project_builder.config_generator import (
        MEMORY_TREE_LINES,
    )

    lines = MEMORY_TREE_LINES
    if isinstance(lines, str):
        lines = tuple(lines.splitlines())
    readme = _readme("fastapi-domain-starter").splitlines()

    assert len(lines) == 2
    start = readme.index(lines[0])
    assert tuple(readme[start : start + 2]) == tuple(lines)


def test_domain_starter_readme_points_to_the_database_levels() -> None:
    text = " ".join(_readme("fastapi-domain-starter").split())

    assert (
        "If you need a database, `fastkit init --level domain --database "
        "PostgreSQL` (or MySQL, SQLite) stores the example items in it; "
        "`fastapi-sqlmodel` shows the same with SQLModel."
    ) in text


# --------------------------------------------------------------------------
# Generated projects
# --------------------------------------------------------------------------

_SQL_DATABASES = [
    option.id for option in CATALOG.axis("database").offered if "sql" in option.tags
]

#: Many features at once, so fragments sharing a concept meet.
EVERYTHING: Dict[str, Any] = {
    "authentication": "Session-based",
    "async_tasks": "Celery",
    "caching": "Redis",
    "monitoring": "OpenTelemetry",
    "utilities": ("Rate-Limiting", "WebSocket"),
    "migrations": "Alembic",
    "logging": "structured",
    "tooling": ("ruff", "pre-commit", "github-actions", "devcontainer", "makefile"),
    "deployment": ("Docker", "docker-compose"),
}


def _preset_levels() -> List[str]:
    return [level for level in level_ids() if CATALOG.level(level).preset]


def _layout_levels() -> List[str]:
    """Preset levels without a bundle: one per preset."""
    return [level for level in _preset_levels() if not CATALOG.level(level).bundle]


def _sweep() -> List[Tuple[str, Optional[str], Optional[Mapping[str, Any]]]]:
    cases: List[Tuple[str, Optional[str], Optional[Mapping[str, Any]]]] = [
        (level, None, None) for level in level_ids()
    ]
    for level in _layout_levels():
        for database in CATALOG.axis("database").offered:
            cases.append((level, database.id, None))
        cases.append((level, "PostgreSQL", EVERYTHING))
    for level in _preset_levels():
        bundled = bool(CATALOG.level(level).bundle)
        if bundled:
            for database in CATALOG.axis("database").offered:
                cases.append((level, database.id, None))
        elif level != "domain":
            continue
        # One option at a time: on production (its bundle around it) and on
        # domain (alone, so no other option supplies its concepts).
        for axis in CATALOG.axes:
            if axis.id == "database":
                continue
            for option in axis.offered:
                value: Any = (option.id,) if axis.multi else option.id
                cases.append((level, None, {axis.id: value}))
    return [case for case in cases if _is_valid(*case)]


def _is_valid(
    level: str, database: Optional[str], features: Optional[Mapping[str, Any]]
) -> bool:
    """False for a combination the catalog rules refuse (FastAPI-Users alone)."""
    try:
        choice_spec(ProjectChoice(PROJECT, level, database=database, features=features))
    except ChoiceError:
        return False
    return True


def _case_id(case: Tuple[str, Optional[str], Optional[Mapping[str, Any]]]) -> str:
    level, database, features = case
    parts = [level]
    if database:
        parts.append(database)
    if features is EVERYTHING:
        parts.append("everything")
    elif features:
        parts += [
            f"{k}={v[0] if isinstance(v, tuple) else v}" for k, v in features.items()
        ]
    return "-".join(parts)


def _generate(
    target: Path,
    level: str,
    database: Optional[str] = None,
    features: Optional[Mapping[str, Any]] = None,
) -> Tuple[Path, Optional[Mapping[str, Any]]]:
    choice = ProjectChoice(PROJECT, level=level, database=database, features=features)
    spec = choice_spec(choice)
    project = target / "conceptapp"
    generate(spec, project, secret_factory=seeded_secret_factory("concepts"))
    return project, spec.features


def _project_urls(project: Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    for path in project.rglob("*"):
        if path.is_file() and (path.suffix == ".py" or path.name == "Dockerfile"):
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    counts.update(_DOCS_URL.findall(stripped))
    return counts


def _project_concepts(project: Path) -> Set[str]:
    return {CONCEPT_BY_URL.get(url, url) for url in _project_urls(project)}


def _selected_options(features: Mapping[str, Any]) -> Iterator[Any]:
    for axis in CATALOG.axes:
        value = features.get(axis.id)
        values = value if isinstance(value, tuple) else (value,)
        for option_id in values:
            if option_id is None or option_id == "None":
                continue
            option = axis.option(option_id)
            if not option.none and not option.built_in:
                yield option


@pytest.mark.parametrize("case", _sweep(), ids=_case_id)
def test_generated_project_links_each_concept_once(
    case: Tuple[str, Optional[str], Optional[Mapping[str, Any]]], tmp_path: Path
) -> None:
    level, database, features = case
    project, selection = _generate(tmp_path, level, database, features)

    counts = _project_urls(project)

    assert counts
    assert not {url: n for url, n in counts.items() if n > 1}
    assert set(counts) <= set(CONCEPT_BY_URL), set(counts) - set(CONCEPT_BY_URL)
    if selection is not None:
        found = _project_concepts(project)
        missing = {
            f"{option.id}: {concept}"
            for option in _selected_options(selection)
            for concept in option.concepts
            if concept not in found
        }
        assert not missing, sorted(missing)


@pytest.mark.parametrize("level", level_ids())
def test_untouched_level_project_has_exactly_the_level_concepts(
    level: str, tmp_path: Path
) -> None:
    project, _ = _generate(tmp_path, level)

    assert _project_concepts(project) == set(CATALOG.level(level).concepts)


@pytest.mark.parametrize("level", ["layered", "domain"])
def test_addroute_adds_no_concept_comment(level: str, tmp_path: Path) -> None:
    project, _ = _generate(tmp_path, level)
    before = _project_urls(project)

    add_new_route(str(project), "orders")

    assert (project / "tests" / "test_orders.py").is_file()
    assert _project_urls(project) == before
