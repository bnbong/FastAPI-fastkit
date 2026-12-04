# --------------------------------------------------------------------------
# The generation pipeline: one spec in, one project tree out.
#
# ``generate`` never prompts, never runs a subprocess, never looks for
# installed tools and never prints. Messages the steps used to print are
# returned as data (``GenerationResult.messages``), and nothing is ever
# deleted: rolling back a failed run is the caller's decision. After the
# files are written, the project's README gets its next steps (and, in
# features mode, a section per selected feature), and features mode keeps
# one concept comment per concept.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from fastapi_fastkit.backend.main import (
    ENV_EXAMPLE_FILE,
    ENV_FILE,
    ENV_KEPT_MESSAGE,
    create_local_env_file,
    inject_project_metadata,
    is_within_directory,
    prepare_dependency_file_for_manager,
    write_fastkit_metadata,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    replace_project_version,
)
from fastapi_fastkit.backend.project_builder import DynamicConfigGenerator
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
    auth_generation_notes,
)
from fastapi_fastkit.backend.transducer import (
    TEMPLATE_ONLY_FILES,
    copy_and_convert_template,
    same_file,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.generation.concepts import dedupe_concept_comments
from fastapi_fastkit.generation.dependencies import (
    DependencySet,
    render_dependency_files,
    resolve_dependencies,
)
from fastapi_fastkit.generation.errors import GenerationError
from fastapi_fastkit.generation.guide import (
    AddrouteLayout,
    FeatureSection,
    ItemsApi,
    ProjectFacts,
    Step,
    feature_sections,
    features_intro,
    insert_into_readme,
    next_steps,
    render_markdown,
)
from fastapi_fastkit.generation.metadata import app_module_for, build_metadata
from fastapi_fastkit.generation.secrets import SecretFactory
from fastapi_fastkit.generation.spec import GenerationSpec, validate_spec
from fastapi_fastkit.utils.filemodes import is_executable_path, mark_executable
from fastapi_fastkit.utils.messages import Message, capture_messages
from fastapi_fastkit.utils.output import print_info, print_success, print_warning
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

#: ``requirements-dev.txt`` is written next to every generated dependency file.
REQUIREMENTS_DEV_FILE = "requirements-dev.txt"

#: The README the next-steps block is written into.
README_FILE = "README.md"

#: The file that carries the project's version.
PYPROJECT_FILE = "pyproject.toml"

#: Where the example ``/items`` API of a preset's base template keeps its
#: items when they are not in the database.
_ITEMS_API: Dict[str, ItemsApi] = {
    "classic-layered": "file",
    "domain-starter": "memory",
}

#: Template text that only reads well with a description: the pyproject
#: marker (``"[FastAPI-fastkit templated] <description>"``), the hello README
#: (``**name**: <description>``) and the example READMEs (``**name** —
#: <description>``). An empty description drops the separator with it.
_EMPTY_DESCRIPTION_EDITS = (
    (re.compile(r"\] <description>"), "]"),
    (re.compile(r"\*\*: <description>"), "**"),
    (re.compile(r"\*\* \u2014 <description>"), "**"),
)


def _drop_empty_description(paths: Iterable[str]) -> None:
    """
    Remove the separators around the ``<description>`` placeholder in the
    deployed files, before the placeholders are replaced, when the project
    has no description (no ``"[FastAPI-fastkit templated] "`` with a
    trailing space, no ``**name**:`` with nothing after it).
    """
    for path in paths:
        try:
            content, newline = read_text_preserving_newlines(path)
        except (OSError, UnicodeDecodeError):
            continue
        if "<description>" not in content:
            continue
        updated = content
        for pattern, replacement in _EMPTY_DESCRIPTION_EDITS:
            updated = pattern.sub(replacement, updated)
        if updated != content:
            write_text_preserving_newlines(path, updated, newline)


def _core_module_paths() -> List[str]:
    """Where generation looks for (and rewrites) setup / pyproject / main /
    settings modules, whether or not the template ships them."""
    paths = settings.TEMPLATE_PATHS
    found: List[str] = []
    for key in ("main", "setup", "pyproject"):
        entries = paths[key]
        if isinstance(entries, list):
            found.extend(entries)
    config = paths["config"]
    if isinstance(config, dict):
        for directory in config["paths"]:
            for name in config["files"]:
                found.append(f"{directory}/{name}" if directory else name)
    # The feature overlay appends to an existing README.md and .env.example
    # whether or not the template ships them.
    found.extend(("README.md", ENV_EXAMPLE_FILE))
    return found


@dataclass(frozen=True)
class GenerationResult:
    """What ``generate`` wrote."""

    #: Absolute project directory.
    project_dir: str
    template: str
    preset: Optional[str]
    app_module: str
    #: Runtime / dev dependencies as rendered (template mode: the template's).
    dependencies: DependencySet
    #: The ``[tool.fastapi-fastkit]`` mapping written into pyproject.toml.
    metadata: Mapping[str, Any]
    #: Sorted project-relative POSIX paths this run wrote.
    files: tuple[str, ...]
    messages: tuple[Message, ...]
    #: What the next steps and feature sections were built from.
    facts: ProjectFacts
    #: The next steps for a fresh checkout, as written into README.md.
    next_steps: tuple[Step, ...]
    #: The README section of each selected feature (empty in template mode).
    feature_sections: tuple[FeatureSection, ...]


@dataclass(frozen=True)
class GenerationPlan:
    """What ``generate`` would write (``plan``); nothing is touched."""

    project_dir: str
    template: str
    preset: Optional[str]
    app_module: str
    dependencies: DependencySet
    metadata: Mapping[str, Any]
    files: tuple[str, ...]


# ------------------------------------------------------------------
# Feature overlay
# ------------------------------------------------------------------


def config_generator(
    config: Dict[str, Any],
    project_dir: str,
    strategist: PresetLayoutStrategist,
    app_module: str,
) -> DynamicConfigGenerator:
    """Build a generator that knows the preset's file layout."""
    return DynamicConfigGenerator(
        config, project_dir, app_module=app_module, **strategist.generator_options()
    )


def apply_feature_overlay(
    project_dir: str,
    config: Dict[str, Any],
    strategist: PresetLayoutStrategist,
    app_module: str,
) -> List[str]:
    """
    Write the feature-driven modules on top of the deployed template.

    :return: Project-relative paths the generator wrote (see
        :func:`_apply_overlay`)
    """
    written, _generator = _apply_overlay(project_dir, config, strategist, app_module)
    return written


def _apply_overlay(
    project_dir: str,
    config: Dict[str, Any],
    strategist: PresetLayoutStrategist,
    app_module: str,
) -> Tuple[List[str], DynamicConfigGenerator]:
    """
    Write the feature-driven modules on top of the deployed template.

    The generator owns the full artifact list. Every preset keeps the
    template's ``main.py`` and gets the generated features spliced in
    through its ``# fastkit:`` anchors; whatever cannot be spliced in safely
    is reported instead.

    :return: Project-relative paths the generator wrote, and the generator
    """
    generator = config_generator(config, project_dir, strategist, app_module)
    print_info(
        f"Preserving template-shipped main.py for preset '{strategist.preset_id}'."
    )

    written = generator.generate_all_files()

    if "Dockerfile" in written or "docker-compose.yml" in written:
        print_success("Generated Docker deployment files")

    wired = strategist.wire_generated_routers(project_dir, config)
    if wired:
        print_success(
            f"Wired generated features into "
            f"{strategist.profile.main_py_relpath}: {', '.join(wired)}"
        )
    for note in strategist.generation_notes(config):
        print_info(note)
    for conflict in strategist.auth_route_conflicts(project_dir, config):
        print_warning(conflict, title="Authentication routes")

    for warning in strategist.compatibility_warnings(config, wired=wired):
        print_warning(warning, title="Preset compatibility")

    print_success(f"Generated {len(written)} configuration files for selected stack")
    return list(written), generator


# ------------------------------------------------------------------
# Next steps and feature sections
# ------------------------------------------------------------------


def _template_addroute(files: Iterable[str]) -> AddrouteLayout:
    """What ``fastkit addroute`` generates for a template's tree: ``domain``
    with a ``domains/`` package, ``classic`` with any other package, else
    nothing (one module at the project root)."""
    modules = [path for path in files if path.endswith(".py")]
    if any("domains" in path.split("/")[:-1] for path in modules):
        return "domain"
    if any("/" in path and not path.startswith("tests/") for path in modules):
        return "classic"
    return "none"


def _feature_notes(
    config: Dict[str, Any], strategist: PresetLayoutStrategist
) -> Dict[str, Tuple[str, ...]]:
    """Where the selected authentication option keeps its accounts (the
    sentences of ``auth_generation_notes`` after its first line; OAuth2's
    credentials sentence is already the option's guide text)."""
    auth = config.get("authentication")
    if not auth or auth in ("None", "OAuth2"):
        return {}
    notes = auth_generation_notes(config, strategist.profile.auth_package_relpath)
    return {f"authentication:{auth}": tuple(notes[1:])} if notes[1:] else {}


def _guide_layout(
    generator: DynamicConfigGenerator,
    config: Dict[str, Any],
    strategist: PresetLayoutStrategist,
    written: List[str],
) -> Dict[str, Any]:
    """The generator's layout facts for the guide (features mode)."""
    layout: Dict[str, Any] = {"feature_notes": _feature_notes(config, strategist)}
    layout.update(generator.guide_layout())
    layout["feature_files"] = generator.feature_files(written)
    layout["feature_settings"] = generator.feature_settings()
    return layout


def _frozen(mapping: Mapping[str, Iterable[str]]) -> Mapping[str, Tuple[str, ...]]:
    return MappingProxyType({key: tuple(value) for key, value in mapping.items()})


def project_facts(
    spec: GenerationSpec,
    app_module: str,
    files: Iterable[str],
    layout: Optional[Mapping[str, Any]] = None,
) -> ProjectFacts:
    """
    The facts the guide needs about a generated project.

    :param spec: The spec it was generated from
    :param app_module: ``module:attribute`` of the app
    :param files: Project-relative POSIX paths the run wrote
    :param layout: The generator's layout facts (features mode, see
        :func:`_guide_layout`); ``None`` in template mode
    """
    written = sorted(set(files))
    catalog = load_catalog()
    try:
        template_addroute = catalog.template(spec.template).addroute
    except KeyError:
        template_addroute = True
    has_tests = any(path.startswith("tests/") for path in written)
    if layout is None:
        addroute = _template_addroute(written) if template_addroute else "none"
        return ProjectFacts(
            template=spec.template,
            level=spec.level,
            preset=spec.preset,
            app_module=app_module,
            package_manager=spec.package_manager,
            selection=None,
            has_env_example=ENV_EXAMPLE_FILE in written,
            has_tests=has_tests,
            addroute=addroute,
            uses_alembic="alembic.ini" in written,
            project_name=spec.project.name,
        )
    preset_addroute: AddrouteLayout = (
        "domain" if spec.preset == "domain-starter" else "classic"
    )
    return ProjectFacts(
        template=spec.template,
        level=spec.level,
        preset=spec.preset,
        app_module=app_module,
        package_manager=spec.package_manager,
        selection=spec.features,
        has_env_example=ENV_EXAMPLE_FILE in written,
        has_tests=has_tests,
        addroute=preset_addroute if template_addroute else "none",
        sql_items=bool(layout.get("sql_items")),
        items_api=_ITEMS_API.get(spec.preset or "", "none"),
        uses_alembic=bool(layout.get("uses_alembic")),
        services=tuple(layout.get("services") or ()),
        compose=bool(layout.get("compose")),
        compose_development=bool(layout.get("compose_development")),
        worker_command=tuple(layout.get("worker_command") or ()),
        feature_files=_frozen(layout.get("feature_files") or {}),
        feature_settings=_frozen(layout.get("feature_settings") or {}),
        feature_notes=_frozen(layout.get("feature_notes") or {}),
        single_file_split=bool(layout.get("single_file_split")),
        project_name=spec.project.name,
    )


def write_readme_block(
    project_dir: str,
    steps: Sequence[Step],
    sections: Sequence[FeatureSection],
    intro: str = "",
) -> bool:
    """
    Put the next steps (and feature sections) into the project's README.md.

    :return: Whether README.md was written (False without a README)
    """
    path = os.path.join(project_dir, README_FILE)
    if not os.path.isfile(path):
        return False
    content, newline = read_text_preserving_newlines(path)
    updated = insert_into_readme(content, render_markdown(steps, sections, intro=intro))
    if updated != content:
        write_text_preserving_newlines(path, updated, newline)
    return True


# ------------------------------------------------------------------
# generate / plan
# ------------------------------------------------------------------


def _relative(project_dir: str, paths: Iterable[str]) -> List[str]:
    relative: List[str] = []
    for path in paths:
        rel = os.path.relpath(path, project_dir) if os.path.isabs(path) else path
        relative.append(rel.replace(os.sep, "/"))
    return relative


def _template_dir(spec: GenerationSpec, template_root: Optional[str]) -> str:
    return os.path.join(template_root or settings.FASTKIT_TEMPLATE_ROOT, spec.template)


def template_directories(
    spec: GenerationSpec, template_root: Optional[str] = None
) -> List[str]:
    """Project-relative POSIX paths of every directory the template copy
    creates, empty ones included (not the directories of skipped files)."""
    template_dir = _template_dir(spec, template_root)
    skipped: Set[str] = set()
    if spec.features is not None:
        strategist = PresetLayoutStrategist(spec.preset)
        skipped = set(strategist.skipped_template_dirs(spec.to_config()))
    found: List[str] = []
    for root, dirs, _files in os.walk(template_dir):
        for name in dirs:
            relative = os.path.relpath(os.path.join(root, name), template_dir)
            relative = relative.replace(os.sep, "/")
            if relative not in skipped:
                found.append(relative)
    return sorted(found)


def writable_paths(files: Iterable[str], project_dir: str) -> List[str]:
    """
    Every project-relative path a run may write, given its planned files.

    Besides the planned files, generation rewrites the core modules it finds
    in ``project_dir`` (an existing ``pyproject.toml``, ``setup.py``,
    ``main.py`` or settings module, ``README.md`` or ``.env.example``, also
    one the template does not ship) and the requirements files.
    """
    candidates = set(files)
    candidates.update(
        relpath
        for relpath in _core_module_paths()
        if os.path.lexists(os.path.join(project_dir, *relpath.split("/")))
    )
    candidates.update(("requirements.txt", REQUIREMENTS_DEV_FILE))
    return sorted(candidates)


def symlinked_targets(project_dir: str, relpaths: Iterable[str]) -> List[str]:
    """
    The paths among ``relpaths`` that writing would follow a symlink for.

    A destination that is itself a symlink (dangling or not) is listed, and
    so is a directory link on the way to it that leads outside
    ``project_dir``. A directory link that stays inside is followed. A
    Windows directory junction counts as a directory link.

    :return: Sorted project-relative POSIX paths of the offending links
    """
    found = set()
    for relpath in relpaths:
        parts = relpath.split("/")
        current = project_dir
        for index, part in enumerate(parts):
            current = os.path.join(current, part)
            if not (os.path.islink(current) or os.path.isjunction(current)):
                if not os.path.lexists(current):
                    break
                continue
            last = index == len(parts) - 1
            if last or not is_within_directory(current, project_dir):
                found.add("/".join(parts[: index + 1]))
                break
    return sorted(found)


def symlink_refusal(project_dir: str, links: Iterable[str]) -> str:
    """The error for :func:`symlinked_targets` findings."""
    return (
        f"Refusing to write into '{project_dir}' through symbolic links: "
        f"{', '.join(links)}. Replace them with regular files or directories, "
        "or generate into another directory."
    )


def generate(
    spec: GenerationSpec,
    target_dir: Union[str, "os.PathLike[str]"],
    *,
    secret_factory: Optional[SecretFactory] = None,
    template_root: Optional[str] = None,
) -> GenerationResult:
    """
    Generate the project a spec describes into ``target_dir``.

    ``target_dir`` is the project directory itself; it is created when
    missing and may already exist (files the template ships are then
    overwritten, an existing ``.env`` is kept). Nothing is deleted, also
    when a step fails.

    :param spec: What to generate
    :param target_dir: Project directory
    :param secret_factory: Source of ``SECRET_KEY`` values for ``.env``;
        defaults to ``secrets.token_urlsafe(32)``
    :param template_root: Directory holding the templates; defaults to the
        bundled templates
    :return: What was written
    :raises GenerationError: If the spec is invalid (nothing is written) or a
        step fails; ``messages`` holds what was emitted until then
    """
    root = template_root or settings.FASTKIT_TEMPLATE_ROOT
    project_dir = os.path.abspath(os.fspath(target_dir))
    with capture_messages() as sink:
        try:
            return _generate(spec, project_dir, root, secret_factory, sink)
        except GenerationError as e:
            # Keeps its type (SpecError stays SpecError).
            e.messages = tuple(sink)
            raise
        except Exception as e:
            raise GenerationError(str(e), messages=tuple(sink)) from e


def _generate(
    spec: GenerationSpec,
    project_dir: str,
    template_root: str,
    secret_factory: Optional[SecretFactory],
    sink: List[Message],
) -> GenerationResult:
    config = validate_spec(spec, template_root)
    template_dir = os.path.join(template_root, spec.template)
    strategist = PresetLayoutStrategist(spec.preset)
    app_module = app_module_for(template_dir, strategist)

    env_path = os.path.join(project_dir, ENV_FILE)
    keep_env = os.path.lexists(env_path)
    if os.path.isdir(project_dir):
        links = symlinked_targets(
            project_dir,
            writable_paths(
                planned_files(spec, project_dir, template_root, config), project_dir
            ),
        )
        if links:
            raise GenerationError(symlink_refusal(project_dir, links))
        if spec.features is not None:
            # A kept settings module must serve what main.py will import.
            conflict = config_generator(
                config, project_dir, strategist, app_module
            ).settings_target_conflict()
            if conflict:
                raise GenerationError(conflict)

    os.makedirs(project_dir, exist_ok=True)
    # An existing .env is the user's secret file; a template shipping one
    # (``.env-tpl``) never replaces it.
    skip = [ENV_FILE] if keep_env else []
    if spec.features is not None:
        # SQL-backed items leave the template's in-memory store unused.
        skip.extend(strategist.skipped_template_files(config))
    copied = copy_and_convert_template(template_dir, project_dir, "", skip=skip)
    written: List[str] = _relative(project_dir, copied)

    project = spec.project
    if not project.description.strip():
        _drop_empty_description(copied)
    inject_project_metadata(
        project_dir,
        project.name,
        project.author,
        project.author_email,
        project.description,
        files=copied,
    )

    deps = resolve_dependencies(spec, template_root)
    if spec.dependency_files == "generated":
        written.extend(render_dependency_files(project_dir, spec, deps))

    layout: Optional[Dict[str, Any]] = None
    if spec.features is not None:
        overlay, generator = _apply_overlay(project_dir, config, strategist, app_module)
        written.extend(overlay)
        layout = _guide_layout(
            generator, config, strategist, _relative(project_dir, overlay)
        )

    facts = project_facts(spec, app_module, written, layout)
    steps = next_steps(facts)
    sections = feature_sections(facts)
    if write_readme_block(project_dir, steps, sections, features_intro(facts)):
        written.append(README_FILE)

    # After substitution, so placeholders in .env.example are filled in the
    # generated .env too, and after the feature overlay, which appends the
    # variables the selected features read. Never overwrites a .env.
    if create_local_env_file(project_dir, secret_factory=secret_factory):
        written.append(ENV_FILE)
    elif (
        keep_env
        and _template_ships(template_dir, ENV_FILE)
        and not os.path.isfile(os.path.join(project_dir, ENV_EXAMPLE_FILE))
    ):
        # create_local_env_file reports the kept .env only next to a
        # .env.example.
        print_info(ENV_KEPT_MESSAGE)

    if spec.features is not None:
        dedupe_concept_comments(project_dir, sorted(set(written)), app_module)

    metadata = build_metadata(spec, app_module)
    write_fastkit_metadata(project_dir, metadata)
    prepare_dependency_file_for_manager(project_dir, spec.package_manager)
    if _write_project_version(project_dir, spec.project.version):
        written.append(PYPROJECT_FILE)

    files = tuple(sorted(set(written)))
    for relpath in files:
        path = os.path.join(project_dir, *relpath.split("/"))
        if is_executable_path(relpath) and os.path.isfile(path):
            mark_executable(path)

    return GenerationResult(
        project_dir=project_dir,
        template=spec.template,
        preset=spec.preset,
        app_module=app_module,
        dependencies=deps,
        metadata=metadata,
        files=files,
        messages=tuple(sink),
        facts=facts,
        next_steps=steps,
        feature_sections=sections,
    )


def _write_project_version(project_dir: str, version: str) -> bool:
    """
    Write the spec's version into the generated ``pyproject.toml``.

    Runs after every other pyproject edit (dependency files, metadata,
    package manager preparation), so no later step writes the template's
    version back. Without a version nothing is touched.

    :return: Whether the file was changed
    :raises GenerationError: If the file cannot be updated safely
    """
    path = os.path.join(project_dir, PYPROJECT_FILE)
    if not version or not os.path.isfile(path):
        return False
    content, newline = read_text_preserving_newlines(path)
    try:
        updated = replace_project_version(content, version)
    except PyprojectMergeError as e:
        raise GenerationError(
            f"Could not set version {version} in {PYPROJECT_FILE}: {e}"
        ) from e
    if updated == content:
        return False
    write_text_preserving_newlines(path, updated, newline)
    return True


def _template_ships(template_dir: str, relpath: str) -> bool:
    path = os.path.join(template_dir, *relpath.split("/"))
    return os.path.isfile(path) or os.path.isfile(path + "-tpl")


def planned_files(
    spec: GenerationSpec,
    project_dir: str,
    template_root: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """
    The project-relative files a real run would write.

    Template files are reported under their converted names (the ``-tpl``
    marker stripped; template-only files such as ``template-config.yml``
    are left out, as the copy skips them), plus the modules the feature
    overlay writes, ``.env`` when the project has none yet and the
    dependency files of generated mode.
    """
    template_dir = _template_dir(spec, template_root)
    planned: List[str] = []

    for root, _dirs, files in os.walk(template_dir):
        relative_dir = os.path.relpath(root, template_dir)
        for file_name in files:
            converted = file_name.removesuffix("-tpl")
            if converted in TEMPLATE_ONLY_FILES:
                continue
            if relative_dir == ".":
                planned.append(converted)
            else:
                planned.append(os.path.join(relative_dir, converted))

    if spec.features is not None:
        config = config if config is not None else spec.to_config()
        strategist = PresetLayoutStrategist(spec.preset)
        skipped = set(strategist.skipped_template_files(config))
        planned = [p for p in planned if p.replace(os.sep, "/") not in skipped]
        app_module = app_module_for(template_dir, strategist)
        planned.extend(
            config_generator(
                config, project_dir, strategist, app_module
            ).planned_files()
        )
        deployment = config.get("deployment", [])
        if deployment and deployment != ["None"]:
            planned.append(".dockerignore")

    env_path = os.path.join(project_dir, ENV_FILE)
    if os.path.lexists(env_path):
        # Never replaced, also when the template ships a .env (in any case
        # the file system treats as the same name).
        planned = [
            path
            for path in planned
            if path != ENV_FILE
            and not same_file(os.path.join(project_dir, path), env_path)
        ]
    elif ENV_EXAMPLE_FILE in planned or os.path.isfile(
        os.path.join(project_dir, ENV_EXAMPLE_FILE)
    ):
        # Also from a .env.example the directory already has.
        planned.append(ENV_FILE)

    if spec.dependency_files == "generated":
        planned.append(
            settings.PACKAGE_MANAGER_CONFIG[spec.package_manager]["dependency_file"]
        )
        planned.append(REQUIREMENTS_DEV_FILE)

    return sorted(set(path.replace(os.sep, "/") for path in planned))


def plan(
    spec: GenerationSpec,
    target_dir: Union[str, "os.PathLike[str]"],
    *,
    template_root: Optional[str] = None,
) -> GenerationPlan:
    """
    Describe what :func:`generate` would write, writing nothing.

    :raises GenerationError: If the spec is invalid
    """
    root = template_root or settings.FASTKIT_TEMPLATE_ROOT
    project_dir = os.path.abspath(os.fspath(target_dir))
    with capture_messages():
        try:
            config = validate_spec(spec, root)
            template_dir = os.path.join(root, spec.template)
            strategist = PresetLayoutStrategist(spec.preset)
            app_module = app_module_for(template_dir, strategist)
            deps = resolve_dependencies(spec, root)
            files = planned_files(spec, project_dir, root, config)
        except GenerationError:
            raise
        except Exception as e:
            raise GenerationError(str(e)) from e

    return GenerationPlan(
        project_dir=project_dir,
        template=spec.template,
        preset=spec.preset,
        app_module=app_module,
        dependencies=deps,
        metadata=build_metadata(spec, app_module),
        files=tuple(files),
    )


__all__ = [
    "GenerationError",
    "GenerationPlan",
    "GenerationResult",
    "apply_feature_overlay",
    "config_generator",
    "generate",
    "plan",
    "planned_files",
    "project_facts",
    "symlink_refusal",
    "symlinked_targets",
    "template_directories",
    "writable_paths",
    "write_readme_block",
]
