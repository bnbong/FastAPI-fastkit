# --------------------------------------------------------------------------
# What to do after generation: the next-steps list and the README sections
# of the selected features, as data.
#
# ``ProjectFacts`` describes a generated project; ``next_steps`` turns it
# into ``Step`` items (for a fresh checkout, or for the state a CLI run left
# behind) and ``feature_sections`` into one ``FeatureSection`` per selected
# feature. All text comes from the catalog (``[guide]``, ``read_first`` /
# ``extend`` on levels and templates, ``guide`` / ``docs`` on options), so a
# translated catalog translates it; commands are built here and never
# translated. The CLI renders the steps as a panel, the pipeline renders
# both as Markdown into README.md (``render_markdown``,
# ``insert_into_readme``), the web page as HTML. Pure Python: runs in the
# browser build.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, Mapping, Optional, Sequence

from fastapi_fastkit.catalog import Catalog, Level, Template, load_catalog
from fastapi_fastkit.generation.spec import FeatureValue

#: The README line (in the templates) that generation replaces with the
#: rendered block.
README_MARKER = "<!-- fastkit:next-steps -->"
#: The lines around the block in a generated README. A later run replaces
#: exactly what lies between them, and nothing outside.
README_BLOCK_START = "<!-- fastkit:next-steps:start -->"
README_BLOCK_END = "<!-- fastkit:next-steps:end -->"

#: The README heading a block is inserted before when there is no marker.
_ORIGIN_HEADING = "Project Origin"

#: The resource name ``fastkit addroute`` is shown with.
EXAMPLE_ROUTE = "orders"

#: Activation of the ``.venv`` a pip project uses.
_ACTIVATE_UNIX = "source .venv/bin/activate"
_ACTIVATE_WINDOWS = ".venv\\Scripts\\activate"

#: ``<project_name>`` in an option's guide text becomes the project name.
_PROJECT_NAME = "<project_name>"

AddrouteLayout = Literal["none", "classic", "domain"]
ItemsApi = Literal["none", "memory", "file"]


def _empty_mapping() -> Mapping[str, tuple[str, ...]]:
    return MappingProxyType({})


@dataclass(frozen=True)
class Command:
    """One shell command, run from the project directory."""

    text: str
    #: Set when Windows needs a different line.
    windows: Optional[str] = None


@dataclass(frozen=True)
class Step:
    """One item of the next-steps list."""

    #: Stable id (``open``, ``install``, ``activate``, ``env``, ``services``,
    #: ``migrate``, ``worker``, ``run``, ``test``, ``extend``, ``read``,
    #: ``next_level``); used by tests and the web page.
    id: str
    #: One sentence; Markdown inline code allowed.
    text: str
    commands: tuple[Command, ...] = ()


@dataclass(frozen=True)
class FeatureSection:
    """The README section of one selected feature."""

    #: ``"axis:option"``: ``"database:PostgreSQL"``, ``"deployment:Docker"``.
    key: str
    #: ``"<axis label>: <option label>"``.
    heading: str
    #: The option's catalog ``guide`` text plus generated sentences.
    text: str
    #: Project-relative POSIX paths of the feature's files, sorted.
    files: tuple[str, ...]
    #: ``.env`` variable names the feature reads.
    settings: tuple[str, ...]
    #: Concept URL (first of the option's concepts) or the option's ``docs``.
    link: str


@dataclass(frozen=True)
class ProjectFacts:
    """What the guide needs to know about a generated project (pure data)."""

    template: str
    level: Optional[str]
    preset: Optional[str]
    #: ``"src.app.main:app"``, ``"main:app"``.
    app_module: str
    #: The manager the files were generated for.
    package_manager: str
    #: Feature selections; ``None`` means template mode (no sections).
    selection: Optional[Mapping[str, FeatureValue]] = None
    has_env_example: bool = False
    has_tests: bool = False
    #: What ``fastkit addroute`` would generate.
    addroute: AddrouteLayout = "none"
    #: The example ``/items`` API stores its items in the SQL database.
    sql_items: bool = False
    #: Where the example ``/items`` API keeps its items otherwise:
    #: ``"memory"`` (domain-starter), ``"file"`` (fastapi-default's JSON
    #: file) or ``"none"`` (no items API).
    items_api: ItemsApi = "none"
    #: The project has Alembic migrations (generated or shipped).
    uses_alembic: bool = False
    #: Servers to start: ``"PostgreSQL"``, ``"MySQL"``, ``"MongoDB"``, ``"Redis"``.
    services: tuple[str, ...] = ()
    #: The generated ``docker-compose.yml`` runs the app with its services
    #: (features mode; a template's own compose file is not that).
    compose: bool = False
    #: ``.env`` sets ``ENVIRONMENT=development``, which the compose
    #: containers read: they run in development mode.
    compose_development: bool = False
    #: ``()`` or the worker command (``("celery", "-A", ...)``).
    worker_command: tuple[str, ...] = ()
    #: ``"axis:option"`` -> the files of that option.
    feature_files: Mapping[str, tuple[str, ...]] = field(default_factory=_empty_mapping)
    #: ``"axis:option"`` -> the ``.env`` variables it reads.
    feature_settings: Mapping[str, tuple[str, ...]] = field(
        default_factory=_empty_mapping
    )
    #: ``"axis:option"`` -> sentences appended to its section (the account
    #: store of an authentication option).
    feature_notes: Mapping[str, tuple[str, ...]] = field(default_factory=_empty_mapping)
    #: single-file with features: the settings moved to ``src/core/config.py``.
    single_file_split: bool = False
    #: Replaces ``<project_name>`` in guide texts.
    project_name: str = ""


@dataclass(frozen=True)
class Environment:
    """The state a CLI run left behind; ``None`` in :func:`next_steps` means a
    fresh checkout."""

    #: Folder to ``cd`` into; ``None`` when generated in place.
    folder: Optional[str]
    venv: Literal["none", "created", "installed"]
    env_file: Literal["written", "kept", "absent"]
    windows: bool


# ------------------------------------------------------------------
# Catalog lookups
# ------------------------------------------------------------------


def _level(catalog: Catalog, facts: ProjectFacts) -> Optional[Level]:
    if facts.level is None:
        return None
    try:
        return catalog.level(facts.level)
    except KeyError:
        return None


def _template(catalog: Catalog, facts: ProjectFacts) -> Optional[Template]:
    try:
        return catalog.template(facts.template)
    except KeyError:
        return None


def _next_level(catalog: Catalog, level: Level) -> Optional[str]:
    ids = [entry.id for entry in catalog.levels]
    position = ids.index(level.id)
    return ids[position + 1] if position + 1 < len(ids) else None


def _join(names: Sequence[str], guide: Mapping[str, str]) -> str:
    """
    ``("A",)`` -> ``A``; ``("A", "B", "C")`` -> ``A, B and C`` in English,
    with the separator and the last join of the guide's language.
    """
    if len(names) <= 1:
        return "".join(names)
    items = guide["list_separator"].join(names[:-1])
    return guide["list_and"].format(items=items, last=names[-1])


# ------------------------------------------------------------------
# Commands
# ------------------------------------------------------------------


def _run(package_manager: str, command: str) -> Command:
    """``command`` run inside the project's environment."""
    if package_manager in ("uv", "pdm", "poetry"):
        return Command(f"{package_manager} run {command}")
    return Command(command)


def _activate() -> Command:
    return Command(_ACTIVATE_UNIX, windows=_ACTIVATE_WINDOWS)


def _install_commands(package_manager: str, create_venv: bool) -> tuple[Command, ...]:
    if package_manager == "uv":
        return (Command("uv sync"),)
    if package_manager == "pdm":
        return (Command("pdm install"),)
    if package_manager == "poetry":
        return (Command("poetry install"),)
    install = Command("pip install -r requirements-dev.txt")
    if not create_venv:
        return (_activate(), install)
    # ``python3`` is what macOS and most Linux distributions install;
    # Windows installs ``python``.
    return (
        Command("python3 -m venv .venv", windows="python -m venv .venv"),
        _activate(),
        install,
    )


# ------------------------------------------------------------------
# Next steps
# ------------------------------------------------------------------


def _install_step(
    facts: ProjectFacts, environment: Optional[Environment], guide: Mapping[str, str]
) -> Optional[Step]:
    pip = facts.package_manager not in ("uv", "pdm", "poetry")
    if environment is None or environment.venv == "none":
        text = guide["install_pip"] if pip else guide["install"]
        return Step("install", text, _install_commands(facts.package_manager, True))
    if environment.venv == "created":
        return Step(
            "install",
            guide["install_into_venv"],
            _install_commands(facts.package_manager, False),
        )
    if pip:
        return Step("activate", guide["activate"], (_activate(),))
    return None


def _env_step(
    facts: ProjectFacts, environment: Optional[Environment], guide: Mapping[str, str]
) -> Optional[Step]:
    if environment is not None and environment.env_file == "written":
        return Step("env", guide["env_written"])
    if environment is not None and environment.env_file == "kept":
        return Step("env", guide["env_kept"])
    if not facts.has_env_example:
        return None
    return Step(
        "env",
        guide["env"],
        (Command("cp .env.example .env", windows="copy .env.example .env"),),
    )


def _services_step(facts: ProjectFacts, guide: Mapping[str, str]) -> Optional[Step]:
    if not facts.services:
        return None
    # No ``docker compose up -d <service>``: the generated docker-compose.yml
    # does not publish the database ports, so the app run on the host could
    # not reach them.
    return Step(
        "services", guide["services"].format(services=_join(facts.services, guide))
    )


def _extend_step(
    facts: ProjectFacts,
    environment: Optional[Environment],
    level: Optional[Level],
    template: Optional[Template],
    guide: Mapping[str, str],
) -> Optional[Step]:
    if facts.addroute != "none":
        text = guide[f"extend_{facts.addroute}"]
        if environment is None:
            # README.md: a teammate may not have fastkit.
            text = f"{text} {guide['needs_fastkit']}"
        return Step("extend", text, (Command(f"fastkit addroute {EXAMPLE_ROUTE}"),))
    extend = (level.extend if level else None) or (
        template.extend if template else None
    )
    return Step("extend", extend) if extend else None


def next_steps(
    facts: ProjectFacts,
    environment: Optional[Environment] = None,
    *,
    catalog: Optional[Catalog] = None,
) -> tuple[Step, ...]:
    """
    The next-steps list for a generated project.

    With ``environment=None`` the list is for a fresh checkout (README, web
    zip): it always has the setup steps and never a ``cd``. With an
    :class:`Environment` it is true for that CLI run: ``cd`` only into a new
    folder, no install step after a full install, the install step alone
    after ``--no-install``, the full setup after ``--no-venv``, a review
    step for the ``.env`` fastkit wrote or kept.

    :param facts: The generated project
    :param environment: The state a CLI run left behind
    :param catalog: Text source; defaults to the English catalog
    :return: Steps in their fixed order
    """
    catalog = catalog or load_catalog()
    guide = catalog.guide
    level = _level(catalog, facts)
    template = _template(catalog, facts)
    pm = facts.package_manager
    steps: list[Optional[Step]] = []

    if environment is not None and environment.folder:
        steps.append(
            Step("open", guide["open"], (Command(f"cd {environment.folder}"),))
        )
    steps.append(_install_step(facts, environment, guide))
    steps.append(_env_step(facts, environment, guide))
    steps.append(_services_step(facts, guide))
    if facts.uses_alembic:
        steps.append(
            Step("migrate", guide["migrate"], (_run(pm, "alembic upgrade head"),))
        )
    if facts.worker_command:
        steps.append(
            Step(
                "worker",
                guide["worker"],
                (_run(pm, " ".join(facts.worker_command)),),
            )
        )
    compose = f" {guide['run_compose']}" if facts.compose else ""
    if environment is None:
        steps.append(
            Step(
                "run",
                f"{guide['run']} {guide['run_readme_alternative']}{compose}",
                (_run(pm, f"uvicorn {facts.app_module} --reload"),),
            )
        )
    else:
        steps.append(
            Step("run", f"{guide['run']}{compose}", (Command("fastkit runserver"),))
        )
    if facts.has_tests:
        steps.append(Step("test", guide["test"], (_run(pm, "pytest"),)))
    steps.append(_extend_step(facts, environment, level, template, guide))

    read_first = (level.read_first if level else "") or (
        template.read_first if template else ""
    )
    if read_first and facts.selection is not None and facts.single_file_split:
        # The level's text names src/main.py as the home of the settings.
        read_first = guide["read_single_file_split"]
    elif read_first and facts.sql_items and facts.items_api == "file":
        # The layered text leaves out the model the SQL-backed items add.
        read_first = guide["read_layered_sql_items"]
    if read_first:
        steps.append(Step("read", read_first))
    following = _next_level(catalog, level) if level else None
    if following:
        steps.append(
            Step(
                "next_level",
                guide["next_level"],
                (Command(f"fastkit init --level {following}"),),
            )
        )
    return tuple(step for step in steps if step is not None)


# ------------------------------------------------------------------
# Feature sections
# ------------------------------------------------------------------


def _selected(value: Optional[FeatureValue]) -> tuple[str, ...]:
    if value is None:
        return ()
    return (value,) if isinstance(value, str) else tuple(value)


def _database_sentences(
    facts: ProjectFacts, sql: bool, guide: Mapping[str, str]
) -> list[str]:
    sentences: list[str] = []
    if sql and facts.sql_items:
        sentences.append(guide["items_sql"])
    elif facts.items_api == "file":
        sentences.append(guide["items_file"])
    elif facts.items_api == "memory":
        sentences.append(guide["items_memory"])
    if sql and facts.uses_alembic:
        sentences.append(guide["tables_alembic"])
    elif sql and facts.sql_items:
        sentences.append(guide["tables_startup"])
    return sentences


#: The deployment option whose section describes docker-compose.yml.
_COMPOSE_KEY = "deployment:docker-compose"


def _compose_sentences(facts: ProjectFacts, guide: Mapping[str, str]) -> list[str]:
    sentences: list[str] = []
    if facts.services:
        sentences.append(guide["compose_urls"])
    if facts.uses_alembic:
        sentences.append(guide["compose_migrate"])
    if "SQLite" in _selected((facts.selection or {}).get("database")):
        sentences.append(guide["compose_sqlite"])
    if facts.compose_development:
        sentences.append(guide["compose_environment"])
    return sentences


def feature_sections(
    facts: ProjectFacts, *, catalog: Optional[Catalog] = None
) -> tuple[FeatureSection, ...]:
    """
    One README section per selected feature, in catalog axis order.

    Template mode (``facts.selection is None``) has none, and neither do
    ``None`` and built-in options. A multi-select axis gives one section per
    selected option, in catalog option order.

    :param facts: The generated project
    :param catalog: Text source; defaults to the English catalog
    """
    if facts.selection is None:
        return ()
    catalog = catalog or load_catalog()
    guide = catalog.guide
    concept_urls = {concept.id: concept.url for concept in catalog.concepts}
    sections: list[FeatureSection] = []
    for axis in catalog.axes:
        chosen = set(_selected(facts.selection.get(axis.id)))
        for option in axis.options:
            if option.id not in chosen or option.guide is None:
                continue
            key = f"{axis.id}:{option.id}"
            sentences = [
                option.guide.replace(_PROJECT_NAME, facts.project_name.lower())
            ]
            if axis.id == "database":
                sentences += _database_sentences(facts, "sql" in option.tags, guide)
            if key == _COMPOSE_KEY:
                sentences += _compose_sentences(facts, guide)
            sentences += list(facts.feature_notes.get(key, ()))
            link = (
                concept_urls[option.concepts[0]]
                if option.concepts
                else option.docs or ""
            )
            sections.append(
                FeatureSection(
                    key=key,
                    heading=f"{axis.label}: {option.label}",
                    text=" ".join(sentences),
                    files=tuple(sorted(facts.feature_files.get(key, ()))),
                    settings=tuple(facts.feature_settings.get(key, ())),
                    link=link,
                )
            )
    return tuple(sections)


def features_intro(facts: ProjectFacts, *, catalog: Optional[Catalog] = None) -> str:
    """
    The sentence above the feature sections ("" when there is none): a
    single-file project whose settings moved to ``src/core/config.py``.
    """
    if facts.selection is None or not facts.single_file_split:
        return ""
    return (catalog or load_catalog()).guide["single_file_split"]


# ------------------------------------------------------------------
# Markdown
# ------------------------------------------------------------------


def _command_line(command: Command) -> str:
    if command.windows is None:
        return command.text
    return f"{command.text}  # Windows: {command.windows}"


def render_markdown(
    steps: Sequence[Step],
    sections: Sequence[FeatureSection],
    *,
    intro: str = "",
    catalog: Optional[Catalog] = None,
) -> str:
    """
    The README block: ``## Next steps`` and, with sections,
    ``## Selected features``.

    Each step is a numbered item; its commands go into one fenced ``bash``
    block under the item, a Windows variant as a trailing ``# Windows:``
    comment.

    :param steps: :func:`next_steps` output
    :param sections: :func:`feature_sections` output
    :param intro: :func:`features_intro` output
    :param catalog: Text source for the headings; defaults to English
    :return: Markdown ending with one newline
    """
    guide = (catalog or load_catalog()).guide
    lines = [f"## {guide['next_steps']}", ""]
    for number, step in enumerate(steps, start=1):
        marker = f"{number}. "
        lines.append(f"{marker}{step.text}")
        if step.commands:
            indent = " " * len(marker)
            lines.append("")
            lines.append(f"{indent}```bash")
            lines.extend(f"{indent}{_command_line(c)}" for c in step.commands)
            lines.append(f"{indent}```")
            if number < len(steps):
                lines.append("")
    if sections:
        lines += ["", f"## {guide['selected_features']}", ""]
        if intro:
            lines += [intro, ""]
        for index, section in enumerate(sections):
            lines += [f"### {section.heading}", "", section.text, ""]
            if section.files:
                files = ", ".join(f"`{path}`" for path in section.files)
                lines.append(f"- {guide['files']}: {files}")
            if section.settings:
                names = ", ".join(f"`{name}`" for name in section.settings)
                lines.append(f"- {guide['settings']}: {names}")
            if section.link:
                lines.append(f"- {guide['learn_more']}: {section.link}")
            if lines[-1] == "":
                lines.pop()
            if index < len(sections) - 1:
                lines.append("")
    return "\n".join(lines) + "\n"


def _is_heading(line: str, levels: tuple[str, ...] = ("# ", "## ")) -> bool:
    return line.startswith(levels)


def _block_span(lines: list[str]) -> Optional[tuple[int, int]]:
    """``(start, end)`` line indexes of the first start/end comment pair with
    no other start comment between them; ``None`` without one."""
    start: Optional[int] = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped == README_BLOCK_START:
            start = index
        elif stripped == README_BLOCK_END and start is not None:
            return start, index
    return None


def insert_into_readme(content: str, block: str) -> str:
    """
    Put the rendered block into README text, between
    :data:`README_BLOCK_START` and :data:`README_BLOCK_END`.

    A block a previous run wrote (the comment pair) is replaced, with
    whatever it held; the text outside the pair is kept as it is.
    Otherwise the :data:`README_MARKER` line is replaced; without a marker
    the block goes before the first ``#`` / ``##`` heading named
    ``Project Origin``, else at the end. Applying it twice gives the same
    text.

    :param content: README text (``\\n`` line endings)
    :param block: :func:`render_markdown` output
    :return: The new README text
    """
    lines = content.split("\n")
    wrapped = [README_BLOCK_START, *block.rstrip("\n").split("\n"), README_BLOCK_END]

    span = _block_span(lines)
    if span is not None:
        return "\n".join(lines[: span[0]] + wrapped + lines[span[1] + 1 :])

    for index, line in enumerate(lines):
        if line.strip() == README_MARKER:
            return "\n".join(lines[:index] + wrapped + lines[index + 1 :])

    for index, line in enumerate(lines):
        if _is_heading(line) and line.lstrip("#").strip() == _ORIGIN_HEADING:
            before = lines[:index]
            if before and before[-1].strip():
                before = before + [""]
            return "\n".join(before + wrapped + [""] + lines[index:])

    body = content.rstrip("\n")
    separator = "\n\n" if body else ""
    return f"{body}{separator}" + "\n".join(wrapped) + "\n"


__all__ = [
    "EXAMPLE_ROUTE",
    "AddrouteLayout",
    "ItemsApi",
    "README_BLOCK_END",
    "README_BLOCK_START",
    "README_MARKER",
    "Command",
    "Environment",
    "FeatureSection",
    "ProjectFacts",
    "Step",
    "feature_sections",
    "features_intro",
    "insert_into_readme",
    "next_steps",
    "render_markdown",
]
