# --------------------------------------------------------------------------
# The Module defines fastapi-fastkit project's general Env settings.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import tempfile
from enum import StrEnum
from pathlib import Path

from fastapi_fastkit.catalog import load_catalog

from .exceptions import BackendExceptions

#: The catalog (``catalog/catalog.toml``) every list, description, default
#: and package set below is derived from. The enums in this module stay
#: hand-written because code branches on their members; an agreement test
#: fails when they and the catalog drift apart.
_CATALOG = load_catalog()


class FeatureAxis(StrEnum):
    """Canonical keys of every axis in :attr:`FastkitConfig.PACKAGE_CATALOG`.

    Mirrors the ``features`` axes of the catalog (checked by a test).

    The interactive config dict is keyed by these strings, and both
    ``DynamicConfigGenerator`` and ``DependencyCollector`` look choices up
    through them. Keeping the literals in one place stops the three modules
    from drifting apart (a typo used to mean "selected but never generated").
    """

    DATABASE = "database"
    AUTHENTICATION = "authentication"
    ASYNC_TASKS = "async_tasks"
    TESTING = "testing"
    CACHING = "caching"
    MONITORING = "monitoring"
    UTILITIES = "utilities"
    MIGRATIONS = "migrations"
    TOOLING = "tooling"
    LOGGING = "logging"


#: Sentinel choice meaning "user opted out of this axis".
NONE_CHOICE = "None"

#: Axes whose selection is a list of choices rather than a single choice.
MULTI_SELECT_AXES: tuple[str, ...] = tuple(
    FeatureAxis(axis.id) for axis in _CATALOG.feature_axes() if axis.multi
)

#: Python version generated projects target. Matches fastkit's own
#: ``requires-python`` floor and the interpreter the generated Dockerfiles and
#: CI workflows use. A template's own ``requires-python`` always wins; this is
#: only written when there is no template value to keep.
DEFAULT_PYTHON_VERSION = "3.12"

#: PEP 440 form of :data:`DEFAULT_PYTHON_VERSION` for ``requires-python``.
DEFAULT_REQUIRES_PYTHON = f">={DEFAULT_PYTHON_VERSION}"

#: Poetry caret form of :data:`DEFAULT_PYTHON_VERSION` (``>=3.12,<4.0``).
DEFAULT_POETRY_PYTHON = f"^{DEFAULT_PYTHON_VERSION}"


class DatabaseChoice(StrEnum):
    """Options of the ``database`` axis."""

    POSTGRESQL = "PostgreSQL"
    MYSQL = "MySQL"
    MONGODB = "MongoDB"
    REDIS = "Redis"
    SQLITE = "SQLite"
    NONE = NONE_CHOICE


class AuthChoice(StrEnum):
    """Options of the ``authentication`` axis."""

    JWT = "JWT"
    OAUTH2 = "OAuth2"
    FASTAPI_USERS = "FastAPI-Users"
    SESSION = "Session-based"
    NONE = NONE_CHOICE


class AsyncTaskChoice(StrEnum):
    """Options of the ``async_tasks`` axis."""

    CELERY = "Celery"
    DRAMATIQ = "Dramatiq"
    NONE = NONE_CHOICE


class TestingChoice(StrEnum):
    """Options of the ``testing`` axis."""

    BASIC = "Basic"
    COVERAGE = "Coverage"
    ADVANCED = "Advanced"
    NONE = NONE_CHOICE


class CachingChoice(StrEnum):
    """Options of the ``caching`` axis."""

    REDIS = "Redis"
    NONE = NONE_CHOICE


class MonitoringChoice(StrEnum):
    """Options of the ``monitoring`` axis."""

    LOGURU = "Loguru"
    OPENTELEMETRY = "OpenTelemetry"
    PROMETHEUS = "Prometheus"
    NONE = NONE_CHOICE


class UtilityChoice(StrEnum):
    """Options of the ``utilities`` axis (multi-select)."""

    CORS = "CORS"
    RATE_LIMITING = "Rate-Limiting"
    PAGINATION = "Pagination"
    WEBSOCKET = "WebSocket"
    NONE = NONE_CHOICE


class MigrationsChoice(StrEnum):
    """Options of the ``migrations`` axis."""

    ALEMBIC = "Alembic"
    NONE = NONE_CHOICE


class ToolingChoice(StrEnum):
    """Options of the ``tooling`` axis (multi-select)."""

    RUFF = "ruff"
    PRE_COMMIT = "pre-commit"
    GITHUB_ACTIONS = "github-actions"
    DEVCONTAINER = "devcontainer"
    MAKEFILE = "makefile"
    NONE = NONE_CHOICE


class LoggingChoice(StrEnum):
    """Options of the ``logging`` axis."""

    STRUCTURED = "structured"
    NONE = NONE_CHOICE


class FastkitConfig:
    # Overridable values
    FASTKIT_PROJECT_ROOT: str = ""  # default : None (will be overridden)
    FASTKIT_TEMPLATE_ROOT: str = ""  # default : None (will be overridden)
    LOG_FILE_PATH: str = ""  # default : None (will be overridden)
    USER_WORKSPACE: str = ""  # default : None (will be overridden)

    # Default Options
    DEBUG_MODE: bool = False
    LOGGING_LEVEL: str = "DEBUG"

    # Template Metadata Options
    TEMPLATE_PATHS: dict[str, list[str] | dict[str, list[str]]] = {
        "main": [
            "src/main.py",
            "src/app/main.py",
            "main.py",
        ],
        "setup": [
            "setup.py",
            "src/setup.py",
        ],
        "pyproject": [
            "pyproject.toml",
        ],
        "config": {
            "files": ["settings.py", "config.py"],
            "paths": [
                "src/core",
                "src/app/core",
                "src",
                "",
            ],
        },
    }

    # Architecture Presets (interactive ``init`` wizard)
    #
    # The preset shapes how the generated project is laid out (single file vs.
    # layered vs. domain-oriented): preset id -> summary, from the catalog.
    ARCHITECTURE_PRESETS: dict[str, str] = {
        preset.id: preset.summary for preset in _CATALOG.presets
    }
    DEFAULT_ARCHITECTURE_PRESET: str = _CATALOG.defaults.preset

    # Startproject Options
    # Removed in stage 3 together with the stack question. Test tools in
    # these lists are routed to the dev group by the dependency collector.
    PROJECT_STACKS: dict[str, list[str]] = {
        "minimal": ["fastapi", "uvicorn", "pydantic", "pydantic-settings"],
        "standard": [
            "fastapi",
            "uvicorn",
            "sqlalchemy",
            "alembic",
            "pytest",
            "pydantic",
            "pydantic-settings",
        ],
        "full": [
            "fastapi",
            "uvicorn",
            "sqlalchemy",
            "alembic",
            "pytest",
            "redis",
            "celery",
            "pydantic",
            "pydantic-settings",
        ],
    }

    # Package Manager Options
    #
    # Subprocess timeouts (seconds). Every package manager invocation is bound
    # by one of these so a hung child process can never block the CLI forever.
    # ``FASTKIT_SUBPROCESS_TIMEOUT`` overrides all of them at runtime.
    SUBPROCESS_TIMEOUT_ENV_VAR: str = "FASTKIT_SUBPROCESS_TIMEOUT"
    SUBPROCESS_TIMEOUTS: dict[str, int] = {
        "check": 30,
        "venv": 120,
        "install": 900,
        "default": 300,
    }

    DEFAULT_PACKAGE_MANAGER: str = _CATALOG.defaults.package_manager
    SUPPORTED_PACKAGE_MANAGERS: list[str] = [
        manager.id for manager in _CATALOG.package_managers
    ]
    PACKAGE_MANAGER_CONFIG: dict[str, dict[str, str]] = {
        manager.id: {
            "dependency_file": manager.dependency_file,
            "executable": manager.executable,
            "description": manager.description,
        }
        for manager in _CATALOG.package_managers
    }

    # Package Catalog for Interactive Mode: feature axis -> option -> packages
    # (runtime and dev packages together; ``catalog.toml`` keeps them apart).
    PACKAGE_CATALOG: dict[str, dict[str, list[str]]] = {
        axis.id: {option.id: list(option.packages) for option in axis.options}
        for axis in _CATALOG.feature_axes()
    }

    # Feature descriptions for display in interactive mode
    FEATURE_DESCRIPTIONS: dict[str, str] = {
        axis.id: axis.description for axis in _CATALOG.feature_axes()
    }

    # Testing Options
    TEST_SERVER_PORT: int = 8000
    TEST_DEFAULT_TERMINAL_WIDTH: int = 80
    TEST_MAX_TERMINAL_WIDTH: int = 1000

    @classmethod
    def get_subprocess_timeout(cls, kind: str = "default") -> int:
        """
        Resolve the subprocess timeout (in seconds) for a kind of operation.

        The ``FASTKIT_SUBPROCESS_TIMEOUT`` environment variable overrides every
        built-in value; an invalid value is ignored in favour of the default.

        :param kind: One of ``check``, ``venv``, ``install`` or ``default``
        :return: Timeout in seconds
        """
        override = os.environ.get(cls.SUBPROCESS_TIMEOUT_ENV_VAR)
        if override:
            try:
                parsed = int(override)
            except ValueError:
                parsed = 0
            if parsed > 0:
                return parsed

        return cls.SUBPROCESS_TIMEOUTS.get(kind, cls.SUBPROCESS_TIMEOUTS["default"])

    def set_debug_mode(self, debug_mode: bool = True) -> None:
        self.DEBUG_MODE = debug_mode

    @staticmethod
    def __get_fastapi_fastkit_root() -> Path:
        """
        Returns the root directory of the installed FastAPI-fastkit package.
        For development: returns the project root
        For installed package: returns the package installation directory
        """
        try:
            import fastapi_fastkit

            package_root = Path(fastapi_fastkit.__file__).parent.parent
            if package_root.name == "site-packages":
                return package_root / "fastapi_fastkit"
            return package_root
        except ImportError:
            # Fallback for development environment
            return Path(__file__).parent.parent.parent.parent

    @staticmethod
    def __get_template_root() -> Path:
        """
        Returns the template directory of the installed FastAPI-fastkit package.
        For development: returns the project template directory
        For installed package: returns the package template directory
        """
        try:
            import fastapi_fastkit

            package_root = Path(fastapi_fastkit.__file__).parent
            template_dir = package_root / "fastapi_project_template"
            if template_dir.exists():
                return template_dir
            # If inside site-packages
            if package_root.parent.name == "site-packages":
                return (
                    package_root.parent / "fastapi_fastkit" / "fastapi_project_template"
                )
            return package_root.parent / "fastapi_project_template"
        except ImportError:
            # Fallback for development environment
            return Path(__file__).parent.parent / "fastapi_project_template"

    @classmethod
    def __init__(cls) -> None:
        """
        Initialize the configuration by performing important checks and setups.
        Override directories to correct position.
        """
        cls.FASTKIT_PROJECT_ROOT = str(cls.__get_fastapi_fastkit_root())
        cls.FASTKIT_TEMPLATE_ROOT = str(cls.__get_template_root())
        cls.LOG_FILE_PATH = os.path.join(
            cls.FASTKIT_PROJECT_ROOT, "logs", "fastkit.log"
        )
        cls.USER_WORKSPACE = os.getcwd()

        # Validate the configurations
        cls._validate()

    @classmethod
    def _validate(cls) -> None:
        """
        Validate the configuration settings to ensure that they are correct.
        Raises an error if validation fails.
        """
        if not cls.FASTKIT_PROJECT_ROOT or not os.path.isdir(cls.FASTKIT_PROJECT_ROOT):
            raise BackendExceptions(
                "FASTKIT_PROJECT_ROOT is not allocated to valid directory."
            )

        if not cls.FASTKIT_TEMPLATE_ROOT or not os.path.isdir(cls.FASTKIT_PROJECT_ROOT):
            raise BackendExceptions(
                "FASTKIT_TEMPLATE_ROOT is not allocated to valid directory."
            )

        cls.LOG_FILE_PATH = cls._writable_log_file_path(cls.LOG_FILE_PATH)

    @staticmethod
    def _writable_log_file_path(preferred: str) -> str:
        """
        Return a log file path whose directory exists and can be created.

        The default sits next to the installed package, which an all-users
        install (``C:\\Program Files``, a system ``site-packages``) does not
        let a normal user write to. Importing fastkit must not fail over a
        debug log, so a per-user directory, then the temp directory, are
        used instead.

        :param preferred: The default log file path
        :return: ``preferred``, or the same file name in a fallback directory
        """
        file_name = os.path.basename(preferred)
        candidates = [
            os.path.dirname(preferred),
            os.path.join(os.path.expanduser("~"), ".fastapi-fastkit", "logs"),
            os.path.join(tempfile.gettempdir(), "fastapi-fastkit", "logs"),
        ]
        for log_dir in candidates:
            try:
                os.makedirs(log_dir, exist_ok=True)
            except OSError:
                continue
            if os.access(log_dir, os.W_OK):
                return os.path.join(log_dir, file_name)
        # Nothing writable: keep the default; the log handlers already
        # swallow write failures.
        return preferred


settings = FastkitConfig()
