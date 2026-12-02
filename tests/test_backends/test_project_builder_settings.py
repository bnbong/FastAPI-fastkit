# --------------------------------------------------------------------------
# One settings module per generated project (spec convention 16).
#
# Generated features read their configuration from the project's settings
# module. A template-shipped ``Settings`` class gets the fields the selected
# features need; a template without one (fastapi-single-module) gets a
# generated module. The repository virtualenv has no pydantic-settings, so
# these checks work on the rendered source.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import re
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.project_builder.config_generator import (
    AUTH_GUARD_METHOD,
    DynamicConfigGenerator,
    SettingField,
    SettingGroup,
    auth_guard_lines,
    ensure_import,
    format_imports,
    inject_settings_fields,
    inject_settings_validator,
)

TEMPLATE_SETTINGS = """\
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "demo"
    REDIS_URL: str = "redis://cache:6379/1"

    @property
    def all_cors_origins(self) -> list[str]:
        return []


settings = Settings()
"""

FULL = {
    "project_name": "demo",
    "database": {"type": "PostgreSQL"},
    "async_tasks": "Celery",
    "caching": "Redis",
    "monitoring": "OpenTelemetry",
    "logging": "structured",
    "utilities": ["CORS", "Rate-Limiting"],
}


def _fields(source: str) -> Dict[str, str]:
    """``name -> default source`` of the ``Settings`` class fields."""
    tree = ast.parse(source)
    (cls,) = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    return {
        node.target.id: ast.unparse(node.value)
        for node in cls.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.value is not None
    }


def _groups(**fields: str) -> List[SettingGroup]:
    return [
        SettingGroup(
            "Feature",
            tuple(SettingField(name, "str", f'"{v}"') for name, v in fields.items()),
        )
    ]


class TestInjectSettingsFields:
    def test_missing_fields_follow_the_last_field(self) -> None:
        updated = inject_settings_fields(
            TEMPLATE_SETTINGS, _groups(LOG_LEVEL="INFO", OTHER="x")
        )

        fields = _fields(updated)
        assert fields["LOG_LEVEL"] == "'INFO'"
        assert list(fields)[-2:] == ["LOG_LEVEL", "OTHER"]
        assert '    # Feature\n    LOG_LEVEL: str = "INFO"\n' in updated
        # a blank line still separates the fields from the property
        assert '    OTHER: str = "x"\n\n    @property' in updated

    def test_declared_fields_are_kept(self) -> None:
        updated = inject_settings_fields(
            TEMPLATE_SETTINGS, _groups(REDIS_URL="redis://localhost:6379/0")
        )

        assert updated == TEMPLATE_SETTINGS
        assert _fields(updated)["REDIS_URL"] == "'redis://cache:6379/1'"

    def test_anchor_wins_over_the_last_field(self) -> None:
        source = TEMPLATE_SETTINGS.replace(
            '    PROJECT_NAME: str = "demo"\n',
            '    PROJECT_NAME: str = "demo"\n    # fastkit:settings\n',
        )

        updated = inject_settings_fields(source, _groups(LOG_LEVEL="INFO"))

        assert (
            '    # fastkit:settings\n    # Feature\n    LOG_LEVEL: str = "INFO"\n\n'
            "    REDIS_URL" in updated
        )

    @pytest.mark.parametrize(
        "source", ["settings = {}\n", "class Settings(:\n", "x = 1\n"]
    )
    def test_modules_without_a_settings_class_are_left_alone(self, source: str) -> None:
        assert inject_settings_fields(source, _groups(A="b")) == source

    def test_any_base_settings_subclass_is_accepted(self) -> None:
        source = TEMPLATE_SETTINGS.replace("class Settings(", "class AppSettings(")

        updated = inject_settings_fields(source, _groups(A="b"))

        assert "A" in _fields(updated)


class TestApplySettingsModule:
    def test_template_module_gets_feature_fields_and_keeps_crlf(
        self, tmp_path: Path
    ) -> None:
        # given
        path = tmp_path / "src" / "core" / "config.py"
        path.parent.mkdir(parents=True)
        path.write_bytes(TEMPLATE_SETTINGS.replace("\n", "\r\n").encode())
        generator = DynamicConfigGenerator(FULL, str(tmp_path))

        # when
        planned = generator.planned_files()
        written = generator.apply_settings_module()

        # then
        assert "src/core/config.py" in planned
        assert written == ["src/core/config.py"]
        data = path.read_bytes()
        assert data.count(b"\n") == data.count(b"\r\n")
        fields = _fields(data.decode("utf-8"))
        for name in (
            "API_V1_PREFIX",
            "DATABASE_URL",
            "DB_ECHO",
            "CELERY_BROKER_URL",
            "CELERY_RESULT_BACKEND",
            "LOG_LEVEL",
            "OTEL_SERVICE_NAME",
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            "RATE_LIMIT_DEFAULT",
            "RATE_LIMIT_STORAGE_URI",
        ):
            assert name in fields, name
        assert fields["DB_ECHO"] == "False"
        assert fields["REDIS_URL"] == "'redis://cache:6379/1'"  # template wins

    def test_complete_module_is_a_no_op(self, tmp_path: Path) -> None:
        path = tmp_path / "src" / "core" / "config.py"
        path.parent.mkdir(parents=True)
        source = TEMPLATE_SETTINGS.replace(
            '    REDIS_URL: str = "redis://cache:6379/1"\n',
            '    API_V1_PREFIX: str = "/api/v1"\n',
        )
        path.write_text(source, encoding="utf-8")
        generator = DynamicConfigGenerator({"project_name": "demo"}, str(tmp_path))

        assert "src/core/config.py" not in generator.planned_files()
        assert generator.apply_settings_module() == []
        assert path.read_text(encoding="utf-8") == source

    def test_missing_module_is_generated(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator(FULL, str(tmp_path))

        written = generator.apply_settings_module()

        assert written == ["src/core/__init__.py", "src/core/config.py"]
        source = (tmp_path / "src/core/config.py").read_text(encoding="utf-8")
        fields = _fields(source)
        assert fields["PROJECT_NAME"] == "'demo'"
        assert fields["API_V1_PREFIX"] == "'/api/v1'"
        assert fields["DATABASE_URL"].startswith("'postgresql+asyncpg://")
        assert fields["OTEL_SERVICE_NAME"] == "'demo'"
        assert 'env_file=".env"' in source
        assert "def all_cors_origins(self) -> list[str]:" in source
        assert "NoDecode" in source
        # the templates' SECRET_KEY rule, with the same names
        assert "def _check_secret_key(self)" in source
        assert "KNOWN_EXAMPLE_SECRET_KEYS = frozenset(" in source
        assert "MIN_SECRET_KEY_BYTES = 32" in source
        assert '"SECRET_KEY" not in self.model_fields_set' in source


class TestGeneratedSettingsModule:
    @pytest.mark.parametrize(
        "overrides",
        [
            {},
            FULL,
            {"database": {"type": "MongoDB"}, "monitoring": "Loguru"},
            {"database": {"type": "Redis"}, "async_tasks": "Dramatiq"},
        ],
    )
    def test_renders_valid_python(self, overrides: Dict[str, Any]) -> None:
        config = {**overrides, "project_name": 'Quote "me"'}

        source = DynamicConfigGenerator(config, "/tmp/test").generate_settings_module()

        ast.parse(source)
        assert _fields(source)["PROJECT_NAME"] == "'Quote \"me\"'"

    def test_mongodb_fields(self) -> None:
        source = DynamicConfigGenerator(
            {"project_name": "my-app", "database": {"type": "MongoDB"}}, "/tmp/test"
        ).generate_settings_module()

        fields = _fields(source)
        assert fields["MONGODB_URL"] == "'mongodb://localhost:27017'"
        assert fields["MONGODB_DB_NAME"] == "'my_app'"
        assert fields["MONGODB_TIMEOUT_MS"] == "5000"


class TestEnvExampleBlocks:
    def test_every_feature_setting_is_documented_commented_out(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".env.example").write_text("SECRET_KEY=changethis\n", "utf-8")
        generator = DynamicConfigGenerator(FULL, str(tmp_path))

        generator.apply_env_example()

        example = (tmp_path / ".env.example").read_text(encoding="utf-8")
        for name in (
            "BACKEND_CORS_ORIGINS",
            "DATABASE_URL",
            "DB_ECHO",
            "REDIS_URL",
            "LOG_LEVEL",
            "OTEL_EXPORTER_OTLP_ENDPOINT",
            "RATE_LIMIT_DEFAULT",
        ):
            assert re.search(rf"^# {name}=", example, re.M), name
        assert "# DB_ECHO=false" in example
        assert "# RATE_LIMIT_DEFAULT=100/minute" in example
        # nothing is set for real: the settings defaults apply
        assert re.findall(r"^[A-Z_]+=", example, re.M) == ["SECRET_KEY="]

    def test_template_entries_win(self, tmp_path: Path) -> None:
        (tmp_path / ".env.example").write_text(
            "REDIS_URL=redis://cache:6379/1\n", "utf-8"
        )

        DynamicConfigGenerator({"caching": "Redis"}, str(tmp_path)).apply_env_example()

        example = (tmp_path / ".env.example").read_text(encoding="utf-8")
        assert example.count("REDIS_URL=") == 1


# --------------------------------------------------------------------------
# Helpers used by the auth settings (imports, validator injection)
# --------------------------------------------------------------------------


class TestFormatImports:
    def test_sorts_merges_and_orders_names_by_type(self) -> None:
        block = format_imports(
            [
                "from src.core.config import settings",
                "from src.auth.models import User",
                "from src.auth.models import ADMIN, helper",
            ]
        )

        assert block == (
            "from src.auth.models import ADMIN, User, helper\n"
            "from src.core.config import settings"
        )

    def test_wraps_long_statements_like_black(self) -> None:
        names = ", ".join(f"Name{index}" for index in range(12))

        block = format_imports([f"from src.app.domains.auth.models import {names}"])

        lines = block.split("\n")
        assert lines[0] == "from src.app.domains.auth.models import ("
        assert lines[1] == "    Name0,"
        assert lines[-1] == ")"
        assert all(len(line) <= 88 for line in lines)


class TestEnsureImport:
    def test_merges_into_an_existing_from_import(self) -> None:
        source = "from pydantic import AnyUrl, BeforeValidator\n\nx = 1\n"

        updated = ensure_import(source, "from pydantic import model_validator")

        assert updated.startswith(
            "from pydantic import AnyUrl, BeforeValidator, model_validator\n"
        )

    def test_inserts_a_missing_import(self) -> None:
        source = "from pydantic import AnyUrl\n\nx = 1\n"

        updated = ensure_import(source, "import secrets")

        assert "import secrets" in updated
        ast.parse(updated)

    @pytest.mark.parametrize(
        ("source", "line"),
        [
            ("import secrets\n", "import secrets"),
            ("from typing import Literal\n", "from typing import Literal"),
            ("def Literal(): ...\n", "from typing import Literal"),
            ("class secrets: ...\n", "import secrets"),
            ("secrets = None\n", "import secrets"),
            ("def broken(:\n", "import secrets"),
            ("x = 1\n", "not an import"),
            ("x = 1\n", "x = 2"),
        ],
    )
    def test_leaves_the_module_alone_when_nothing_is_missing(
        self, source: str, line: str
    ) -> None:
        assert ensure_import(source, line) == source

    def test_aliased_imports_are_not_merged(self) -> None:
        source = "from pydantic import AnyUrl as Url\n\nx = 1\n"

        updated = ensure_import(source, "from pydantic import model_validator")

        assert "from pydantic import AnyUrl as Url" in updated
        assert "from pydantic import model_validator" in updated


class TestInjectSettingsValidator:
    def test_appends_the_guard_and_its_import(self) -> None:
        updated = inject_settings_validator(
            TEMPLATE_SETTINGS, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=False)
        )

        tree = ast.parse(updated)
        (cls,) = [n for n in tree.body if isinstance(n, ast.ClassDef)]
        methods = [n.name for n in cls.body if isinstance(n, ast.FunctionDef)]
        assert methods[-1] == AUTH_GUARD_METHOD
        assert 'def _check_auth_settings_for_production(self) -> "Settings":' in updated
        assert "from pydantic import model_validator" in updated
        assert "ENABLE_DEMO_USERS" not in updated
        assert updated.rstrip().endswith("settings = Settings()")

    @pytest.mark.parametrize(
        "source",
        ["x = 1\n", "def broken(:\n"],
    )
    def test_no_settings_class_means_no_change(self, source: str) -> None:
        assert (
            inject_settings_validator(source, AUTH_GUARD_METHOD, ["    pass"]) == source
        )

    def test_existing_method_is_kept(self) -> None:
        once = inject_settings_validator(
            TEMPLATE_SETTINGS, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=True)
        )

        assert (
            inject_settings_validator(
                once, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=True)
            )
            == once
        )


class TestAuthSettingsGroup:
    @pytest.mark.parametrize(
        ("config", "expected"),
        [
            (
                {"authentication": "JWT"},
                ["JWT_ALGORITHM", "ACCESS_TOKEN_EXPIRE_MINUTES"],
            ),
            (
                {"authentication": "FastAPI-Users", "database": {"type": "SQLite"}},
                ["ACCESS_TOKEN_EXPIRE_MINUTES"],
            ),
            (
                {"authentication": "Session-based", "utilities": ["Rate-Limiting"]},
                [
                    "SESSION_MAX_AGE",
                    "SESSION_ABSOLUTE_MAX_AGE",
                    "SESSION_HTTPS_ONLY",
                    "ENABLE_DEMO_USERS",
                    "RATE_LIMIT_AUTH",
                ],
            ),
            (
                {"authentication": "OAuth2", "utilities": ["Rate-Limiting"]},
                [
                    "SESSION_MAX_AGE",
                    "SESSION_ABSOLUTE_MAX_AGE",
                    "SESSION_HTTPS_ONLY",
                    "GOOGLE_CLIENT_ID",
                    "GOOGLE_CLIENT_SECRET",
                    "GITHUB_CLIENT_ID",
                    "GITHUB_CLIENT_SECRET",
                    "OAUTH_REDIRECT_BASE_URL",
                ],
            ),
            ({"authentication": "None"}, []),
        ],
    )
    def test_fields_per_option(
        self, config: Dict[str, Any], expected: List[str]
    ) -> None:
        groups = DynamicConfigGenerator(config, "/tmp/test").settings_groups()

        auth = [g for g in groups if g.title == "Authentication"]
        names = [f.name for f in auth[0].fields] if auth else []
        assert names == expected

    def test_generated_module_without_auth_has_no_guard(self) -> None:
        source = DynamicConfigGenerator({}, "/tmp/test").generate_settings_module()

        assert AUTH_GUARD_METHOD not in source


class TestIsortAlembicHint:
    ALEMBIC = {"database": {"type": "SQLite"}, "migrations": "Alembic"}

    def _write(self, tmp_path: Path, text: str) -> Path:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(text.encode("utf-8"))
        return pyproject

    def test_marks_alembic_third_party_once(self, tmp_path: Path) -> None:
        pyproject = self._write(
            tmp_path,
            '[project]\r\nname = "p"\r\n\r\n[tool.isort]\r\nprofile = "black"\r\n',
        )
        generator = DynamicConfigGenerator(self.ALEMBIC, str(tmp_path))

        assert "pyproject.toml" in generator.planned_files()
        assert generator.apply_isort_configuration() == "pyproject.toml"
        assert generator.apply_isort_configuration() is None

        text = pyproject.read_bytes().decode("utf-8")
        assert '[tool.isort]\r\nknown_third_party = ["alembic"]\r\nprofile' in text

    @pytest.mark.parametrize(
        ("config", "text"),
        [
            ({"database": {"type": "SQLite"}}, '[tool.isort]\nprofile = "black"\n'),
            (ALEMBIC, '[project]\nname = "p"\n'),
            (ALEMBIC, '[tool.isort]\nknown_third_party = ["x"]\n'),
            (ALEMBIC, "[tool.isort\nbroken"),
        ],
    )
    def test_leaves_other_projects_alone(
        self, tmp_path: Path, config: Dict[str, Any], text: str
    ) -> None:
        pyproject = self._write(tmp_path, text)

        assert (
            DynamicConfigGenerator(config, str(tmp_path)).apply_isort_configuration()
            is None
        )
        assert pyproject.read_text(encoding="utf-8") == text

    def test_no_pyproject(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator(self.ALEMBIC, str(tmp_path))

        assert generator.apply_isort_configuration() is None
