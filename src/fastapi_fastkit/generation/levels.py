# --------------------------------------------------------------------------
# Levels and templates -> generation specs.
#
# A person picks a level (``hello`` ... ``production``) or a bundled
# template, and for levels with a preset a database and feature answers.
# ``ProjectChoice`` holds those picks; ``choice_spec`` turns them into the
# ``GenerationSpec`` ``generate`` writes. The CLI dialogue, the CLI flags,
# ``--config`` files with a ``level`` / ``template`` key and the browser
# page all go through this module, so they produce the same project for the
# same picks.
#
# Untouched preset levels are generated in template mode (the template as
# shipped, its preset recorded); a database, a changed feature, an extra
# package or a level bundle (``production``) switch to features mode.
#
# This module imports only the catalog and the generation layer: it runs
# in the browser build too.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from fastapi_fastkit.catalog import Axis, Catalog, Level, evaluate, load_catalog
from fastapi_fastkit.generation.errors import ChoiceError, SpecError
from fastapi_fastkit.generation.spec import (
    DEPLOYMENT_KEY,
    FeatureValue,
    GenerationSpec,
    ProjectInfo,
    config_value_is_set,
    default_template_root,
    feature_keys,
    is_choice_config,
    is_template_name,
    normalized_config,
    validate_spec,
    without_unset_choice_keys,
)

#: The ``None`` choice every axis ends with.
_NONE = "None"

#: The database axis id; it is chosen on its own, never as a feature.
_DATABASE = "database"

#: Config keys naming an architecture preset (``preset`` is the alias the
#: project metadata uses).
_PRESET_KEYS = ("architecture_preset", "preset")


@dataclass(frozen=True)
class ProjectChoice:
    """What a person picked: a level or a template, plus their answers."""

    project: ProjectInfo
    #: Level id; exactly one of ``level`` and ``template`` is set.
    level: Optional[str] = None
    #: Bundled template id, copied as it is.
    template: Optional[str] = None
    #: Database option id; ``None`` means the level's default.
    database: Optional[str] = None
    #: Explicit feature answers: any subset of ``feature_keys()`` except
    #: ``"database"``. Unanswered axes keep the level's default.
    features: Optional[Mapping[str, FeatureValue]] = None
    package_manager: str = "uv"
    custom_packages: tuple[str, ...] = ()


def _catalog() -> Catalog:
    return load_catalog()


def level_ids() -> tuple[str, ...]:
    """Ids of every level, in catalog (ladder) order."""
    return tuple(level.id for level in _catalog().levels)


def _level(level_id: Optional[str]) -> Level:
    try:
        return _catalog().level(str(level_id))
    except KeyError:
        raise ChoiceError(
            f"Unknown level '{level_id}'. Allowed values: {', '.join(level_ids())}"
        ) from None


def _preset_level(level_id: str) -> Level:
    level = _level(level_id)
    if level.preset is None:
        raise ChoiceError(
            f"Level '{level.id}' copies the template '{level.template}' and has "
            "no feature selection."
        )
    return level


def database_choices(level_id: str) -> tuple[str, ...]:
    """
    Database options a level offers, ``None`` included; ``()`` for a level
    without a database question (``hello``).

    :raises ChoiceError: For an unknown level
    """
    if not _level(level_id).asks_database:
        return ()
    return _catalog().axis(_DATABASE).choice_ids


def default_database(level_id: str) -> str:
    """
    The database a level uses when nobody chooses one: the level bundle's,
    else the database axis default (``None``).

    :raises ChoiceError: For an unknown level
    """
    bundled = _level(level_id).bundle.get(_DATABASE)
    if isinstance(bundled, str):
        return bundled
    return _catalog().axis(_DATABASE).default


def _no_database(level: Level) -> ChoiceError:
    return ChoiceError(
        f"Level '{level.id}' has no database option; choose 'single-file' or a "
        "later level."
    )


def _no_features(level: Level) -> ChoiceError:
    return ChoiceError(
        f"Level '{level.id}' takes no feature selections or extra packages; "
        "choose 'single-file' or a later level."
    )


def _unknown_database(database: str, level_id: str) -> ChoiceError:
    allowed = database_choices(level_id) or (_NONE,)
    return ChoiceError(
        f"Unknown database '{database}'. Allowed values: {', '.join(allowed)}"
    )


def _is_sql(catalog: Catalog, database: str) -> bool:
    return "sql" in catalog.axis(_DATABASE).option(database).tags


def default_selection(
    level_id: str, database: Optional[str] = None
) -> dict[str, FeatureValue]:
    """
    The selection a preset level gives without any answer.

    Every axis (``deployment`` included) starts at its catalog default
    (multi axes empty), then the level bundle applies, then ``database``
    when given. A bundled migration tool is dropped (``"None"``) when the
    database is not a SQL one.

    :param level_id: A level with a preset
    :param database: Database option id; ``None`` keeps the level's
    :return: ``{axis id: choice id, or a tuple of ids on multi axes}``
    :raises ChoiceError: For an unknown level, a template level or an
        unknown database
    """
    catalog = _catalog()
    level = _preset_level(level_id)
    selection: dict[str, FeatureValue] = {
        axis.id: () if axis.multi else axis.default for axis in catalog.axes
    }
    for axis_id, value in level.bundle.items():
        selection[axis_id] = tuple(value) if isinstance(value, tuple) else value
    if database is not None:
        if database not in catalog.axis(_DATABASE).choice_ids:
            raise _unknown_database(database, level.id)
        selection[_DATABASE] = database
    if "migrations" in level.bundle and not _is_sql(catalog, str(selection[_DATABASE])):
        selection["migrations"] = _NONE
    return selection


def _multi_value(axis: Axis, value: Any) -> tuple[str, ...]:
    """A multi-axis answer as a tuple in catalog order, ``None`` dropped.

    Values the axis does not know are kept (after the known ones) so spec
    validation reports them.
    """
    items = [value] if isinstance(value, str) else list(value or ())
    chosen = [item for item in items if item != _NONE]
    known = tuple(choice for choice in axis.choice_ids if choice in chosen)
    unknown = tuple(dict.fromkeys(item for item in chosen if item not in known))
    return known + unknown


def _check_feature_keys(features: Mapping[str, Any]) -> None:
    allowed = [key for key in feature_keys() if key != _DATABASE]
    for key in features:
        if key == _DATABASE:
            raise ChoiceError(
                "Set the database with the database choice, not as a feature."
            )
        if key not in allowed:
            raise ChoiceError(f"Unknown feature '{key}'. Allowed: {', '.join(allowed)}")


def raw_selection(choice: ProjectChoice) -> dict[str, FeatureValue]:
    """
    The selection a level choice asks for, before the catalog rules:
    :func:`default_selection` with the explicit answers applied. An explicit
    ``migrations`` answer wins over the SQL adjustment. Multi axes are
    tuples in catalog order.

    Evaluate it with :func:`fastapi_fastkit.catalog.evaluate` and a
    translated catalog to get the rule errors and notes in another
    language (the browser page does).

    A template choice or a template level has no selection (``{}``).

    :raises ChoiceError: For an unknown level, database or feature key
    """
    if choice.template is not None and choice.level is None:
        return {}
    level = _level(choice.level)
    if level.preset is None:
        return {}
    catalog = _catalog()
    selection = default_selection(level.id, choice.database)
    answers = choice.features or {}
    _check_feature_keys(answers)
    for key, value in answers.items():
        axis = catalog.axis(key)
        selection[key] = _multi_value(axis, value) if axis.multi else value
    for axis in catalog.axes:
        if axis.multi:
            selection[axis.id] = _multi_value(axis, selection[axis.id])
    return selection


def effective_selection(choice: ProjectChoice) -> dict[str, FeatureValue]:
    """
    The selection a level choice generates: :func:`raw_selection` with the
    catalog's ``implies`` rules resolved (``docker-compose`` adds
    ``Docker``). Multi axes are tuples in catalog order.

    A template choice or a template level has no selection (``{}``).

    :raises ChoiceError: For an unknown level, database or feature key, or
        when a catalog ``requires`` rule fails (the rule messages joined by
        ``" | "``)
    """
    selection = raw_selection(choice)
    if not selection:
        return {}
    catalog = _catalog()
    outcome = evaluate(selection, catalog)
    if outcome.errors:
        raise ChoiceError(" | ".join(outcome.errors))
    for axis_id, implied in outcome.implied.items():
        axis = catalog.axis(axis_id)
        if axis.multi:
            current = selection[axis_id]
            assert isinstance(current, tuple)
            selection[axis_id] = _multi_value(axis, current + implied)
        else:
            selection[axis_id] = implied[-1]
    return selection


def _same_selection(
    first: Mapping[str, FeatureValue], second: Mapping[str, FeatureValue]
) -> bool:
    """Equal selections, multi axes compared as sets."""

    def comparable(value: FeatureValue) -> Any:
        return frozenset(value) if isinstance(value, tuple) else value

    return first.keys() == second.keys() and all(
        comparable(first[key]) == comparable(second[key]) for key in first
    )


def uses_template_mode(choice: ProjectChoice) -> bool:
    """
    Whether the choice copies a template as shipped.

    True for a template, a template level (``hello``) and an untouched
    preset level: no bundle, no database, no extra package and a selection
    equal to the level's default. Anything else is features mode.

    :raises ChoiceError: As :func:`effective_selection`
    """
    if choice.template is not None and choice.level is None:
        return True
    level = _level(choice.level)
    if level.preset is None:
        return True
    if level.bundle or choice.custom_packages:
        return False
    effective = effective_selection(choice)
    if effective[_DATABASE] != _NONE:
        return False
    return _same_selection(effective, default_selection(level.id))


def selection_notes(choice: ProjectChoice) -> tuple[str, ...]:
    """
    The catalog's informational notes for the choice's selection
    (``()`` in template mode).

    :raises ChoiceError: As :func:`effective_selection`
    """
    if uses_template_mode(choice):
        return ()
    return tuple(evaluate(effective_selection(choice), _catalog()).notes)


def _is_unset(value: Any) -> bool:
    """A database / feature answer that selects nothing."""
    if value is None or value == _NONE:
        return True
    if isinstance(value, (list, tuple)):
        return all(item == _NONE for item in value)
    return False


def _checked(spec: GenerationSpec, template_root: str) -> GenerationSpec:
    try:
        validate_spec(spec, template_root)
    except SpecError as e:
        raise ChoiceError(str(e)) from e
    return spec


def choice_spec(
    choice: ProjectChoice, *, template_root: Optional[str] = None
) -> GenerationSpec:
    """
    The validated generation spec of a choice.

    :param choice: The level or template choice
    :param template_root: Directory holding the templates (default: the
        bundled ones)
    :return: A template-mode spec for a template, a template level or an
        untouched preset level; a features-mode spec otherwise
    :raises ChoiceError: When the choice cannot be generated; the message
        says which pick to change
    """
    root = template_root or default_template_root()
    if choice.level is not None and choice.template is not None:
        raise ChoiceError("Choose a level or a template, not both.")
    if choice.level is None and choice.template is None:
        raise ChoiceError("Choose a level or a template.")

    if choice.template is not None:
        if not is_template_name(root, choice.template):
            raise ChoiceError(f"Template '{choice.template}' does not exist.")
        if not _is_unset(choice.database) or choice.features or choice.custom_packages:
            raise ChoiceError(
                "A template is copied as it is: database, feature and extra "
                "package selections apply to levels."
            )
        return _checked(
            GenerationSpec(
                project=choice.project,
                template=choice.template,
                package_manager=choice.package_manager,
            ),
            root,
        )

    level = _level(choice.level)
    if level.preset is None:
        assert level.template is not None
        if not _is_unset(choice.database):
            raise _no_database(level)
        if choice.features or choice.custom_packages:
            raise _no_features(level)
        return _checked(
            GenerationSpec(
                project=choice.project,
                template=level.template,
                package_manager=choice.package_manager,
                level=level.id,
            ),
            root,
        )

    if choice.database is not None and choice.database not in database_choices(
        level.id
    ):
        raise _unknown_database(choice.database, level.id)
    _check_feature_keys(choice.features or {})
    template = _catalog().preset(level.preset).template
    if uses_template_mode(choice):
        spec = GenerationSpec(
            project=choice.project,
            template=template,
            preset=level.preset,
            package_manager=choice.package_manager,
            level=level.id,
        )
    else:
        spec = GenerationSpec(
            project=choice.project,
            template=template,
            preset=level.preset,
            features=effective_selection(choice),
            dependency_files="generated",
            package_manager=choice.package_manager,
            custom_packages=tuple(choice.custom_packages),
            level=level.id,
        )
    return _checked(spec, root)


def _project_keys(choice: ProjectChoice) -> dict[str, Any]:
    project = choice.project
    keys: dict[str, Any] = {
        "project_name": project.name,
        "author": project.author,
        "author_email": project.author_email,
        "description": project.description,
        "package_manager": choice.package_manager,
    }
    if project.version:
        keys["version"] = project.version
    return keys


def choice_to_config(choice: ProjectChoice) -> dict[str, Any]:
    """
    The 2.0 config file content for a choice (``--save-config``).

    A template choice writes ``template`` and the project keys; a level
    choice writes ``level`` and, for a preset level, the whole effective
    selection (database, every feature axis, ``deployment``) and the extra
    packages, so a replay does not depend on later default changes.

    :raises ChoiceError: As :func:`effective_selection`
    """
    if choice.template is not None and choice.level is None:
        return {"template": choice.template, **_project_keys(choice)}
    config: dict[str, Any] = {"level": choice.level, **_project_keys(choice)}
    selection = effective_selection(choice)
    for key, value in selection.items():
        config[key] = list(value) if isinstance(value, tuple) else value
    if selection:
        config["custom_packages"] = list(choice.custom_packages)
    return config


def _present_axes(config: Mapping[str, Any]) -> dict[str, Any]:
    """Axis keys a config sets (a ``null`` value counts as absent)."""
    return {
        key: config[key]
        for key in feature_keys()
        if key in config and config[key] is not None
    }


def _answer_is_unset(value: Any) -> bool:
    if isinstance(value, Mapping):
        value = value.get("type")
    return _is_unset(value)


def _config_version(value: Any) -> str:
    if value is None or value == "":
        return ""
    return str(value)


def dropped_dependencies_warning(config: Mapping[str, Any]) -> Optional[str]:
    """
    The warning for a 2.0 config that also carries a 1.x ``all_dependencies``
    list, which :func:`choice_from_config` ignores; ``None`` when there is
    nothing to say (no level / template, or an empty list).
    """
    if not is_choice_config(config) or not config.get("all_dependencies"):
        return None
    return (
        "Ignoring 'all_dependencies': a config with 'level' or 'template' gets "
        "its packages from the level, its features and 'custom_packages'."
    )


def choice_from_config(
    config: Mapping[str, Any], *, package_manager: Optional[str] = None
) -> ProjectChoice:
    """
    Read a 2.0 config (``level`` or ``template`` key) into a choice.

    For a preset level every axis the config sets is an answer (``"None"``
    included, so a bundled feature the user removed stays removed);
    ``database`` comes from its own key. A template config and a template
    level take no selections: axes holding ``"None"`` / ``[]`` are allowed,
    anything else is an error. ``architecture_preset`` / ``preset`` must
    name the level's preset (aliases resolved). ``base_template``,
    ``architecture_preset_description`` and ``all_dependencies`` are
    ignored.

    :param config: Config mapping, as loaded from the file
    :param package_manager: Override for the config's package manager
    :raises SpecError: When ``project_name`` is missing
    :raises ChoiceError: When the config is invalid
    """
    # null / empty values count as absent, for the dispatch and the conflict
    # check alike.
    config = without_unset_choice_keys(config)
    has_level = config_value_is_set(config, "level")
    has_template = config_value_is_set(config, "template")
    if has_level and has_template:
        raise ChoiceError("A config can set 'level' or 'template', not both.")
    if not has_level and not has_template:
        raise ChoiceError("A config needs a 'level' or a 'template' value.")

    catalog = _catalog()
    present = _present_axes(config)
    explicit = {
        key: value for key, value in present.items() if not _answer_is_unset(value)
    }
    preset_value = next(
        (config[key] for key in _PRESET_KEYS if config.get(key) is not None), None
    )
    custom = config.get("custom_packages") or []

    level: Optional[Level] = None
    template: Optional[str] = None
    to_validate = dict(config)
    if has_template:
        template = config["template"]
        if not isinstance(template, str) or not template:
            raise ChoiceError("The config's 'template' must be a template name.")
        if explicit or preset_value is not None or custom:
            raise ChoiceError(
                "A config with 'template' takes no feature selections or "
                "architecture_preset; use 'level' for those."
            )
    else:
        level = _level(config["level"])
        if level.preset is None:
            if _DATABASE in explicit:
                raise _no_database(level)
            if explicit or custom:
                raise _no_features(level)
        else:
            # The rules are checked on the selection the level generates,
            # not on the answers alone (production's database is bundled).
            raw_database = present.get(_DATABASE)
            if isinstance(raw_database, Mapping):
                raw_database = raw_database.get("type")
            defaults = default_selection(
                level.id, raw_database if isinstance(raw_database, str) else None
            )
            for key, value in defaults.items():
                to_validate.setdefault(
                    key, list(value) if isinstance(value, tuple) else value
                )
        if preset_value is not None:
            try:
                resolved = catalog.resolve_preset(str(preset_value)).id
            except KeyError:
                resolved = None
            if resolved is None or resolved != level.preset:
                raise ChoiceError(
                    f"The config sets level '{level.id}' (preset "
                    f"'{level.preset or _NONE}') and architecture_preset "
                    f"'{preset_value}'. Remove architecture_preset."
                )

    try:
        normalized = normalized_config(to_validate)
    except SpecError as e:
        raise ChoiceError(str(e)) from e

    name = normalized.get("project_name")
    if not name or not isinstance(name, str):
        raise SpecError("Project configuration is missing 'project_name'.")

    project = ProjectInfo(
        name=name,
        author=str(normalized.get("author") or ""),
        author_email=str(normalized.get("author_email") or ""),
        description=str(normalized.get("description") or ""),
        version=_config_version(normalized.get("version")),
    )
    manager = str(
        package_manager
        or normalized.get("package_manager")
        or ProjectChoice.package_manager
    )
    if template is not None:
        return ProjectChoice(
            project=project, template=template, package_manager=manager
        )

    assert level is not None
    database: Optional[str] = None
    features: dict[str, FeatureValue] = {}
    if level.preset is not None:
        if _DATABASE in present:
            database = str(normalized[_DATABASE]["type"])
        for key in present:
            if key == _DATABASE:
                continue
            value = normalized[key]
            features[key] = tuple(value) if isinstance(value, list) else str(value)
    return ProjectChoice(
        project=project,
        level=level.id,
        database=database,
        features=features or None,
        package_manager=manager,
        custom_packages=tuple(normalized.get("custom_packages") or ()),
    )


__all__ = [
    "DEPLOYMENT_KEY",
    "ChoiceError",
    "ProjectChoice",
    "choice_from_config",
    "choice_spec",
    "choice_to_config",
    "database_choices",
    "default_database",
    "default_selection",
    "dropped_dependencies_warning",
    "effective_selection",
    "level_ids",
    "raw_selection",
    "selection_notes",
    "uses_template_mode",
]
