# --------------------------------------------------------------------------
# Dependency resolution and dependency file rendering for generation.
#
# Runtime and development dependencies are kept apart: runtime packages go
# to ``[project].dependencies`` / ``requirements.txt`` (what a Docker image
# installs), development tools to the manager's dev group and
# ``requirements-dev.txt``. Rendering never looks for installed tools.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import tomllib
from typing import Any, Dict, Iterable, List, Optional, Sequence

from fastapi_fastkit.backend.main import (
    _parse_setup_dependencies,
    update_setup_py_dependencies,
)
from fastapi_fastkit.backend.package_managers import PackageManagerFactory
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    _parse_pip_requirement,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    declared_dependency_group,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    sync_pyproject_dev_file as sync_pyproject_dev_declarations,
)
from fastapi_fastkit.backend.package_managers.requirements import (
    REQUIREMENTS_DEV_FILE,
    REQUIREMENTS_FILE,
    write_requirements_files,
)
from fastapi_fastkit.backend.project_builder.dependency_collector import (
    DependencyCollector,
    DependencySet,
    canonical_package_name,
    merge_requirements,
    unconditional_names,
)
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.generation.levels import ProjectChoice, choice_spec
from fastapi_fastkit.generation.spec import GenerationSpec
from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.output import print_success
from fastapi_fastkit.utils.textio import read_text_preserving_newlines
from fastapi_fastkit.utils.validation import sanitize_custom_packages

#: Files that can hold a project's dependency declarations.
DEPENDENCY_FILES: tuple[str, ...] = (
    "pyproject.toml",
    REQUIREMENTS_FILE,
    REQUIREMENTS_DEV_FILE,
    "setup.py",
)


#: The distribution name at the start of a PEP 508 requirement: it ends at
#: whitespace, ``[``, ``(``, ``@``, ``;`` or a version operator.
_REQUIREMENT_NAME = re.compile(r"\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)")


def requirement_name(requirement: str) -> str:
    """
    Canonical distribution name of a PEP 508 requirement string.

    Extras, version specifiers (also the legacy ``pkg (>=1)`` form), direct
    references (``pkg @ https://...``) and markers are not part of the name.
    Text that does not start with a valid name is normalised as it is.
    """
    match = _REQUIREMENT_NAME.match(requirement)
    if match is None:
        return canonical_package_name(requirement.strip())
    return canonical_package_name(match.group(1))


def has_specifier(requirement: str) -> bool:
    """Whether a requirement string pins a version (``fastapi==0.115.0``)."""
    return bool(_parse_pip_requirement(requirement.strip())[2])


def _marker(requirement: str) -> str:
    """The environment marker of a requirement string, ``""`` without one."""
    return _parse_pip_requirement(requirement.strip())[3]


def classify(requirements: Iterable[str]) -> DependencySet:
    """Split requirements into runtime and dev by catalog package names."""
    return DependencyCollector(settings).classify(list(requirements))


def sanitized_custom_packages(packages: Sequence[str]) -> List[str]:
    """Custom package entries cleaned the way the interactive prompt does."""
    return sanitize_custom_packages(list(packages))


def _features_dependencies(spec: GenerationSpec) -> DependencySet:
    """Base, selected options, rule additions and custom packages."""
    config: Dict[str, Any] = spec.to_config()
    config["custom_packages"] = sanitized_custom_packages(spec.custom_packages)
    return DependencyCollector(settings).collect(config)


def legacy_leftovers(spec: GenerationSpec, legacy: Sequence[str]) -> List[str]:
    """
    Entries of a saved dependency list that the selections do not explain.

    A config saved by fastkit 1.x lists every package in ``all_dependencies``;
    1.x merged that list with the derived one (:func:`merge_requirements`).
    Entries the derived set already covers as written are dropped; the rest
    are kept in their original order: hand-added packages (``redis``, an old
    ``motor``) and entries that pin, extend or mark a derived package
    (``fastapi==0.99.0``, ``uvicorn[standard]>=0.20``), which then win over
    the bare derived requirement when the lists are merged.

    :param spec: Features-mode spec without extra dependencies
    :param legacy: The saved dependency list
    """
    if not legacy:
        return []
    derived = _features_dependencies(spec)
    by_name: Dict[str, List[str]] = {}
    for item in (*derived.runtime, *derived.dev):
        by_name.setdefault(requirement_name(item), []).append(item)
    leftovers: List[str] = []
    for requirement in legacy:
        requirement = requirement.strip()
        if not requirement or requirement in leftovers:
            continue
        same_name = by_name.get(requirement_name(requirement))
        if same_name is not None and merge_requirements(
            [*same_name, requirement]
        ) == merge_requirements(same_name):
            continue
        leftovers.append(requirement)
    return leftovers


def resolve_dependencies(
    spec: GenerationSpec, template_root: str = ""
) -> DependencySet:
    """
    The runtime and dev dependencies of the project a spec describes.

    * template mode: the template's own declarations
      (:func:`template_dependencies`);
    * stack mode: ``extra_dependencies`` split by name;
    * features mode: the template's runtime dependencies with their version
      floors, base dependencies, the selected options, rule additions and
      custom packages, plus the extra dependencies split by name. A custom
      or extra entry that pins a package itself replaces the template's
      entry for it.

    :param spec: The spec
    :param template_root: Template directory root (template mode); defaults
        to ``settings.FASTKIT_TEMPLATE_ROOT``
    """
    mode = spec.mode
    if mode == "template":
        root = template_root or settings.FASTKIT_TEMPLATE_ROOT
        return template_dependencies(os.path.join(root, spec.template))

    extra = classify(spec.extra_dependencies)
    if mode == "stack":
        return DependencySet.from_lists(extra.runtime, extra.dev)

    collected = _features_dependencies(spec)
    root = template_root or settings.FASTKIT_TEMPLATE_ROOT
    template = template_dependencies(os.path.join(root, spec.template))
    user = [*sanitized_custom_packages(spec.custom_packages), *extra.runtime]
    # Only a pin for every platform replaces the floor; one behind an
    # environment marker (``; sys_platform == "win32"``) keeps it elsewhere.
    user_pinned = {
        requirement_name(r) for r in user if has_specifier(r) and not _marker(r)
    }
    floors = [r for r in template.runtime if requirement_name(r) not in user_pinned]
    return DependencySet.from_lists(
        [*floors, *collected.runtime, *extra.runtime], [*collected.dev, *extra.dev]
    )


def dependency_name_conflict(
    spec: GenerationSpec, template_root: str = ""
) -> Optional[str]:
    """
    The dependency of a spec's project that has the project's own name.

    A project named like one of its dependencies (``sqlmodel`` for the
    sqlmodel template) cannot be installed: ``[project].name`` is that
    distribution, so the installer takes the project itself for the package
    and the app fails to import it. Names are compared after PEP 503
    normalisation (``SQL_Model`` equals ``sql-model``); runtime and
    development dependencies both count.

    :param spec: The spec (``spec.project.name`` is the name checked)
    :param template_root: Template directory root (default: the bundled
        templates)
    :return: The dependency's requirement string as declared, or None
    """
    name = canonical_package_name(spec.project.name)
    deps = resolve_dependencies(spec, template_root)
    # Features mode keeps the template's own declarations (its dev tools in
    # the dev group too), which resolve_dependencies leaves out.
    root = template_root or settings.FASTKIT_TEMPLATE_ROOT
    template = template_dependencies(os.path.join(root, spec.template))
    declared = (*deps.runtime, *deps.dev, *template.runtime, *template.dev)
    for requirement in declared:
        if requirement_name(requirement) == name:
            return requirement
    return None


def choice_dependency_conflict(
    choice: ProjectChoice, *, template_root: Optional[str] = None
) -> Optional[str]:
    """
    :func:`dependency_name_conflict` for a level or template choice.

    :raises ChoiceError: When the choice cannot be generated
        (:func:`fastapi_fastkit.generation.levels.choice_spec`)
    """
    spec = choice_spec(choice, template_root=template_root)
    return dependency_name_conflict(spec, template_root or "")


def _pyproject_template_dependencies(path: str) -> DependencySet | None:
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        debug_log(f"Error reading pyproject.toml template: {e}", "error")
        return None

    def strings(value: Any) -> List[str]:
        if not isinstance(value, list):
            return []
        return [v.strip() for v in value if isinstance(v, str) and v.strip()]

    project = data.get("project")
    runtime = strings(project.get("dependencies")) if isinstance(project, dict) else []
    groups = data.get("dependency-groups")
    dev = strings(groups.get("dev")) if isinstance(groups, dict) else []
    if not runtime and not dev:
        return None
    return DependencySet(runtime=tuple(runtime), dev=tuple(dev))


def parse_requirements_text(content: str) -> List[str]:
    """
    Requirement lines of a requirements file.

    Blank lines, comment lines and option lines (``-r``, ``-c``, ``--...``)
    are skipped; inline `` #`` comments are stripped.
    """
    requirements: List[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "-")):
            continue
        comment = line.find(" #")
        if comment != -1:
            line = line[:comment].rstrip()
        if line:
            requirements.append(line)
    return requirements


def template_dependencies(template_dir: str) -> DependencySet:
    """
    The dependencies a template declares.

    1. ``pyproject.toml-tpl``: ``[project].dependencies`` (runtime) and
       ``[dependency-groups].dev`` (dev);
    2. else ``requirements.txt-tpl``, split into runtime and dev by name,
       plus every entry of a ``requirements-dev.txt-tpl`` beside it (dev);
    3. else ``setup.py-tpl`` ``install_requires`` (runtime).

    Entries are returned in file order.

    :param template_dir: Path to the template directory
    """
    pyproject = os.path.join(template_dir, "pyproject.toml-tpl")
    if os.path.isfile(pyproject):
        declared = _pyproject_template_dependencies(pyproject)
        if declared is not None:
            return declared

    requirements = os.path.join(template_dir, "requirements.txt-tpl")
    if os.path.isfile(requirements):
        try:
            content, _ = read_text_preserving_newlines(requirements)
        except (OSError, UnicodeDecodeError) as e:
            debug_log(f"Error reading {requirements}: {e}", "error")
            return DependencySet()
        split = classify(parse_requirements_text(content))
        dev_file = os.path.join(template_dir, f"{REQUIREMENTS_DEV_FILE}-tpl")
        declared_dev: List[str] = []
        if os.path.isfile(dev_file):
            try:
                dev_content, _ = read_text_preserving_newlines(dev_file)
                declared_dev = parse_requirements_text(dev_content)
            except (OSError, UnicodeDecodeError) as e:
                debug_log(f"Error reading {dev_file}: {e}", "error")
        return DependencySet.from_lists(split.runtime, [*split.dev, *declared_dev])

    setup = os.path.join(template_dir, "setup.py-tpl")
    if os.path.isfile(setup):
        try:
            content, _ = read_text_preserving_newlines(setup)
        except (OSError, UnicodeDecodeError) as e:
            debug_log(f"Error reading {setup}: {e}", "error")
            return DependencySet()
        return DependencySet(runtime=tuple(_parse_setup_dependencies(content)))

    return DependencySet()


def merge_dev_group(template_dev: Sequence[str], dev: Iterable[str]) -> List[str]:
    """
    The dev group to write: the template's entries verbatim and first, then
    the requested dev packages the template does not already name without
    an environment marker (sorted).
    """
    present = unconditional_names(template_dev)
    added = sorted(
        requirement
        for requirement in merge_requirements(dev)
        if requirement_name(requirement) not in present
    )
    return [*template_dev, *added]


def _template_dev_group(project_dir: str) -> List[str]:
    path = os.path.join(project_dir, "pyproject.toml")
    if not os.path.isfile(path):
        return []
    try:
        content, _ = read_text_preserving_newlines(path)
        return declared_dependency_group(content.removeprefix("\ufeff"), "dev")
    except (OSError, UnicodeDecodeError, PyprojectMergeError) as e:
        debug_log(f"Could not read the dev group of {path}: {e}", "warning")
        return []


def render_dependency_files(
    project_dir: str, spec: GenerationSpec, deps: DependencySet
) -> List[str]:
    """
    Write the project's dependency files for ``spec.package_manager``.

    The manager is created without probing, so the files do not depend on
    which tools are installed. Runtime packages go to the manager's main
    declaration and ``requirements.txt``; the template's dev group plus the
    resolved dev packages go to the manager's dev group,
    ``requirements-dev.txt`` and every other dev declaration the template's
    pyproject.toml has (the managers keep those equal through
    :func:`~fastapi_fastkit.backend.package_managers.pyproject.replace_dev_declarations`).

    :param project_dir: Generated project directory
    :param spec: The spec (package manager and project info)
    :param deps: Resolved dependencies
    :return: Project-relative paths of the dependency files present afterwards
    """
    runtime = list(deps.runtime)
    dev_final = merge_dev_group(_template_dev_group(project_dir), deps.dev)

    manager = PackageManagerFactory.create_manager(
        spec.package_manager, project_dir, probe=False
    )
    manager.generate_dependency_file(
        runtime,
        spec.project.name,
        spec.project.author,
        spec.project.author_email,
        spec.project.description,
        dev_dependencies=dev_final,
    )
    if manager.get_dependency_file_name() != REQUIREMENTS_FILE:
        write_requirements_files(project_dir, runtime, dev_final)

    update_setup_py_dependencies(project_dir, runtime)
    print_success(
        f"Generated dependency file with {len(deps.runtime) + len(deps.dev)} packages"
    )

    return [
        name
        for name in DEPENDENCY_FILES
        if os.path.isfile(os.path.join(project_dir, name))
    ]


__all__ = [
    "DEPENDENCY_FILES",
    "DependencySet",
    "choice_dependency_conflict",
    "classify",
    "dependency_name_conflict",
    "has_specifier",
    "legacy_leftovers",
    "merge_dev_group",
    "parse_requirements_text",
    "render_dependency_files",
    "requirement_name",
    "resolve_dependencies",
    "sanitized_custom_packages",
    "sync_pyproject_dev_declarations",
    "template_dependencies",
]
