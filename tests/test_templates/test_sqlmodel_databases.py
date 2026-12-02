# --------------------------------------------------------------------------
# fastapi-sqlmodel supports SQLite, PostgreSQL and MySQL through one
# DATABASE_URL. These checks keep its dependency files, compose file and
# .env.example telling the same story; the engine logic itself is tested
# by the template's own tests/test_database.py.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import tomllib
from pathlib import Path
from typing import Dict

import pytest
import yaml

from fastapi_fastkit.core.settings import FastkitConfig

TEMPLATE = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / "fastapi-sqlmodel"

#: pyproject extra -> (driver package, URL scheme, compose service)
DATABASES = {
    "postgresql": ("asyncpg", "postgresql+asyncpg", "postgres"),
    "mysql": ("asyncmy", "mysql+asyncmy", "mysql"),
}


def _read(name: str) -> str:
    return (TEMPLATE / name).read_text(encoding="utf-8")


def _floor(requirement: str) -> str:
    return requirement.split(">=", 1)[1]


def _commented_pins() -> Dict[str, str]:
    return dict(
        re.findall(r"^# ([A-Za-z0-9_-]+)==(\S+)$", _read("requirements.txt-tpl"), re.M)
    )


def test_default_install_has_only_the_sqlite_driver() -> None:
    project = tomllib.loads(_read("pyproject.toml-tpl"))["project"]
    names = [re.split(r"[<>=\[]", d, maxsplit=1)[0] for d in project["dependencies"]]

    assert "aiosqlite" in names
    assert not {"asyncpg", "asyncmy", "aiomysql", "psycopg"} & set(names)


@pytest.mark.parametrize("extra", sorted(DATABASES))
def test_each_driver_is_an_extra_with_a_matching_requirements_pin(extra: str) -> None:
    driver = DATABASES[extra][0]
    extras = tomllib.loads(_read("pyproject.toml-tpl"))["project"][
        "optional-dependencies"
    ]
    requirements = {r.split(">=")[0]: _floor(r) for r in extras[extra]}
    pins = _commented_pins()

    assert driver in requirements
    for package, floor in requirements.items():
        assert pins.get(package) == floor, package


@pytest.mark.parametrize("extra", sorted(DATABASES))
def test_env_example_url_matches_the_compose_service(extra: str) -> None:
    _, scheme, service_name = DATABASES[extra]
    compose = yaml.safe_load(_read("docker-compose.yml-tpl"))
    service = compose["services"][service_name]
    env = service["environment"]
    user = env.get("POSTGRES_USER") or env["MYSQL_USER"]
    password = env.get("POSTGRES_PASSWORD") or env["MYSQL_PASSWORD"]
    database = env.get("POSTGRES_DB") or env["MYSQL_DATABASE"]
    port = service["ports"][0].rsplit(":", 1)[1]

    assert service["profiles"] == [service_name]
    assert service["ports"][0].startswith("127.0.0.1:")
    assert (
        f"# DATABASE_URL={scheme}://{user}:{password}@127.0.0.1:{port}/{database}"
        in _read(".env.example-tpl")
    )


def test_env_example_keeps_sqlite_as_the_active_default() -> None:
    active = re.findall(r"^DATABASE_URL=(.*)$", _read(".env.example-tpl"), re.M)

    assert active == ["sqlite+aiosqlite:///./app.db"]
