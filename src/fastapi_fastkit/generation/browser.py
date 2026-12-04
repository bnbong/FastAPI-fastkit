# --------------------------------------------------------------------------
# The web generator page's Python side.
#
# The documentation site's web generator runs this module under Pyodide:
# it turns the page's form into a ``ProjectChoice`` (the same object the
# CLI flags and the guided dialogue produce), reports problems and rule
# feedback in the page language, lists the files ``plan`` expects, builds
# the equivalent ``fastkit init`` command line and generates the project
# into a deterministic zip.
#
# Standard library, the catalog and the generation layer only (no click,
# rich or subprocess calls), so it runs in the browser. Not exported from
# ``fastapi_fastkit.generation``, which keeps that import light.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import json
import os
import re
import shlex
import shutil
import stat
import tempfile
import time
import zipfile
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Any, Callable, Iterable, Literal, Mapping, Optional, Sequence

from fastapi_fastkit import __version__
from fastapi_fastkit.catalog import LANGUAGES, Axis, Catalog, evaluate, load_catalog
from fastapi_fastkit.generation.dependencies import choice_dependency_conflict
from fastapi_fastkit.generation.errors import ChoiceError, GenerationError
from fastapi_fastkit.generation.guide import (
    Environment,
    FeatureSection,
    Step,
    feature_sections,
    next_steps,
)
from fastapi_fastkit.generation.levels import (
    ProjectChoice,
    choice_spec,
    database_choices,
    default_database,
    default_selection,
    effective_selection,
    raw_selection,
    uses_template_mode,
)
from fastapi_fastkit.generation.pipeline import generate, plan
from fastapi_fastkit.generation.secrets import SecretFactory
from fastapi_fastkit.generation.spec import FeatureValue, ProjectInfo
from fastapi_fastkit.utils.filemodes import is_executable_path
from fastapi_fastkit.utils.validation import (
    project_name_problem,
    validate_email_format,
    validate_package_name,
)

#: Version of the form object the page sends (``form["schema"]``).
FORM_SCHEMA = 1

#: Web-only input limits (characters; counts for ``extra_packages``). They
#: are stricter than the CLI, never looser.
LIMITS: dict[str, int] = {
    "project_name": 64,
    "author": 200,
    "author_email": 254,
    "description": 500,
    "extra_packages": 20,
    "extra_package": 100,
}

#: Every key a form may have.
FORM_KEYS: tuple[str, ...] = (
    "schema",
    "project_name",
    "level",
    "database",
    "customise",
    "features",
    "package_manager",
    "author",
    "author_email",
    "description",
    "extra_packages",
)

#: The database axis; the form sets it with ``database``, not as a feature.
_DATABASE = "database"

#: The file holding the generated secret.
_ENV_FILE = ".env"

#: Values a POSIX shell (bash, zsh) takes as they are. ``%`` is left out
#: although POSIX shells do not care, so the line never looks like a cmd
#: variable.
_BARE_VALUE = re.compile(r"[A-Za-z0-9_@+=:,./-]+")

#: Characters a double-quoted value cannot carry as they are in bash and
#: zsh (expansion, escapes, history).
_NOT_IN_DOUBLE_QUOTES = frozenset('"$`\\!')

#: Values PowerShell passes on as they are: no ``@`` (splatting), ``,``
#: (array), ``$``, backtick, quotes, ``;``, ``&``, ``|``, redirections,
#: parentheses, braces, ``#`` or ``%``.
_BARE_POWERSHELL_VALUE = re.compile(r"[A-Za-z0-9_+=:./-]+")

#: Characters PowerShell reads as a single quote; doubled inside a
#: single-quoted string.
_POWERSHELL_SINGLE_QUOTES = frozenset("'‘’‚‛")

#: A Windows drive prefix (``C:``) at the start of a zip entry name.
_DRIVE = re.compile(r"^[A-Za-z]:")

#: Zip timestamp: ``(year, month, day, hour, minute, second)``.
DateTime = tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class FormProblem:
    """One problem with a form field; the page shows it in its language."""

    #: Form key (``project_name``, ``level``, ``features``, ...; ``form``
    #: for the form as a whole).
    field: str
    #: ``empty``, ``characters``, ``digit``, ``keyword``, ``too_long``,
    #: ``type``, ``schema``, ``unknown_field``, ``unknown_level``,
    #: ``unknown_database``, ``unknown_axis``, ``unknown_option``,
    #: ``unknown_package_manager``, ``not_offered``, ``email``, ``package``,
    #: ``too_many``, ``dependency`` (the project name is also the name of
    #: one of its dependencies; ``params``: ``name``, ``package``).
    code: str
    #: Values for the message placeholders (``max``, ``package``, ...).
    params: Mapping[str, str] = dataclass_field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """The problem as JSON-ready data."""
        return {"field": self.field, "code": self.code, "params": dict(self.params)}


class FormError(ValueError):
    """A form that cannot become a project choice; ``problems`` says why."""

    def __init__(self, problems: Iterable[FormProblem]) -> None:
        self.problems: tuple[FormProblem, ...] = tuple(problems)
        super().__init__(
            "; ".join(f"{problem.field}: {problem.code}" for problem in self.problems)
        )


def _language(lang: str) -> str:
    """A catalog language; anything unknown reads as English."""
    return lang if lang in LANGUAGES else "en"


def _json_value(value: FeatureValue) -> Any:
    return list(value) if isinstance(value, tuple) else value


def _json_selection(selection: Mapping[str, FeatureValue]) -> dict[str, Any]:
    return {key: _json_value(value) for key, value in selection.items()}


def _form_axes(catalog: Catalog) -> tuple[Axis, ...]:
    """The axes the form asks: feature axes except the database, then
    ``deployment`` (catalog order)."""
    return tuple(axis for axis in catalog.axes if axis.id != _DATABASE)


# ------------------------------------------------------------------
# Form model
# ------------------------------------------------------------------


def form_model(lang: str = "en") -> dict[str, Any]:
    """
    Everything the page needs to draw the form before Python is loaded
    (the docs build writes it to ``model-<lang>.json``).

    :param lang: Catalog language for labels and descriptions
    :return: JSON-ready mapping (see the stage-5 notes for its keys)
    """
    catalog = load_catalog(_language(lang))
    database_axis = catalog.axis(_DATABASE)
    preset_levels = [level for level in catalog.levels if level.preset is not None]
    return {
        "schema": FORM_SCHEMA,
        "lang": catalog.lang,
        "fastkit_version": __version__,
        "defaults": {
            "level": catalog.defaults.level,
            "package_manager": catalog.defaults.package_manager,
        },
        "limits": dict(LIMITS),
        "levels": [
            {
                "id": level.id,
                "label": level.label,
                "description": level.description,
                "asks_database": level.asks_database,
                "has_features": level.preset is not None,
                "default_database": (
                    default_database(level.id) if level.asks_database else None
                ),
            }
            for level in catalog.levels
        ],
        "databases": [
            {
                "id": option.id,
                "label": option.label,
                "summary": option.summary,
                "sql": "sql" in option.tags,
            }
            for option in database_axis.options
        ],
        "axes": [
            {
                "id": axis.id,
                "label": axis.label,
                "description": axis.description,
                "multi": axis.multi,
                "options": [
                    {"id": option.id, "label": option.label, "summary": option.summary}
                    for option in axis.offered
                ],
                "none": axis.options[-1].id,
                "none_label": axis.options[-1].label,
            }
            for axis in _form_axes(catalog)
        ],
        "defaults_by": {
            level.id: {
                database: {
                    key: _json_value(value)
                    for key, value in default_selection(level.id, database).items()
                    if key != _DATABASE
                }
                for database in database_choices(level.id)
            }
            for level in preset_levels
        },
        "package_managers": [
            {"id": manager.id, "description": manager.description}
            for manager in catalog.package_managers
        ],
        "guide": {
            "next_steps": catalog.guide["next_steps"],
            "same_in_readme": catalog.guide["same_in_readme"],
        },
    }


# ------------------------------------------------------------------
# Form -> choice
# ------------------------------------------------------------------


class _Problems:
    """Collects problems while a form is read."""

    def __init__(self) -> None:
        self.items: list[FormProblem] = []

    def add(self, field: str, code: str, /, **params: str) -> None:
        self.items.append(FormProblem(field, code, params))


def _text(
    form: Mapping[str, Any], key: str, problems: _Problems, *, strip: bool = True
) -> Optional[str]:
    """A string field ("" when missing or null); ``None`` after a problem."""
    value = form.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        problems.add(key, "type", expected="string")
        return None
    text = value.strip() if strip else value
    if len(text) > LIMITS[key]:
        problems.add(key, "too_long", max=str(LIMITS[key]))
        return None
    return text


def _project_name(form: Mapping[str, Any], problems: _Problems) -> str:
    """The name as given (the CLI uses ``--project-name`` verbatim)."""
    value = form.get("project_name")
    if value is None:
        value = ""
    if not isinstance(value, str):
        problems.add("project_name", "type", expected="string")
        return ""
    problem = project_name_problem(value)
    if problem is not None:
        problems.add("project_name", problem, name=value)
    elif len(value) > LIMITS["project_name"]:
        problems.add("project_name", "too_long", max=str(LIMITS["project_name"]))
    return value


def _is_unset(value: Any) -> bool:
    if value is None or value == "None":
        return True
    if isinstance(value, (list, tuple)):
        return all(item == "None" for item in value)
    return False


def _database(
    form: Mapping[str, Any], level_id: Optional[str], problems: _Problems
) -> Optional[str]:
    value = form.get("database")
    if value is None:
        return None
    if not isinstance(value, str):
        problems.add("database", "type", expected="string")
        return None
    if level_id is None:
        return None
    choices = database_choices(level_id)
    if not choices:
        if value != "None":
            problems.add("database", "not_offered", level=level_id)
        return None
    if value not in choices:
        problems.add("database", "unknown_database", database=value)
        return None
    return value


def _axis_answer(axis: Axis, value: Any, problems: _Problems) -> Optional[FeatureValue]:
    """One feature answer in selection form; ``None`` after a problem."""
    if axis.multi:
        items = [value] if isinstance(value, str) else value
        if not isinstance(items, (list, tuple)) or not all(
            isinstance(item, str) for item in items
        ):
            problems.add("features", "type", axis=axis.id, expected="list")
            return None
        unknown = [item for item in items if item not in axis.choice_ids]
        for item in dict.fromkeys(unknown):
            problems.add("features", "unknown_option", axis=axis.id, option=item)
        if unknown:
            return None
        none_id = axis.options[-1].id
        return tuple(
            choice
            for choice in axis.choice_ids
            if choice in items and choice != none_id
        )
    if not isinstance(value, str):
        problems.add("features", "type", axis=axis.id, expected="string")
        return None
    if value not in axis.choice_ids:
        problems.add("features", "unknown_option", axis=axis.id, option=value)
        return None
    return value


def _features(
    form: Mapping[str, Any],
    catalog: Catalog,
    level_id: Optional[str],
    has_features: bool,
    problems: _Problems,
) -> dict[str, FeatureValue]:
    raw = form.get("features")
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        problems.add("features", "type", expected="object")
        return {}
    if level_id is None:
        return {}
    if not has_features:
        if any(not _is_unset(value) for value in raw.values()):
            problems.add("features", "not_offered", level=level_id)
        return {}
    allowed = {axis.id: axis for axis in _form_axes(catalog)}
    answers: dict[str, FeatureValue] = {}
    for key, value in raw.items():
        axis = allowed.get(key) if isinstance(key, str) else None
        if axis is None:
            problems.add("features", "unknown_axis", axis=str(key))
            continue
        answer = _axis_answer(axis, value, problems)
        if answer is not None:
            answers[axis.id] = answer
    return answers


def _package_manager(
    form: Mapping[str, Any], catalog: Catalog, problems: _Problems
) -> str:
    default = catalog.defaults.package_manager
    value = form.get("package_manager")
    if value is None:
        return default
    known = [manager.id for manager in catalog.package_managers]
    if not isinstance(value, str):
        problems.add("package_manager", "type", expected="string")
    elif value not in known:
        problems.add(
            "package_manager", "unknown_package_manager", package_manager=value
        )
    else:
        return value
    return default


def _has_space_or_control(text: str) -> bool:
    """Whitespace (any kind) or a non-printable character anywhere."""
    return any(char.isspace() or not char.isprintable() for char in text)


def _extra_packages(
    form: Mapping[str, Any],
    level_id: Optional[str],
    has_features: bool,
    problems: _Problems,
) -> tuple[str, ...]:
    """Stripped, empty entries dropped, duplicates (any case) removed."""
    raw = form.get("extra_packages")
    if raw is None:
        return ()
    if not isinstance(raw, (list, tuple)) or not all(
        isinstance(item, str) for item in raw
    ):
        problems.add("extra_packages", "type", expected="list")
        return ()
    packages: dict[str, str] = {}
    for item in raw:
        package = item.strip()
        if package:
            packages.setdefault(package.lower(), package)
    chosen = tuple(packages.values())
    if not chosen:
        return ()
    if level_id is not None and not has_features:
        problems.add("extra_packages", "not_offered", level=level_id)
        return ()
    if len(chosen) > LIMITS["extra_packages"]:
        problems.add("extra_packages", "too_many", max=str(LIMITS["extra_packages"]))
    for package in chosen:
        if len(package) > LIMITS["extra_package"]:
            problems.add(
                "extra_packages",
                "too_long",
                max=str(LIMITS["extra_package"]),
                package=package,
            )
        elif _has_space_or_control(package) or not validate_package_name(package):
            # The shared validator checks only the name part; a newline
            # after a version specifier would add a line to the
            # dependency files.
            problems.add("extra_packages", "package", package=package)
    return chosen


def choice_from_form(form: Mapping[str, Any]) -> ProjectChoice:
    """
    Read the page's form into a level choice.

    With ``customise`` false the form means the CLI's "No" to the customise
    question: no feature answers, the default package manager, an empty
    identity and no extra packages (those fields are then ignored, not
    checked).

    :param form: The form object (see :data:`FORM_KEYS`)
    :return: The choice ``fastkit init`` gets from :func:`command_line`
    :raises FormError: With every problem found
    """
    if not isinstance(form, Mapping):
        raise FormError([FormProblem("form", "type", {"expected": "object"})])
    problems = _Problems()
    catalog = load_catalog()
    for key in form:
        if key not in FORM_KEYS:
            problems.add(str(key), "unknown_field", field=str(key))
    schema = form.get("schema", FORM_SCHEMA)
    if type(schema) is not int or schema != FORM_SCHEMA:
        problems.add("schema", "schema", expected=str(FORM_SCHEMA))

    name = _project_name(form, problems)

    level_value = form.get("level")
    level_id: Optional[str] = None
    has_features = False
    if level_value is None:
        level_value = catalog.defaults.level
    if not isinstance(level_value, str):
        problems.add("level", "type", expected="string")
    elif level_value not in [level.id for level in catalog.levels]:
        problems.add("level", "unknown_level", level=level_value)
    else:
        level_id = level_value
        has_features = catalog.level(level_id).preset is not None

    database = _database(form, level_id, problems)

    customise = form.get("customise", False)
    if customise is None:
        customise = False
    if not isinstance(customise, bool):
        problems.add("customise", "type", expected="boolean")
        customise = False

    features: dict[str, FeatureValue] = {}
    package_manager = catalog.defaults.package_manager
    author: Optional[str] = ""
    author_email: Optional[str] = ""
    description: Optional[str] = ""
    extra: tuple[str, ...] = ()
    if customise:
        features = _features(form, catalog, level_id, has_features, problems)
        package_manager = _package_manager(form, catalog, problems)
        author = _text(form, "author", problems)
        author_email = _text(form, "author_email", problems)
        if author_email and not validate_email_format(author_email):
            problems.add("author_email", "email", email=author_email)
        description = _text(form, "description", problems)
        extra = _extra_packages(form, level_id, has_features, problems)

    if problems.items:
        raise FormError(problems.items)
    choice = ProjectChoice(
        project=ProjectInfo(
            name=name,
            author=author or "",
            author_email=author_email or "",
            description=description or "",
        ),
        level=level_id,
        database=database,
        features=features or None,
        package_manager=package_manager,
        custom_packages=extra,
    )
    try:
        conflict = choice_dependency_conflict(choice)
    except ChoiceError:
        # A selection the rules reject: check_form reports it.
        conflict = None
    if conflict is not None:
        raise FormError(
            [
                FormProblem(
                    "project_name", "dependency", {"name": name, "package": conflict}
                )
            ]
        )
    return choice


# ------------------------------------------------------------------
# Command line
# ------------------------------------------------------------------


def _comparable(value: FeatureValue) -> Any:
    return frozenset(value) if isinstance(value, tuple) else value


def _flag_value(axis: Axis, value: FeatureValue) -> str:
    if isinstance(value, tuple):
        return ",".join(value) if value else axis.options[-1].id
    return value


def command_line(choice: ProjectChoice) -> list[str]:
    """
    The ``fastkit init`` arguments (after ``fastkit``) that create the same
    project with ``--no-venv``.

    ``--database`` appears when it differs from the level's default, one
    ``--feature`` per axis whose answer differs from the level's default
    selection (catalog order), ``--author`` / ``--author-email`` /
    ``--description`` only when not empty; ``--package-manager`` always.

    :raises ChoiceError: For an unknown level, database or feature key
    """
    project = choice.project
    argv = ["init", "--project-name", project.name]
    if choice.template is not None and choice.level is None:
        argv += ["--template", choice.template]
        argv += ["--package-manager", choice.package_manager]
    else:
        catalog = load_catalog()
        level_id = str(choice.level)
        argv += ["--level", level_id, "--package-manager", choice.package_manager]
        if (
            database_choices(level_id)
            and choice.database is not None
            and choice.database != default_database(level_id)
        ):
            argv += ["--database", choice.database]
        selection = raw_selection(choice)
        if selection:
            defaults = default_selection(level_id, choice.database)
            for axis in _form_axes(catalog):
                value = selection[axis.id]
                if _comparable(value) != _comparable(defaults[axis.id]):
                    argv += ["--feature", f"{axis.id}={_flag_value(axis, value)}"]
        for package in choice.custom_packages:
            argv += ["--extra-package", package]
    for flag, value in (
        ("--author", project.author),
        ("--author-email", project.author_email),
        ("--description", project.description),
    ):
        if value:
            argv += [flag, value]
    return argv + ["--no-venv", "-y"]


def _quoted(value: str) -> str:
    if _BARE_VALUE.fullmatch(value):
        return value
    if not _NOT_IN_DOUBLE_QUOTES.intersection(value):
        return f'"{value}"'
    return shlex.quote(value)


def _powershell_quoted(value: str) -> str:
    if _BARE_POWERSHELL_VALUE.fullmatch(value):
        return value
    escaped = "".join(
        char * 2 if char in _POWERSHELL_SINGLE_QUOTES else char for char in value
    )
    return f"'{escaped}'"


def shell_text(argv: Sequence[str], *, windows: bool = False) -> str:
    """
    ``argv`` as one ``fastkit ...`` line to copy into a shell.

    POSIX (bash, zsh; the default): a value of letters, digits and
    ``_@+=:,./-`` stays bare; anything else is double-quoted unless it
    holds ``"``, ``$``, a backtick, ``\\`` or ``!``, which get POSIX single
    quotes (:func:`shlex.quote`).

    ``windows=True`` gives the PowerShell line: a value of letters, digits
    and ``_+=:./-`` stays bare; anything else is single-quoted, with every
    single quote (``'`` and its typographic forms) doubled. Single quotes
    expand nothing in PowerShell.
    """
    quote = _powershell_quoted if windows else _quoted
    return " ".join(["fastkit", *(quote(arg) for arg in argv)])


# ------------------------------------------------------------------
# Checking a form
# ------------------------------------------------------------------


def check_form(form: Mapping[str, Any], lang: str = "en") -> dict[str, Any]:
    """
    Everything the page shows while a person fills in the form.

    :param form: The form object
    :param lang: Language of the rule errors and notes
    :return: ``{"ok", "problems", "rule_errors", "notes", "selection",
        "implied", "template_mode", "files", "command", "command_text",
        "command_text_windows", "identity_note"}``; ``ok`` is true when the
        project can be generated; ``command_text`` is for bash / zsh,
        ``command_text_windows`` for PowerShell
    """
    catalog = load_catalog(_language(lang))
    result: dict[str, Any] = {
        "ok": False,
        "problems": [],
        "rule_errors": [],
        "notes": [],
        "selection": None,
        "implied": {},
        "template_mode": None,
        "files": [],
        "command": [],
        "command_text": "",
        "command_text_windows": "",
        "identity_note": False,
    }
    try:
        choice = choice_from_form(form)
    except FormError as e:
        result["problems"] = [problem.as_dict() for problem in e.problems]
        return result

    project = choice.project
    try:
        argv = command_line(choice)
        result["command"] = argv
        result["command_text"] = shell_text(argv)
        result["command_text_windows"] = shell_text(argv, windows=True)
        result["identity_note"] = not (project.author and project.author_email)
        selection = raw_selection(choice)
        notes: tuple[str, ...] = ()
        if selection:
            outcome = evaluate(selection, catalog)
            if outcome.errors:
                result["rule_errors"] = list(outcome.errors)
                result["selection"] = _json_selection(selection)
                return result
            result["selection"] = _json_selection(effective_selection(choice))
            result["implied"] = {
                axis_id: list(values) for axis_id, values in outcome.implied.items()
            }
            notes = outcome.notes
        template_mode = uses_template_mode(choice)
        result["template_mode"] = template_mode
        result["notes"] = [] if template_mode else list(notes)
        spec = choice_spec(choice)
        with tempfile.TemporaryDirectory(prefix="fastkit-web-") as scratch:
            files = plan(spec, os.path.join(scratch, project.name)).files
    except GenerationError as e:
        result["rule_errors"] = [str(e)]
        return result
    result["files"] = list(files)
    result["ok"] = True
    return result


# ------------------------------------------------------------------
# Zip
# ------------------------------------------------------------------


def _check_entry_name(name: str, root: str) -> None:
    """
    :raises ValueError: When ``name`` is not a safe entry under ``root``
    """
    reason = ""
    if "\0" in name:
        reason = "contains NUL"
    elif "\\" in name:
        reason = "contains a backslash"
    elif name.startswith("/"):
        reason = "is absolute"
    elif _DRIVE.match(name):
        reason = "starts with a drive letter"
    elif any(part in ("", ".", "..") for part in name.split("/")):
        reason = "has an empty, '.' or '..' segment"
    elif not root or not name.startswith(root + "/"):
        reason = f"is not inside '{root}/'"
    if reason:
        raise ValueError(f"Unsafe zip entry name {name!r}: it {reason}.")


def _zip_bytes(
    root: str,
    entries: Iterable[tuple[str, bytes]],
    *,
    date_time: Optional[DateTime] = None,
) -> bytes:
    """
    A zip of ``(relpath, content)`` entries under ``root/``, sorted by
    relpath; modes come from the name (``*.sh`` 0755, else 0644).

    :raises ValueError: For an unsafe or duplicate entry name
    """
    stamp = date_time or time.localtime()[:6]
    buffer = io.BytesIO()
    seen: set[str] = set()
    with zipfile.ZipFile(buffer, "w") as archive:
        for relpath, content in sorted(entries, key=lambda entry: entry[0]):
            name = f"{root}/{relpath}"
            _check_entry_name(name, root)
            if name in seen:
                raise ValueError(f"Duplicate zip entry name {name!r}.")
            seen.add(name)
            info = zipfile.ZipInfo(name, date_time=stamp)
            info.create_system = 3
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if is_executable_path(relpath) else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, content)
    return buffer.getvalue()


def zip_project(
    project_dir: str, root: str, *, date_time: Optional[DateTime] = None
) -> bytes:
    """
    Zip every regular file under ``project_dir`` as ``<root>/<relpath>``.

    Entries are sorted by POSIX relpath and deflated; there are no directory
    entries. Modes come from the file name, not from the file system, so
    every platform (and Pyodide's in-memory file system) gives the same zip.

    :param project_dir: The generated project
    :param root: Top-level folder inside the zip (the project name)
    :param date_time: Entry timestamp; defaults to the local time now
    :raises ValueError: For an unsafe entry name
    """
    entries: list[tuple[str, bytes]] = []
    for current, _dirs, files in os.walk(project_dir):
        for file_name in files:
            path = os.path.join(current, file_name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            relpath = os.path.relpath(path, project_dir).replace(os.sep, "/")
            with open(path, "rb") as f:
                entries.append((relpath, f.read()))
    return _zip_bytes(root, entries, date_time=date_time)


# ------------------------------------------------------------------
# Building
# ------------------------------------------------------------------


def _steps(steps: Iterable[Step]) -> list[dict[str, Any]]:
    return [
        {
            "id": step.id,
            "text": step.text,
            "commands": [
                {"text": command.text, "windows": command.windows}
                for command in step.commands
            ],
        }
        for step in steps
    ]


def _sections(sections: Iterable[FeatureSection]) -> list[dict[str, Any]]:
    return [
        {
            "key": section.key,
            "heading": section.heading,
            "text": section.text,
            "files": list(section.files),
            "settings": list(section.settings),
            "link": section.link,
        }
        for section in sections
    ]


def build(
    form: Mapping[str, Any],
    lang: str = "en",
    *,
    secret_factory: SecretFactory,
    date_time: Optional[DateTime] = None,
    work_dir: Optional[str] = None,
) -> tuple[bytes, dict[str, Any]]:
    """
    Generate the form's project and zip it.

    The project is generated into a fresh temporary directory (inside
    ``work_dir`` when given), which is removed afterwards, also on failure.

    :param form: The form object
    :param lang: Language of the next steps and feature sections
    :param secret_factory: Source of ``SECRET_KEY`` values for ``.env``
    :param date_time: Zip entry timestamp (default: now)
    :param work_dir: Directory for the temporary project
    :return: ``(zip bytes, meta)``; meta keys: ``filename``, ``root``,
        ``files``, ``command``, ``command_text`` (bash / zsh),
        ``command_text_windows`` (PowerShell), ``next_steps``, ``next_steps_windows``,
        ``feature_sections``, ``messages``
    :raises FormError: For an invalid form
    :raises GenerationError: When the choice cannot be generated
        (``ChoiceError`` for a rule error) or generation fails
    """
    catalog = load_catalog(_language(lang))
    choice = choice_from_form(form)
    spec = choice_spec(choice)
    name = choice.project.name
    scratch = tempfile.mkdtemp(prefix="fastkit-web-", dir=work_dir)
    try:
        project_dir = os.path.join(scratch, name)
        result = generate(spec, project_dir, secret_factory=secret_factory)
        archive = zip_project(project_dir, name, date_time=date_time)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    with zipfile.ZipFile(io.BytesIO(archive)) as written:
        files = [info.filename[len(name) + 1 :] for info in written.infolist()]
    env_file: Literal["written", "absent"] = (
        "written" if _ENV_FILE in files else "absent"
    )

    def steps_for(windows: bool) -> list[dict[str, Any]]:
        environment = Environment(
            folder=name, venv="none", env_file=env_file, windows=windows
        )
        return _steps(next_steps(result.facts, environment, catalog=catalog))

    argv = command_line(choice)
    meta: dict[str, Any] = {
        "filename": f"{name}.zip",
        "root": name,
        "files": files,
        "command": argv,
        "command_text": shell_text(argv),
        "command_text_windows": shell_text(argv, windows=True),
        "next_steps": steps_for(False),
        "next_steps_windows": steps_for(True),
        "feature_sections": _sections(feature_sections(result.facts, catalog=catalog)),
        "messages": [
            {"level": message.level, "text": message.text, "title": message.title}
            for message in result.messages
        ],
    }
    return archive, meta


# ------------------------------------------------------------------
# JavaScript entry points
# ------------------------------------------------------------------


def _parsed(form_json: str) -> Any:
    try:
        return json.loads(form_json)
    except ValueError:
        return None


def check_json(form_json: str, lang: str) -> str:
    """:func:`check_form` with JSON in and out (invalid JSON is a ``form``
    problem)."""
    return json.dumps(check_form(_parsed(form_json), lang), ensure_ascii=False)


def build_for_js(
    form_json: str, lang: str, secret: Callable[[], str]
) -> tuple[bytes, str]:
    """
    :func:`build` for the page's worker.

    :param form_json: The form as JSON
    :param lang: Language of the next steps and feature sections
    :param secret: Returns one ``SECRET_KEY`` value per call
    :return: ``(zip bytes, meta JSON)``; meta has ``"ok": true`` and
        :func:`build`'s keys, or ``"ok": false`` and ``"error": {"kind":
        "form" | "generation", "message", "problems", "messages"}`` with
        empty zip bytes. Other exceptions propagate (the page's
        ``internal`` kind).
    """
    try:
        archive, meta = build(
            _parsed(form_json), lang, secret_factory=lambda: str(secret())
        )
    except FormError as e:
        error: dict[str, Any] = {
            "kind": "form",
            "message": str(e),
            "problems": [problem.as_dict() for problem in e.problems],
            "messages": [],
        }
        return b"", json.dumps({"ok": False, "error": error}, ensure_ascii=False)
    except GenerationError as e:
        error = {
            "kind": "generation",
            "message": str(e),
            "problems": [],
            "messages": [
                {"level": message.level, "text": message.text, "title": message.title}
                for message in e.messages
            ],
        }
        return b"", json.dumps({"ok": False, "error": error}, ensure_ascii=False)
    return archive, json.dumps({"ok": True, **meta}, ensure_ascii=False)


__all__ = [
    "FORM_KEYS",
    "FORM_SCHEMA",
    "LIMITS",
    "DateTime",
    "FormError",
    "FormProblem",
    "build",
    "build_for_js",
    "check_form",
    "check_json",
    "choice_from_form",
    "command_line",
    "form_model",
    "shell_text",
    "zip_project",
]
