# --------------------------------------------------------------------------
# Hardening of the generated authentication, feature and Docker fragments,
# and of the settings injection (v2.0.0 generated-code review).
#
# The repository virtualenv has none of the generated projects' runtime
# dependencies, so these checks work on the rendered source (AST and text);
# the behaviour itself is pinned by the tests the fragments generate into
# each project.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import ipaddress
import json
import os
import re
import textwrap
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List
from unittest.mock import patch

import pytest
import yaml
from click.testing import CliRunner

import fastapi_fastkit
from fastapi_fastkit.backend.project_builder.config_generator import (
    AUTH_GUARD_METHOD,
    PUBLIC_EXAMPLE_SECRET_KEYS,
    DynamicConfigGenerator,
    SettingField,
    SettingGroup,
    SettingsInjectionError,
    _verify_settings_injection,
    auth_guard_lines,
    ensure_import,
    has_secret_key_guard,
    inject_settings_fields,
    inject_settings_validator,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
    insert_before_cors,
)
from fastapi_fastkit.cli import _resolve_runserver_app_module, fastkit_cli
from fastapi_fastkit.core.exceptions import CLIExceptions
from fastapi_fastkit.core.settings import (
    AsyncTaskChoice,
    AuthChoice,
    FastkitConfig,
    FeatureAxis,
)
from fastapi_fastkit.core.settings import TestingChoice as Tier
from fastapi_fastkit.generation import ProjectInfo, generate
from fastapi_fastkit.generation.levels import ProjectChoice, choice_spec

TEMPLATES = Path(fastapi_fastkit.__file__).parent / "fastapi_project_template"

GROUP = [SettingGroup("Demo", (SettingField("DEMO_URL", "str", '"x"'),))]


def _class(source: str, name: str = "Settings") -> ast.ClassDef:
    return next(
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.ClassDef) and node.name == name
    )


def _members(source: str, name: str = "Settings") -> List[str]:
    names: List[str] = []
    for node in _class(source, name).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
        elif isinstance(node, ast.Assign):
            names.extend(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.append(node.name)
    return names


# --------------------------------------------------------------------------
# Settings injection robustness
# --------------------------------------------------------------------------


class TestSettingsInjectionShapes:
    @pytest.mark.parametrize(
        "source",
        [
            "from pydantic_settings import BaseSettings\n\n"
            "class Settings(BaseSettings): pass\n",
            "from pydantic_settings import BaseSettings\n\n"
            "class Settings(BaseSettings): A: str = 'a'; B: int = 1\n",
            "from pydantic_settings import BaseSettings\n\n"
            "class Settings(\n    BaseSettings,\n): pass\n\nsettings = Settings()\n",
        ],
        ids=["pass", "fields-on-one-line", "multi-line-header"],
    )
    def test_one_line_class_bodies(self, source: str) -> None:
        fields = inject_settings_fields(source, GROUP)
        validator = inject_settings_validator(
            source, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=True)
        )

        assert "DEMO_URL" in _members(fields)
        assert AUTH_GUARD_METHOD in _members(validator)

    def test_tab_indented_class(self) -> None:
        source = (
            "from pydantic_settings import BaseSettings\n\n"
            "class Settings(BaseSettings):\n\tA: str = 'a'\n\n\tdef x(self):\n"
            "\t\treturn 1\n"
        )

        fields = inject_settings_fields(source, GROUP)
        both = inject_settings_validator(
            fields, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=False)
        )

        assert '\tDEMO_URL: str = "x"\n' in both
        assert f'\t@model_validator(mode="after")\n\tdef {AUTH_GUARD_METHOD}' in both
        assert "\t\tif self.ENVIRONMENT" in both
        assert _members(both) == ["A", "DEMO_URL", "x", AUTH_GUARD_METHOD]

    def test_decorated_class_with_nested_class_and_docstring_only(self) -> None:
        source = (
            "import dataclasses\n"
            "from pydantic_settings import BaseSettings\n\n\n"
            "@dataclasses.dataclass\n"
            "class Settings(BaseSettings):\n"
            '    """Docs only."""\n\n'
            "    class Config:\n"
            "        extra = 'ignore'\n"
        )

        updated = inject_settings_fields(source, GROUP)

        assert _members(updated) == ["DEMO_URL", "Config"]
        assert '    """Docs only."""\n\n    # Demo\n    DEMO_URL' in updated
        assert "@dataclasses.dataclass\nclass Settings" in updated

    def test_docstring_only_body(self) -> None:
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings):\n"
            '    """Docs only."""\n'
        )

        updated = inject_settings_validator(
            inject_settings_fields(source, GROUP),
            AUTH_GUARD_METHOD,
            auth_guard_lines(demo_users=False),
        )

        assert _members(updated) == ["DEMO_URL", AUTH_GUARD_METHOD]

    def test_two_settings_classes_only_settings_changes(self) -> None:
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Other(BaseSettings):\n    O: str = 'o'\n\n\n"
            "class Settings(BaseSettings):\n    S: str = 's'\n"
        )

        updated = inject_settings_fields(source, GROUP)

        assert _members(updated, "Other") == ["O"]
        assert _members(updated) == ["S", "DEMO_URL"]

    @pytest.mark.parametrize(
        "model_config",
        [
            'model_config = SettingsConfigDict(env_file=".env")',
            "model_config: SettingsConfigDict = SettingsConfigDict(\n"
            '        env_file=".env",\n        extra="ignore",\n    )',
            "model_config = {'env_file': '.env'}",
        ],
    )
    def test_model_config_variants(self, model_config: str) -> None:
        source = (
            "from pydantic_settings import BaseSettings, SettingsConfigDict\n\n\n"
            f"class Settings(BaseSettings):\n    {model_config}\n\n"
            "    @property\n    def x(self) -> int:\n        return 1\n"
        )

        updated = inject_settings_fields(source, GROUP)

        assert _members(updated) == ["model_config", "DEMO_URL", "x"]

    def test_crlf_module_keeps_its_line_endings(self, tmp_path: Path) -> None:
        path = tmp_path / "src" / "core" / "config.py"
        path.parent.mkdir(parents=True)
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings): pass\n\n\nsettings = Settings()\n"
        )
        path.write_bytes(source.replace("\n", "\r\n").encode("utf-8"))
        generator = DynamicConfigGenerator(
            {"authentication": "JWT", "database": {"type": "SQLite"}}, str(tmp_path)
        )

        generator.apply_settings_module()

        data = path.read_bytes()
        assert data.count(b"\n") == data.count(b"\r\n")
        members = _members(data.decode("utf-8"))
        assert {"SECRET_KEY", "JWT_ALGORITHM", "DATABASE_URL"} <= set(members)
        assert AUTH_GUARD_METHOD in members

    def test_model_validator_import_is_sorted_without_an_anchor(self) -> None:
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings):\n    A: str = 'a'\n"
        )

        updated = inject_settings_validator(
            source, AUTH_GUARD_METHOD, auth_guard_lines(demo_users=False)
        )

        imports = [line for line in updated.splitlines() if line.startswith("from")]
        assert imports == [
            "from pydantic import model_validator",
            "from pydantic_settings import BaseSettings",
        ]

    @pytest.mark.parametrize(
        ("source", "line", "expected"),
        [
            (
                "import os\nfrom pydantic_settings import BaseSettings\n\nx = 1\n",
                "import secrets",
                "import os\nimport secrets\nfrom pydantic_settings",
            ),
            (
                '"""Doc."""\n\nfrom pydantic_settings import BaseSettings\n\nx = 1\n',
                "from typing import Literal",
                '"""Doc."""\n\nfrom typing import Literal\n\nfrom pydantic_settings',
            ),
            (
                "import secrets\n\nx = 1\n",
                "from pydantic import model_validator",
                "import secrets\n\nfrom pydantic import model_validator\n\nx = 1",
            ),
            (
                "from __future__ import annotations\n\nimport secrets\n\nx = 1\n",
                "import os",
                "from __future__ import annotations\n\nimport os\nimport secrets",
            ),
        ],
        ids=["same-section", "new-earlier-section", "new-later-section", "future"],
    )
    def test_imports_join_their_isort_section(
        self, source: str, line: str, expected: str
    ) -> None:
        assert expected in ensure_import(source, line)


class TestInjectionVerification:
    def test_a_result_that_does_not_parse_is_refused(self) -> None:
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings):\n    A: str = 'a'\n"
        )
        broken = [SettingGroup("Bad", (SettingField("B", "str", "("),))]

        with pytest.raises(SettingsInjectionError, match="unparsable"):
            inject_settings_fields(source, broken)

    @pytest.mark.parametrize(
        ("updated", "problem"),
        [
            ("import os\n\nclass Settings:\n    A = 1\n", "an import was lost"),
            (
                "import secrets\nimport os\n\nclass Settings:\n    A = 1\n",
                "top-level statement",
            ),
            (
                "import secrets\nimport os\nx = 2\n\nclass Settings(Base):\n    A = 1\n",
                "class header changed",
            ),
            (
                "import secrets\nimport os\nx = 2\n\nclass Settings:\n    A = 2\n",
                "member of 'Settings' changed",
            ),
            ("import secrets\nimport os\nx = 2\n", "class is gone"),
        ],
    )
    def test_lost_statements_are_refused(self, updated: str, problem: str) -> None:
        original = "import secrets\nimport os\nx = 2\n\nclass Settings:\n    A = 1\n"

        with pytest.raises(SettingsInjectionError, match=problem):
            _verify_settings_injection(original, updated, "Settings")

    def test_additions_are_accepted(self) -> None:
        original = "import os\n\nclass Settings:\n    A = 1\n"
        updated = "import os\nimport secrets\n\nclass Settings:\n    A = 1\n    B = 2\n"

        assert _verify_settings_injection(original, updated, "Settings") == updated

    def test_scaffold_rolls_back_instead_of_writing_a_broken_module(
        self, tmp_path: Path
    ) -> None:
        path = tmp_path / "src" / "core" / "config.py"
        path.parent.mkdir(parents=True)
        source = (
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings):\n    A: str = 'a'\n"
        )
        path.write_text(source, encoding="utf-8")
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}}, str(tmp_path)
        )

        with patch.object(
            DynamicConfigGenerator,
            "settings_groups",
            return_value=[SettingGroup("Bad", (SettingField("B", "str", "("),))],
        ):
            with pytest.raises(SettingsInjectionError):
                generator.apply_settings_module()

        assert path.read_text(encoding="utf-8") == source


# --------------------------------------------------------------------------
# SECRET_KEY guard outside development (one rule, one list)
# --------------------------------------------------------------------------


def _template_settings_modules() -> List[Path]:
    return sorted(
        path
        for path in TEMPLATES.rglob("*.py-tpl")
        if "KNOWN_EXAMPLE_SECRET_KEYS = frozenset" in path.read_text(encoding="utf-8")
    )


class TestSecretKeyGuard:
    def test_every_template_uses_the_generator_list(self) -> None:
        modules = _template_settings_modules()

        assert modules
        for path in modules:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            (assign,) = [
                node
                for node in tree.body
                if isinstance(node, ast.Assign)
                and ast.unparse(node.targets[0]) == "KNOWN_EXAMPLE_SECRET_KEYS"
            ]
            values = {
                node.value
                for node in ast.walk(assign.value)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
            }
            assert values == set(PUBLIC_EXAMPLE_SECRET_KEYS), path

    def test_template_guards_are_detected(self) -> None:
        for path in _template_settings_modules():
            source = path.read_text(encoding="utf-8")
            if "class Settings" in source:
                assert has_secret_key_guard(source), path

    @pytest.mark.parametrize(
        "source",
        [
            "x = (\n",
            "x = 1\n",
            # only refuses the examples: weaker than the rule
            "from pydantic import model_validator\n"
            "class Settings:\n"
            "    @model_validator(mode='after')\n"
            "    def _g(self):\n"
            "        if self.ENVIRONMENT == 'production' and self.SECRET_KEY in X:\n"
            "            raise ValueError\n"
            "        return self\n",
            # the full rule, but only for production: staging stays open
            "from pydantic import model_validator\n"
            "class Settings:\n"
            "    @model_validator(mode='after')\n"
            "    def _g(self):\n"
            "        if self.ENVIRONMENT != 'production':\n"
            "            return self\n"
            "        if 'SECRET_KEY' not in self.model_fields_set:\n"
            "            raise ValueError\n"
            "        if len(self.SECRET_KEY) < 32:\n"
            "            raise ValueError\n"
            "        return self\n",
            # the right checks, but not a validator
            "class Settings:\n"
            "    def _g(self):\n"
            "        return self.ENVIRONMENT == 'development', self.SECRET_KEY, "
            "self.model_fields_set, len(x)\n",
        ],
    )
    def test_weak_or_missing_guards_do_not_count(self, source: str) -> None:
        assert not has_secret_key_guard(source)

    @pytest.mark.parametrize(
        ("auth", "expected"),
        [
            ("JWT", None),
            ("OAuth2", None),
            ("Session-based", "Staging and production refuse demo users."),
        ],
    )
    def test_a_template_guard_is_not_duplicated(
        self, tmp_path: Path, auth: str, expected: Any
    ) -> None:
        source_path = TEMPLATES / "fastapi-domain-starter/src/app/core/config.py-tpl"
        target = tmp_path / "src" / "app" / "core" / "config.py"
        target.parent.mkdir(parents=True)
        target.write_text(source_path.read_text(encoding="utf-8"), encoding="utf-8")
        generator = DynamicConfigGenerator(
            {"authentication": auth},
            str(tmp_path),
            settings_relpath="src/app/core/config.py",
        )

        generator.apply_settings_module()

        updated = target.read_text(encoding="utf-8")
        cls = _class(updated)
        validators = [
            node
            for node in cls.body
            if isinstance(node, ast.FunctionDef) and node.decorator_list
        ]
        secret_rules = [
            node.name for node in validators if "SECRET_KEY" in ast.unparse(node)
        ]
        assert secret_rules == ["_check_secret_key"]
        injected = [node for node in validators if node.name == AUTH_GUARD_METHOD]
        if expected is None:
            assert injected == []
        else:
            assert ast.get_docstring(injected[0]) == expected

    def test_injected_guard_refuses_short_keys(self) -> None:
        source = "\n".join(auth_guard_lines(demo_users=False))

        assert "if len(self.SECRET_KEY.encode()) < 32:" in source
        assert "at least 32 bytes" in source
        for key in PUBLIC_EXAMPLE_SECRET_KEYS:
            assert f'"{key}",' in source

    @pytest.mark.parametrize("environment", ["staging", "production"])
    def test_injected_guard_applies_outside_development(self, environment: str) -> None:
        source = "\n".join(
            line.replace("{settings_class}", "Settings")
            for line in auth_guard_lines(demo_users=True)
        )
        namespace: Dict[str, Any] = {"model_validator": lambda **_: (lambda f: f)}
        exec(textwrap.dedent(source), namespace)
        guard = namespace[AUTH_GUARD_METHOD]
        strong = "k" * 32

        def state(**values: Any) -> SimpleNamespace:
            values.setdefault("ENABLE_DEMO_USERS", False)
            fields_set = set(values) - {"ENVIRONMENT", "ENABLE_DEMO_USERS"}
            return SimpleNamespace(model_fields_set=fields_set, **values)

        named = f"ENVIRONMENT={environment}"
        with pytest.raises(ValueError, match=f"set explicitly when {named}"):
            unset = state(ENVIRONMENT=environment, SECRET_KEY=strong)
            unset.model_fields_set = set()
            guard(unset)
        with pytest.raises(ValueError, match=f"public example value.*{named}"):
            guard(state(ENVIRONMENT=environment, SECRET_KEY="changethis"))
        with pytest.raises(ValueError, match=f"at least 32 bytes when {named}"):
            guard(state(ENVIRONMENT=environment, SECRET_KEY="k" * 16))
        with pytest.raises(ValueError, match=f"ENABLE_DEMO_USERS.*{named}"):
            guard(
                state(
                    ENVIRONMENT=environment, SECRET_KEY=strong, ENABLE_DEMO_USERS=True
                )
            )
        accepted = state(ENVIRONMENT=environment, SECRET_KEY=strong)
        assert guard(accepted) is accepted
        development = state(
            ENVIRONMENT="development", ENABLE_DEMO_USERS=True, SECRET_KEY="secret"
        )
        assert guard(development) is development

    def test_generated_settings_module_follows_the_template_rule(self) -> None:
        source = DynamicConfigGenerator(
            {"authentication": "JWT"}, "/tmp/test"
        ).generate_settings_module()

        assert has_secret_key_guard(source)
        assert AUTH_GUARD_METHOD not in source
        assert "MIN_SECRET_KEY_BYTES = 32" in source
        assert 'return ["*"] if "*" in origins else origins' in source
        assert 'list[Literal["*"] | AnyUrl]' in source

    def test_jwt_algorithm_is_restricted_to_hmac(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator({"authentication": "JWT"}, str(tmp_path))
        (field,) = [
            f
            for g in generator.settings_groups()
            for f in g.fields
            if f.name == "JWT_ALGORITHM"
        ]

        assert field.annotation == 'Literal["HS256", "HS384", "HS512"]'
        assert field.env_value == "HS256"
        source = generator.generate_settings_module()
        assert 'JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"' in source
        security = generator.generate_auth_files()["src/auth/security.py"]
        assert 'options={"require": ["exp", "sub", "type"]}' in security


# --------------------------------------------------------------------------
# Rendered auth fragments
# --------------------------------------------------------------------------


def _auth_files(auth: str, db: str = "SQLite", **extra: Any) -> Dict[str, str]:
    config = {"authentication": auth, "database": {"type": db}, **extra}
    return DynamicConfigGenerator(config, "/tmp/test").generate_auth_files()


def _function(source: str, name: str) -> ast.AST:
    return next(
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    )


class TestFastAPIUsersRace:
    def test_unique_violation_becomes_user_already_exists(self) -> None:
        users = _auth_files("FastAPI-Users")["src/auth/users.py"]

        create = ast.unparse(_function(users, "create"))
        assert "except IntegrityError" in create
        assert "await self.session.rollback()" in create
        assert "raise UserAlreadyExists() from exc" in create
        assert "yield UserDatabase(session, User)" in users

    def test_engine_hides_statement_parameters(self) -> None:
        source = DynamicConfigGenerator(
            {"database": {"type": "PostgreSQL"}}, "/tmp/test"
        ).generate_database_config()

        assert source is not None
        assert "hide_parameters=True," in source

    def test_register_shares_the_auth_rate_limit(self) -> None:
        router = _auth_files("FastAPI-Users", utilities=["Rate-Limiting"])[
            "src/auth/router.py"
        ]

        assert (
            router.count("dependencies=[Depends(RateLimit(settings.RATE_LIMIT_AUTH))]")
            == 2
        )

    def test_docstring_lists_the_library_deviations(self) -> None:
        router = _auth_files("FastAPI-Users")["src/auth/router.py"]

        assert "no ``WWW-Authenticate`` header" in router
        assert "without a ``Location`` header" in router
        assert "``Cache-Control: no-store``" in router


class TestSessionInvalidation:
    @pytest.mark.parametrize("db", ["SQLite", "MongoDB", "None"])
    def test_logout_revokes_and_requests_check_the_version(self, db: str) -> None:
        files = _auth_files("Session-based", db)

        repository = files["src/auth/repository.py"]
        assert "async def revoke_sessions(self, user_id: str) -> None:" in repository
        assert "session_version" in files["src/auth/models.py"]
        logout = ast.unparse(_function(files["src/auth/router.py"], "logout"))
        assert "await users.revoke_sessions(user_id)" in logout
        current = ast.unparse(
            _function(files["src/auth/dependencies.py"], "get_current_user")
        )
        assert "user.session_version != version" in current
        assert "settings.SESSION_ABSOLUTE_MAX_AGE" in current
        assert "session fixation" not in files["src/auth/router.py"]

    @pytest.mark.parametrize("db", ["SQLite", "MongoDB", "None"])
    def test_jwt_accounts_carry_no_session_version(self, db: str) -> None:
        files = _auth_files("JWT", db)

        assert "session_version" not in files["src/auth/models.py"]
        assert "revoke_sessions" not in files["src/auth/repository.py"]

    def test_sql_revoke_is_one_atomic_update(self) -> None:
        repository = _auth_files("Session-based")["src/auth/repository.py"]

        assert "values(session_version=User.session_version + 1)" in repository
        assert "from sqlalchemy import select, update\n" in repository

    def test_cookie_is_secure_outside_development(self) -> None:
        middleware = _auth_files("Session-based")["src/auth/middleware.py"]

        assert 'settings.ENVIRONMENT != "development"' in middleware

    @pytest.mark.parametrize(
        ("auth", "column"), [("Session-based", True), ("JWT", False)]
    )
    def test_initial_revision_matches_the_model(self, auth: str, column: bool) -> None:
        artifacts = DynamicConfigGenerator(
            {
                "authentication": auth,
                "database": {"type": "SQLite"},
                "migrations": "Alembic",
            },
            "/tmp/test",
        ).generate_migration_files()
        (revision,) = [
            v for k, v in artifacts.items() if k.startswith("alembic/versions/")
        ]

        expected = 'sa.Column("session_version", sa.Integer(), server_default="0", nullable=False)'
        assert (expected in revision) is column
        ast.parse(revision)

    def test_settings_add_the_absolute_lifetime(self) -> None:
        groups = DynamicConfigGenerator(
            {"authentication": "Session-based"}, "/tmp/test"
        ).settings_groups()
        fields = {f.name: f for g in groups for f in g.fields}

        assert fields["SESSION_ABSOLUTE_MAX_AGE"].default == "2592000"


class TestDemoAccountReservation:
    def test_register_refuses_the_demo_address(self) -> None:
        service = _auth_files("Session-based")["src/auth/service.py"]

        register = ast.unparse(_function(service, "register"))
        assert "== DEMO_USER_EMAIL" in register
        assert "raise EmailAlreadyRegisteredError(DEMO_USER_EMAIL)" in register
        demo = ast.unparse(_function(service, "_authenticate_demo_user"))
        assert "self._create(" in demo
        assert "self.register(" not in demo

    def test_jwt_has_no_demo_account(self) -> None:
        assert "DEMO_USER" not in _auth_files("JWT")["src/auth/service.py"]


class TestPasswordHashingBounds:
    @pytest.mark.parametrize("auth", ["JWT", "Session-based"])
    def test_hashing_is_bounded(self, auth: str) -> None:
        security = _auth_files(auth)["src/auth/security.py"]

        assert (
            "_hash_slots = threading.BoundedSemaphore(MAX_CONCURRENT_HASHES)"
            in security
        )
        for name in ("hash_password", "verify_password", "_dummy_hash"):
            assert "with _hash_slots:" in ast.unparse(_function(security, name))

    @pytest.mark.parametrize("auth", ["JWT", "Session-based"])
    def test_register_has_the_auth_rate_limit(self, auth: str) -> None:
        router = _auth_files(auth, utilities=["Rate-Limiting"])["src/auth/router.py"]

        assert router.count("dependencies=_auth_rate_limit,") == 2


class TestOAuth2Hardening:
    def test_provider_errors_cover_httpx2_and_authlib(self) -> None:
        router = _auth_files("OAuth2")["src/auth/router.py"]

        assert (
            "PROVIDER_ERRORS = (AuthlibBaseError, httpx2.HTTPError, ValueError)"
            in router
        )
        assert "except PROVIDER_ERRORS as exc:" in router
        assert "import httpx\n" not in router

    def test_redirect_uri_comes_from_the_public_base_url(self) -> None:
        router = _auth_files("OAuth2")["src/auth/router.py"]

        callback = ast.unparse(_function(router, "callback_url"))
        assert "settings.OAUTH_REDIRECT_BASE_URL" in callback
        assert "settings.ENVIRONMENT == 'development'" in callback
        login = ast.unparse(_function(router, "login"))
        assert "callback_url(request, provider)" in login
        assert "url_for" not in login

    def test_env_example_documents_the_base_url(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator({"authentication": "OAuth2"}, str(tmp_path))

        generator.apply_env_example()

        example = (tmp_path / ".env.example").read_text(encoding="utf-8")
        assert "# OAUTH_REDIRECT_BASE_URL=\n" in example
        assert "TLS" not in example or "proxy" in example

    def test_catalog_installs_httpx2(self) -> None:
        catalog = FastkitConfig.PACKAGE_CATALOG
        assert "httpx2" in catalog[FeatureAxis.AUTHENTICATION][AuthChoice.OAUTH2]
        assert "httpx" not in catalog[FeatureAxis.AUTHENTICATION][AuthChoice.OAUTH2]
        for tier in (Tier.BASIC, Tier.COVERAGE, Tier.ADVANCED):
            assert "httpx2" in catalog[FeatureAxis.TESTING][tier]


# --------------------------------------------------------------------------
# Rate limiting, WebSocket, Dramatiq, pytest configuration
# --------------------------------------------------------------------------


def _feature_modules(**config: Any) -> Dict[str, str]:
    return DynamicConfigGenerator(config, "/tmp/test").generate_feature_modules()


class TestRateLimitingKeys:
    @pytest.fixture
    def client_key(self) -> Any:
        source = _feature_modules(utilities=["Rate-Limiting"])["src/rate_limiting.py"]
        function = _function(source, "client_key")
        namespace: Dict[str, Any] = {"ipaddress": ipaddress}
        exec(compile(ast.Module([function], []), "rate_limiting.py", "exec"), namespace)
        return namespace["client_key"]

    @pytest.mark.parametrize(
        ("host", "key"),
        [
            ("2001:db8::1", "2001:db8::/64"),
            ("2001:db8::abcd:1", "2001:db8::/64"),
            ("2001:db8:0:1::1", "2001:db8:0:1::/64"),
            ("::ffff:203.0.113.7", "203.0.113.7"),
            ("203.0.113.7", "203.0.113.7"),
            ("testclient", "testclient"),
            (None, "unknown"),
            ("", "unknown"),
        ],
    )
    def test_ipv6_is_grouped_per_64(self, client_key: Any, host: Any, key: str) -> None:
        assert client_key(host) == key

    def test_route_limits_count_per_route_template(self) -> None:
        source = _feature_modules(utilities=["Rate-Limiting"])["src/rate_limiting.py"]

        call = ast.unparse(_function(source, "__call__"))
        assert "getattr(route, 'path', request.url.path)" in source.replace(
            '"', "'"
        ) or ("getattr(route" in call)
        assert "client_key(" in call


class TestWebSocketFragment:
    def test_receive_is_generic_and_the_connection_always_removed(self) -> None:
        source = _feature_modules(utilities=["WebSocket"])["src/features/websocket.py"]

        endpoint = _function(source, "websocket_endpoint")
        text = ast.unparse(endpoint)
        assert "await websocket.receive()" in text
        assert "receive_text" not in text
        assert "WS_1003_UNSUPPORTED_DATA" in text
        assert "WS_1009_MESSAGE_TOO_BIG" in text
        assert "exclude=websocket" in text
        (try_node,) = [n for n in ast.walk(endpoint) if isinstance(n, ast.Try)]
        assert "manager.disconnect(websocket)" in ast.unparse(try_node.finalbody)


class TestDramatiqTasks:
    def test_status_lives_in_the_result_backend(self) -> None:
        modules = _feature_modules(async_tasks="Dramatiq")

        routes = modules["src/features/tasks.py"]
        worker = modules["src/worker.py"]
        assert "_MESSAGES" not in routes and "threading" not in routes
        submit = ast.unparse(_function(routes, "submit_task"))
        assert submit.index("store_result") < submit.index("enqueue")
        assert "result_ttl=TASK_TTL_MS" in worker
        assert "socket_connect_timeout=REDIS_CONNECT_TIMEOUT_SECONDS" in worker

    def test_a_stub_broker_test_is_generated(self) -> None:
        tests = DynamicConfigGenerator(
            {"async_tasks": AsyncTaskChoice.DRAMATIQ, "testing": "Basic"}, "/tmp/test"
        ).generate_feature_tests()

        assert (
            "from dramatiq.brokers.stub import StubBroker"
            in tests["tests/test_tasks.py"]
        )
        ast.parse(tests["tests/test_tasks.py"])


class TestPytestConfig:
    def test_only_the_starlette_httpx_notice_is_filtered(self) -> None:
        ini = DynamicConfigGenerator(
            {"testing": "Basic"}, "/tmp/test"
        ).generate_test_config()

        assert ini is not None
        assert (
            "ignore:Using `httpx` with `starlette.testclient` is deprecated:"
            "starlette.exceptions.StarletteDeprecationWarning"
        ) in ini


# --------------------------------------------------------------------------
# Docker (H2)
# --------------------------------------------------------------------------


class TestDockerFiles:
    def _generate(self, tmp_path: Path, **config: Any) -> Dict[str, str]:
        generator = DynamicConfigGenerator(
            {"deployment": ["Docker", "docker-compose"], **config},
            str(tmp_path),
            main_py_relpath=config.pop("main", "src/main.py"),
        )
        generator.generate_docker_files(app_module=generator.app_module)
        return {
            name: (tmp_path / name).read_text(encoding="utf-8")
            for name in ("Dockerfile", "docker-compose.yml")
        }

    def test_runs_as_a_non_root_user_and_copies_only_the_app(
        self, tmp_path: Path
    ) -> None:
        dockerfile = self._generate(tmp_path)["Dockerfile"]

        assert "COPY . ." not in dockerfile
        assert "COPY src/ src/" in dockerfile
        assert re.search(r"^USER app$", dockerfile, re.M)
        assert dockerfile.index("USER app") < dockerfile.index("CMD")
        assert "useradd --system --uid 10001" in dockerfile
        assert "ENV ENVIRONMENT=production" in dockerfile

    def test_migrations_and_sqlite_data(self, tmp_path: Path) -> None:
        dockerfile = self._generate(
            tmp_path, database={"type": "SQLite"}, migrations="Alembic"
        )["Dockerfile"]

        assert "COPY alembic.ini ./" in dockerfile
        assert "COPY alembic/ alembic/" in dockerfile
        assert "RUN mkdir -p /app/data && chown -R app:app /app/data" in dockerfile
        assert "ENV DATABASE_URL=sqlite+aiosqlite:////app/data/app.db" in dockerfile

    def test_template_item_store_stays_writable(self, tmp_path: Path) -> None:
        (tmp_path / "src" / "mocks").mkdir(parents=True)

        dockerfile = self._generate(tmp_path)["Dockerfile"]

        assert "chown -R app:app /app/src/mocks" in dockerfile

    def test_nested_package_copies_its_top_directory(self, tmp_path: Path) -> None:
        dockerfile = self._generate(tmp_path, main="src/app/main.py")["Dockerfile"]

        assert "COPY src/ src/" in dockerfile

    @pytest.mark.parametrize("db", ["PostgreSQL", "MySQL", "MongoDB", "Redis"])
    def test_compose_never_passes_an_empty_url(self, tmp_path: Path, db: str) -> None:
        compose = yaml.safe_load(
            self._generate(tmp_path, database={"type": db})["docker-compose.yml"]
        )

        for line in compose["services"]["app"]["environment"]:
            name, _, value = line.partition("=")
            assert name.endswith("_URL")
            # A literal service URL: Compose would fill ${NAME...} from .env,
            # whose URLs point at localhost for running the app on the host.
            assert value and not value.startswith("${")
            assert value.startswith(
                ("redis://", "postgresql+asyncpg://", "mysql+aiomysql://", "mongodb://")
            )
        assert compose["services"]["app"]["env_file"] == [".env"]


# Every database, with and without Alembic: (database, migrations).
_COMPOSE_BRANCHES = [
    (db, migrations)
    for db in ("None", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis")
    for migrations in ("None", "Alembic")
]


class TestComposeMigrations:
    """docker-compose.yml applies the Alembic migrations before the app."""

    def _compose(self, tmp_path: Path, **config: Any) -> Dict[str, Any]:
        generator = DynamicConfigGenerator(
            {"deployment": ["Docker", "docker-compose"], **config},
            str(tmp_path),
            main_py_relpath="src/app/main.py",
        )
        generator.generate_docker_files(app_module=generator.app_module)
        text = (tmp_path / "docker-compose.yml").read_text(encoding="utf-8")
        return {"text": text, **yaml.safe_load(text)}

    @pytest.mark.parametrize(("db", "migrations"), _COMPOSE_BRANCHES)
    def test_one_shot_migrate_service_exactly_with_alembic_on_sql(
        self, tmp_path: Path, db: str, migrations: str
    ) -> None:
        # when
        compose = self._compose(tmp_path, database={"type": db}, migrations=migrations)

        # then
        services = compose["services"]
        app = services["app"]
        migrates = migrations == "Alembic" and db in ("PostgreSQL", "MySQL", "SQLite")
        assert ("migrate" in services) is migrates
        assert "alembic" not in json.dumps(app)  # never in the app's start
        app_depends = app.get("depends_on", {})
        if not migrates:
            assert "migrate" not in app_depends
            return
        migrate = services["migrate"]
        # One image: the app builds it, migrate runs it.
        assert app["build"] == "." and "build" not in migrate
        assert migrate["image"] == app["image"]
        assert migrate["pull_policy"] == app["pull_policy"] == "never"
        assert migrate["command"] == ["alembic", "upgrade", "head"]
        assert migrate["env_file"] == app["env_file"] == [".env"]
        assert migrate["environment"] == app["environment"]
        assert migrate["healthcheck"] == {"disable": True}
        assert "ports" not in migrate and "restart" not in migrate
        assert app_depends["migrate"] == {"condition": "service_completed_successfully"}
        server = {"PostgreSQL": "postgres", "MySQL": "mysql"}.get(db)
        if server:
            assert migrate["depends_on"] == {server: {"condition": "service_healthy"}}
            assert app_depends[server] == {"condition": "service_healthy"}
            assert any(
                line.startswith("DATABASE_URL=") and f"@{server}:" in line
                for line in migrate["environment"]
            )
        else:
            assert "depends_on" not in migrate

    @pytest.mark.parametrize("migrations", ["None", "Alembic"])
    def test_sqlite_keeps_its_file_in_a_volume(
        self, tmp_path: Path, migrations: str
    ) -> None:
        compose = self._compose(
            tmp_path, database={"type": "SQLite"}, migrations=migrations
        )

        services = compose["services"]
        url = "DATABASE_URL=sqlite+aiosqlite:////app/data/app.db"
        names = ["app", "migrate"] if migrations == "Alembic" else ["app"]
        assert [name for name in services] == names
        for name in names:
            assert services[name]["volumes"] == ["sqlite_data:/app/data"]
            assert services[name]["environment"] == [url]
        assert compose["volumes"] == {"sqlite_data": None}
        # the same file the Dockerfile points at, in the directory it creates
        dockerfile = (tmp_path / "Dockerfile").read_text(encoding="utf-8")
        assert f"ENV {url}" in dockerfile
        assert "chown -R app:app /app/data" in dockerfile

    @pytest.mark.parametrize("db", ["PostgreSQL", "SQLite"])
    def test_worker_waits_for_the_migrations_too(self, tmp_path: Path, db: str) -> None:
        services = self._compose(
            tmp_path,
            database={"type": db},
            migrations="Alembic",
            async_tasks="Celery",
        )["services"]

        worker = services["worker"]
        assert worker["depends_on"]["migrate"] == {
            "condition": "service_completed_successfully"
        }
        assert worker["depends_on"]["redis"] == {"condition": "service_healthy"}
        assert worker.get("volumes") == services["app"].get("volumes")
        assert services["migrate"].get("depends_on", {}).keys() <= {"postgres"}

    @pytest.mark.parametrize("deployment", [["Docker"], ["docker-compose"]])
    def test_migrations_need_compose_for_a_migrate_service(
        self, tmp_path: Path, deployment: List[str]
    ) -> None:
        generator = DynamicConfigGenerator(
            {
                "deployment": deployment,
                "database": {"type": "PostgreSQL"},
                "migrations": "Alembic",
            },
            str(tmp_path),
        )
        written = generator.generate_docker_files(app_module=generator.app_module)

        if "docker-compose" in deployment:
            compose = yaml.safe_load(
                (tmp_path / "docker-compose.yml").read_text(encoding="utf-8")
            )
            assert "migrate" in compose["services"]
        else:
            assert "docker-compose.yml" not in written

    def test_the_image_holds_what_the_migration_needs(self, tmp_path: Path) -> None:
        # given: the production level (PostgreSQL, Alembic, docker-compose)
        spec = choice_spec(ProjectChoice(ProjectInfo(name="shop"), level="production"))

        # when
        generate(spec, tmp_path / "shop", secret_factory=lambda: "k" * 43)

        # then
        root = tmp_path / "shop"
        requirements = (root / "requirements.txt").read_text(encoding="utf-8")
        assert "alembic" in requirements.split()
        dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
        assert "COPY requirements.txt ." in dockerfile
        assert "COPY alembic.ini ./" in dockerfile
        assert "COPY alembic/ alembic/" in dockerfile
        ignored = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
        assert not {"alembic", "alembic/", "alembic.ini", "*.ini"} & set(ignored)
        compose = yaml.safe_load(
            (root / "docker-compose.yml").read_text(encoding="utf-8")
        )
        assert compose["services"]["migrate"]["command"] == [
            "alembic",
            "upgrade",
            "head",
        ]
        ini = (root / "alembic.ini").read_text(encoding="utf-8")
        assert "script_location = alembic" in ini
        env_py = (root / "alembic" / "env.py").read_text(encoding="utf-8")
        assert "settings.DATABASE_URL" in env_py


# --------------------------------------------------------------------------
# Domain-starter items note (M4)
# --------------------------------------------------------------------------


class TestItemsStoreNote:
    @pytest.mark.parametrize(
        ("preset", "db", "fragment"),
        [
            # SQL-backed items at the domain level: no note.
            ("domain-starter", "PostgreSQL", ""),
            ("domain-starter", "MongoDB", "only for PostgreSQL, MySQL and SQLite"),
            ("domain-starter", "Redis", "keeps its items in memory"),
            # SQL-backed items at the layered level too.
            ("classic-layered", "SQLite", ""),
            ("classic-layered", "MongoDB", "JSON file"),
            ("classic-layered", "Redis", "JSON file"),
            ("domain-starter", "None", ""),
            ("single-module", "SQLite", ""),
        ],
    )
    def test_summary_note(self, preset: str, db: str, fragment: str) -> None:
        # The README says the same in its database section (generation/guide.py).
        strategist = PresetLayoutStrategist(preset)
        config = {"database": {"type": db}}

        note = strategist.items_store_note(config)

        assert (fragment in note) and bool(note) is bool(fragment)
        assert (note in strategist.generation_notes(config)) is bool(fragment)


# --------------------------------------------------------------------------
# Presence checks ignore comments; runserver validates app_module (item 11)
# --------------------------------------------------------------------------


class TestInsertBeforeCors:
    MAIN = (
        "from fastapi import FastAPI\n\napp = FastAPI()\n"
        "{extra}"
        "# CORS\n"
        "app.add_middleware(CORSMiddleware, allow_origins=[])\n"
    )

    def test_a_commented_out_copy_does_not_count(self) -> None:
        content = self.MAIN.format(extra="# add_session_middleware(app)\n")

        updated = insert_before_cors(content, "add_session_middleware(app)")

        assert updated is not None
        # placed above the comment block attached to the CORS statement
        assert (
            "\nadd_session_middleware(app)\n# add_session_middleware(app)\n# CORS"
            in updated
        )

    def test_real_code_counts(self) -> None:
        content = self.MAIN.format(extra="add_session_middleware(app)\n")

        assert insert_before_cors(content, "add_session_middleware(app)") == content


def _project_with_metadata(tmp_path: Path, app_module: Any) -> Path:
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "src" / "main.py").write_text("app = None\n", encoding="utf-8")
    value = repr(app_module) if not isinstance(app_module, str) else f'"{app_module}"'
    (project / "pyproject.toml").write_text(
        f'[project]\nname = "p"\n\n[tool.fastapi-fastkit]\napp_module = {value}\n',
        encoding="utf-8",
    )
    return project


class TestRunserverAppModule:
    @pytest.mark.parametrize(
        "value",
        ["--reload-dir=/", "src.main:app --workers 9", "../evil:app", "/etc/x:app", 5],
    )
    def test_invalid_values_are_refused(self, tmp_path: Path, value: Any) -> None:
        project = _project_with_metadata(tmp_path, value)

        with pytest.raises(CLIExceptions, match="Invalid app_module"):
            _resolve_runserver_app_module(str(project))

    def test_valid_value_is_used(self, tmp_path: Path) -> None:
        project = _project_with_metadata(tmp_path, " src.main:app ")

        assert _resolve_runserver_app_module(str(project)) == "src.main:app"

    def test_missing_module_falls_back_to_discovery(self, tmp_path: Path) -> None:
        project = _project_with_metadata(tmp_path, "src.gone:app")

        assert _resolve_runserver_app_module(str(project)) == "src.main:app"

    @pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
    def test_a_module_outside_the_project_is_refused(self, tmp_path: Path) -> None:
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "evil.py").write_text("app = None\n", encoding="utf-8")
        project = _project_with_metadata(tmp_path, "src.evil:app")
        (project / "src" / "evil.py").symlink_to(outside / "evil.py")

        with pytest.raises(CLIExceptions, match="outside the project"):
            _resolve_runserver_app_module(str(project))

    def test_cli_prints_a_plain_error_and_exits_1(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        project = _project_with_metadata(tmp_path, "src.main:app --reload-dir /")
        (project / ".venv").mkdir()
        monkeypatch.chdir(project)

        with (
            patch(
                "fastapi_fastkit.core.settings.FastkitConfig.USER_WORKSPACE",
                str(project),
            ),
            patch("fastapi_fastkit.cli.subprocess.run") as mock_run,
        ):
            result = CliRunner().invoke(
                fastkit_cli, ["runserver"], input="y\n", catch_exceptions=False
            )

        assert result.exit_code == 1
        assert "Invalid app_module" in result.output
        mock_run.assert_not_called()


class TestFormatImportsAliases:
    def test_aliased_names_get_their_own_statements(self) -> None:
        from fastapi_fastkit.backend.project_builder.config_generator import (
            format_imports,
        )

        block = format_imports(
            [
                "from src.db import engine as app_engine",
                "from src.db import Base, get_db",
                "from src.auth import router as r",
                "from src.auth import dependencies as d",
            ]
        )

        assert block.split("\n") == [
            "from src.auth import dependencies as d",
            "from src.auth import router as r",
            "from src.db import Base, get_db",
            "from src.db import engine as app_engine",
        ]


class TestInjectionHelpersEdgeCases:
    def test_body_split_leaves_other_sources_alone(self) -> None:
        from fastapi_fastkit.backend.project_builder.config_generator import (
            _with_body_on_own_lines,
        )

        for source in ("def broken(:\n", "x = 1\n"):
            assert _with_body_on_own_lines(source) == source

    def test_unchanged_source_is_returned(self) -> None:
        assert _verify_settings_injection("x = 1\n", "x = 1\n", "Settings") == "x = 1\n"

    def test_module_without_imports_gets_one(self) -> None:
        updated = ensure_import("x = 1\n", "import secrets")

        assert "import secrets" in updated
        ast.parse(updated)

    def test_relative_imports_sort_last(self) -> None:
        updated = ensure_import("from . import local\n\nx = 1\n", "import secrets")

        assert updated.index("import secrets") < updated.index("from . import local")
