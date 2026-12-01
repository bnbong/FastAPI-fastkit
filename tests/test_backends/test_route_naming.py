# --------------------------------------------------------------------------
# addroute naming (route -> singular PascalCase entity) and layout
# resolution (metadata first, then a ``domains/`` package).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import keyword
from pathlib import Path
from typing import Optional
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.route_generators import (
    RouteNames,
    derive_entity_name,
    resolve_route_layout,
    resolve_route_names,
    route_details,
    singularize,
)
from fastapi_fastkit.core.exceptions import BackendExceptions
from tests.test_backends.test_route_generators import make_project


@pytest.mark.parametrize(
    "word, expected",
    [
        ("orders", "order"),
        ("users", "user"),
        ("categories", "category"),
        ("addresses", "address"),
        ("boxes", "box"),
        ("matches", "match"),
        ("wishes", "wish"),
        ("buzzes", "buzz"),
        ("people", "person"),
        ("children", "child"),
        ("People", "Person"),
        ("news", "news"),
        ("data", "data"),
        ("status", "status"),
        ("analysis", "analysis"),
        ("class", "class"),
        ("ties", "tie"),
        ("s", "s"),
        ("order", "order"),
        ("orderItems", "orderItem"),
    ],
)
def test_singularize(word: str, expected: str) -> None:
    assert singularize(word) == expected


@pytest.mark.parametrize(
    "route, entity",
    [
        ("orders", "Order"),
        ("health_checks", "HealthCheck"),
        ("order_items", "OrderItem"),
        ("people", "Person"),
        ("news", "News"),
        ("user", "User"),
        ("v2_items", "V2Item"),
        ("__orders__", "Order"),
        ("_", "Entity"),
        ("_2", "Entity2"),
        ("none", "NoneEntity"),
        ("trues", "TrueEntity"),
        ("orderItems", "OrderItem"),
    ],
)
def test_derive_entity_name(route: str, entity: str) -> None:
    name = derive_entity_name(route)
    assert name == entity
    assert name.isidentifier() and not keyword.iskeyword(name)
    assert name[0].isupper()


def test_route_names_derive_every_spelling() -> None:
    names = RouteNames("health_checks", "HealthCheck")
    assert (names.snake, names.label, names.title, names.path) == (
        "health_check",
        "health check",
        "Health check",
        "/health_checks",
    )
    assert RouteNames("requests", "HTTPRequest").snake == "http_request"
    assert route_details(names, "domain") == {
        "Layout": "domain",
        "Path": "/health_checks",
        "Entity": "HealthCheck",
        "Schemas": "HealthCheckCreate, HealthCheckUpdate, HealthCheckRead",
    }


def test_entity_option_wins_over_derivation() -> None:
    assert resolve_route_names("people", "Member").entity == "Member"
    assert resolve_route_names("people").entity == "Person"


@pytest.mark.parametrize("entity", ["order", "Order-Item", "1Order", "Ord er", ""])
def test_invalid_entity_is_rejected(entity: str) -> None:
    with pytest.raises(BackendExceptions, match="PascalCase"):
        resolve_route_names("orders", entity)


@pytest.mark.parametrize("route", ["bad-name", "class", "1orders"])
def test_invalid_route_name_is_rejected(route: str) -> None:
    with pytest.raises(BackendExceptions, match="Python identifier"):
        resolve_route_names(route)


# ------------------------------------------------------------
# Layout resolution
# ------------------------------------------------------------


def _with_domains(package: Path) -> None:
    (package / "domains").mkdir()
    (package / "domains" / "__init__.py").write_text("", encoding="utf-8")


@pytest.mark.parametrize(
    "preset, template, domains, expected",
    [
        # The four preset layouts, recorded in metadata.
        ("domain-starter", None, True, "domain"),
        ("classic-layered", None, False, "classic-layer"),
        ("minimal", None, False, "classic-layer"),
        ("single-module", None, False, "classic-layer"),
        # Metadata is the first signal: a classic preset stays classic.
        ("classic-layered", None, True, "classic-layer"),
        # Template-only projects: the domain-starter template, then the
        # project's own domains/ package (fastapi-sqlmodel, fastapi-auth-jwt).
        (None, "fastapi-domain-starter", False, "domain"),
        (None, "fastapi-sqlmodel", True, "domain"),
        (None, "fastapi-auth-jwt", True, "domain"),
        (None, "fastapi-default", False, "classic-layer"),
        (None, None, True, "domain"),
        (None, None, False, "classic-layer"),
    ],
)
def test_layout_resolution(
    tmp_path: Path,
    preset: Optional[str],
    template: Optional[str],
    domains: bool,
    expected: str,
) -> None:
    package = make_project(tmp_path, preset=preset)
    if template is not None:
        metadata = tmp_path / "pyproject.toml"
        metadata.write_text(
            metadata.read_text(encoding="utf-8") + f'template = "{template}"\n',
            encoding="utf-8",
        )
    if domains:
        _with_domains(package)
    with patch("fastapi_fastkit.backend.route_generators.print_warning") as warning:
        assert resolve_route_layout(str(tmp_path)) == expected
    warning.assert_not_called()


@pytest.mark.parametrize(
    "domains, expected", [(True, "domain"), (False, "classic-layer")]
)
def test_unknown_preset_falls_back_to_the_project_shape(
    tmp_path: Path, domains: bool, expected: str
) -> None:
    package = make_project(tmp_path, preset="future-preset")
    if domains:
        _with_domains(package)
    with patch("fastapi_fastkit.backend.route_generators.print_warning") as warning:
        assert resolve_route_layout(str(tmp_path)) == expected
    assert warning.called is (not domains)


def test_domains_package_of_a_project_without_metadata(tmp_path: Path) -> None:
    """Discovery finds ``src/app/main.py`` and its ``domains`` sibling."""
    package = tmp_path / "src" / "app"
    package.mkdir(parents=True)
    (package / "main.py").write_text(
        "from fastapi import FastAPI\napp = FastAPI()\n", encoding="utf-8"
    )
    (package / "domains").mkdir()
    assert resolve_route_layout(str(tmp_path)) == "domain"
    assert resolve_route_layout(str(tmp_path), "classic-layer") == "classic-layer"
