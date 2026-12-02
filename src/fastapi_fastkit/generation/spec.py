# --------------------------------------------------------------------------
# What to generate: the generation spec.
#
# A ``GenerationSpec`` describes one project completely (template, preset,
# feature selections, package manager, dependency handling) without saying
# how the answers were obtained. The CLI builds one from its options and
# prompts, the browser build from a form, tests directly.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Union

from fastapi_fastkit.backend.project_builder.config_schema import (
    ConfigSchemaError,
    normalize_project_config,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.core.settings import (
    MULTI_SELECT_AXES,
    NONE_CHOICE,
    FeatureAxis,
    settings,
)
from fastapi_fastkit.generation.errors import SpecError

#: One axis selection: a choice id, or a tuple of ids for multi-select axes.
FeatureValue = Union[str, tuple[str, ...]]

#: The non-feature selection key that :attr:`GenerationSpec.features` accepts.
DEPLOYMENT_KEY = "deployment"

GenerationMode = Literal["template", "stack", "features"]


@dataclass(frozen=True)
class ProjectInfo:
    """Name and authorship written into the generated project."""

    name: str
    author: str = ""
    author_email: str = ""
    description: str = ""
    #: Application version a regenerated ``main.py`` passes to ``FastAPI()``
    #: (the ``version`` key of a project config); empty means the
    #: generator's default, ``0.1.0``.
    version: str = ""


@dataclass(frozen=True)
class GenerationSpec:
    """
    Everything ``generate`` needs to produce one project.

    ``features`` is ``None`` when no feature overlay is applied. Otherwise its
    keys are feature axis ids plus ``"deployment"``; a missing single-select
    axis means ``"None"`` and a missing multi-select axis means no choice.
    """

    project: ProjectInfo
    #: Template directory id (``fastapi-default``, ...).
    template: str
    #: Architecture preset id; features mode only.
    preset: Optional[str] = None
    features: Optional[Mapping[str, FeatureValue]] = None
    #: ``"template"`` keeps the template's dependency files as shipped;
    #: ``"generated"`` renders them from the resolved dependencies.
    dependency_files: Literal["template", "generated"] = "template"
    package_manager: str = "uv"
    custom_packages: tuple[str, ...] = ()
    #: Stack list or legacy leftovers; split into runtime / dev by name.
    extra_dependencies: tuple[str, ...] = ()

    @property
    def mode(self) -> GenerationMode:
        """``features`` with an overlay, ``stack`` with generated files, else ``template``."""
        if self.features is not None:
            return "features"
        if self.dependency_files == "generated":
            return "stack"
        return "template"

    def to_config(self) -> Dict[str, Any]:
        """
        Return the canonical config mapping for this spec.

        This is the shape ``DynamicConfigGenerator``, ``PresetLayoutStrategist``
        and ``DependencyCollector`` read. It is passed through
        ``normalize_project_config``, so it is validated and canonical.

        :raises ConfigSchemaError: If a selection is unknown or invalid
        """
        features: Mapping[str, FeatureValue] = self.features or {}
        config: Dict[str, Any] = {
            "project_name": self.project.name,
            "author": self.project.author,
            "author_email": self.project.author_email,
            "description": self.project.description,
        }
        if self.project.version:
            config["version"] = self.project.version
        if self.preset:
            config["architecture_preset"] = self.preset
        for axis in FeatureAxis:
            key = str(axis)
            value = features.get(key)
            if axis in MULTI_SELECT_AXES:
                config[key] = _as_list(value)
            elif axis == FeatureAxis.DATABASE:
                config[key] = {"type": value or NONE_CHOICE}
            else:
                config[key] = value or NONE_CHOICE
        config[DEPLOYMENT_KEY] = _as_list(features.get(DEPLOYMENT_KEY))
        config["package_manager"] = self.package_manager
        config["custom_packages"] = list(self.custom_packages)
        return normalize_project_config(config)


def _as_list(value: Optional[FeatureValue]) -> List[str]:
    """A multi-select value as a list (a bare string counts as one choice)."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


def _config_version(value: Any) -> str:
    """A config's ``version`` value as text; ``""`` when it is not set."""
    if value is None or value == "":
        return ""
    return str(value)


def feature_keys() -> tuple[str, ...]:
    """Keys :attr:`GenerationSpec.features` accepts, in catalog order."""
    return tuple(str(axis) for axis in FeatureAxis) + (DEPLOYMENT_KEY,)


#: Directories of the template root that are not templates.
NON_TEMPLATE_DIRS = frozenset({"__pycache__", "modules"})


def is_template_name(template_root: str, name: str) -> bool:
    """
    Whether ``name`` names a template: a directory directly under
    ``template_root`` that is not hidden and not one of
    :data:`NON_TEMPLATE_DIRS`. Paths (absolute, relative or with a drive)
    are never template names.

    :param template_root: Directory holding the template directories
    :param name: Candidate template name
    """
    if not name or name.startswith(".") or name in NON_TEMPLATE_DIRS:
        return False
    if any(separator in name for separator in ("/", "\\", ":")):
        return False
    return os.path.isdir(os.path.join(template_root, name))


def validate_spec(spec: GenerationSpec, template_root: str) -> Dict[str, Any]:
    """
    Check a spec before anything is written.

    :param spec: Spec to check
    :param template_root: Directory holding the template directories
    :return: The spec's canonical config (see :meth:`GenerationSpec.to_config`)
    :raises SpecError: If the spec cannot be generated
    """
    if not spec.project.name:
        raise SpecError("The project name must not be empty.")
    supported: List[str] = list(settings.SUPPORTED_PACKAGE_MANAGERS)
    if spec.package_manager not in supported:
        raise SpecError(
            f"Unknown package manager '{spec.package_manager}'. Allowed values: "
            f"{', '.join(sorted(supported))}"
        )
    if spec.features is not None:
        unknown = sorted(set(spec.features) - set(feature_keys()))
        if unknown:
            raise SpecError(
                f"Unknown feature key(s): {', '.join(unknown)}. Allowed keys: "
                f"{', '.join(feature_keys())}"
            )
    if spec.preset is not None and (
        spec.preset not in PresetLayoutStrategist.supported_presets()
    ):
        raise SpecError(
            f"Unknown architecture preset '{spec.preset}'. Allowed values: "
            f"{', '.join(sorted(PresetLayoutStrategist.supported_presets()))}"
        )
    if not is_template_name(template_root, spec.template):
        raise SpecError(
            f"Template '{spec.template}' does not exist in '{template_root}'."
        )
    try:
        return spec.to_config()
    except ConfigSchemaError as e:
        raise SpecError(str(e)) from e


def spec_from_config(
    config: Mapping[str, Any],
    *,
    package_manager: Optional[str] = None,
    template: Optional[str] = None,
    preset: Optional[str] = None,
    legacy_dependencies: Optional[Sequence[str]] = None,
) -> GenerationSpec:
    """
    Build a features-mode spec from a project config mapping.

    Accepts every shape ``normalize_project_config`` accepts: an interactive
    session's config, a hand-written ``--config`` file and a file saved by
    fastkit 1.x (``all_dependencies``, ``base_template`` and
    ``architecture_preset_description`` are accepted; entries of
    ``all_dependencies`` that the selections do not explain are kept as
    extra dependencies). ``version`` becomes :attr:`ProjectInfo.version`, as
    1.x passed it to the generated ``main.py``.

    :param config: Project config mapping
    :param package_manager: Override for the config's package manager
    :param template: Override for the preset's base template
    :param preset: Override for the config's preset
    :param legacy_dependencies: Dependency list to keep leftovers from;
        defaults to the config's ``all_dependencies``
    :return: The spec
    :raises SpecError: If the config is invalid or has no project name
    """
    try:
        normalized = normalize_project_config(dict(config))
    except ConfigSchemaError as e:
        raise SpecError(str(e)) from e

    name = normalized.get("project_name")
    if not name or not isinstance(name, str):
        raise SpecError("Project configuration is missing 'project_name'.")

    strategist = PresetLayoutStrategist(preset or normalized.get("architecture_preset"))

    features: Dict[str, FeatureValue] = {}
    for axis in FeatureAxis:
        key = str(axis)
        value = normalized.get(key)
        if axis in MULTI_SELECT_AXES:
            features[key] = tuple(value or ())
        elif axis == FeatureAxis.DATABASE:
            features[key] = str((value or {}).get("type", NONE_CHOICE))
        else:
            features[key] = str(value or NONE_CHOICE)
    features[DEPLOYMENT_KEY] = tuple(normalized.get(DEPLOYMENT_KEY) or ())

    # Imported here: the dependency module needs the catalog-backed collector,
    # which the spec dataclasses themselves do not.
    from fastapi_fastkit.generation.dependencies import (
        legacy_leftovers,
        sanitized_custom_packages,
    )

    custom = sanitized_custom_packages(normalized.get("custom_packages") or [])
    manager = (
        package_manager
        or normalized.get("package_manager")
        or settings.DEFAULT_PACKAGE_MANAGER
    )
    legacy = (
        list(legacy_dependencies)
        if legacy_dependencies is not None
        else list(normalized.get("all_dependencies") or [])
    )

    spec = GenerationSpec(
        project=ProjectInfo(
            name=name,
            author=str(normalized.get("author") or ""),
            author_email=str(normalized.get("author_email") or ""),
            description=str(normalized.get("description") or ""),
            version=_config_version(normalized.get("version")),
        ),
        template=template or strategist.base_template,
        preset=strategist.preset_id,
        features=features,
        dependency_files="generated",
        package_manager=str(manager),
        custom_packages=tuple(custom),
    )
    leftovers = legacy_leftovers(spec, legacy)
    return replace(spec, extra_dependencies=tuple(leftovers)) if leftovers else spec


__all__ = [
    "DEPLOYMENT_KEY",
    "FeatureValue",
    "GenerationMode",
    "GenerationSpec",
    "ProjectInfo",
    "SpecError",
    "feature_keys",
    "is_template_name",
    "spec_from_config",
    "validate_spec",
]
