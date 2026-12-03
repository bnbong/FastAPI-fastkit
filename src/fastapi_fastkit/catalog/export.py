# --------------------------------------------------------------------------
# JSON export of the catalog (docs tables and the web generator read it).
#
# The output depends on the catalog and fastkit's version only: no paths,
# no timestamps, keys in a fixed order, lists in catalog order.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
from typing import Any, Mapping

from .model import Catalog


def _values(mapping: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: list(value) if isinstance(value, tuple) else value
        for key, value in mapping.items()
    }


def catalog_to_dict(catalog: Catalog) -> dict[str, Any]:
    """
    The catalog as plain JSON-ready data.

    :param catalog: Catalog to export
    :return: Mapping with the keys ``schema_version``, ``fastkit_version``,
        ``lang``, ``defaults``, ``levels``, ``presets``, ``preset_aliases``,
        ``templates``, ``package_managers``, ``axes``, ``rules``,
        ``concepts`` and ``guide``
    """
    # Imported here: the package ``__init__`` holds only the version string,
    # and the catalog must not import anything else from fastkit.
    from fastapi_fastkit import __version__

    return {
        "schema_version": catalog.schema_version,
        "fastkit_version": __version__,
        "lang": catalog.lang,
        "defaults": {
            "level": catalog.defaults.level,
            "preset": catalog.defaults.preset,
            "package_manager": catalog.defaults.package_manager,
            "base_dependencies": list(catalog.defaults.base_dependencies),
        },
        "levels": [
            {
                "id": level.id,
                "label": level.label,
                "description": level.description,
                "template": level.template,
                "preset": level.preset,
                "asks_database": level.asks_database,
                "bundle": _values(level.bundle),
                "concepts": list(level.concepts),
                "read_first": level.read_first,
                "extend": level.extend,
            }
            for level in catalog.levels
        ],
        "presets": [
            {"id": preset.id, "template": preset.template, "summary": preset.summary}
            for preset in catalog.presets
        ],
        "preset_aliases": dict(catalog.preset_aliases),
        "templates": [
            {
                "id": template.id,
                "kind": template.kind,
                "description": template.description,
                "concepts": list(template.concepts),
                "read_first": template.read_first,
                "extend": template.extend,
                "addroute": template.addroute,
            }
            for template in catalog.templates
        ],
        "package_managers": [
            {
                "id": manager.id,
                "dependency_file": manager.dependency_file,
                "description": manager.description,
            }
            for manager in catalog.package_managers
        ],
        "axes": [
            {
                "id": axis.id,
                "label": axis.label,
                "description": axis.description,
                "section": axis.section,
                "multi": axis.multi,
                "default": axis.default,
                "options": [
                    {
                        "id": option.id,
                        "label": option.label,
                        "summary": option.summary,
                        "runtime": list(option.runtime),
                        "dev": list(option.dev),
                        "tags": list(option.tags),
                        "concepts": list(option.concepts),
                        "none": option.none,
                        "built_in": option.built_in,
                        "guide": option.guide,
                        "docs": option.docs,
                    }
                    for option in axis.options
                ],
            }
            for axis in catalog.axes
        ],
        "rules": [
            {
                "id": rule.id,
                "kind": rule.kind,
                "when": _values(rule.when),
                "require": _values(rule.require),
                "add": _values(rule.add),
                "runtime": list(rule.runtime),
                "dev": list(rule.dev),
                "message": rule.message,
            }
            for rule in catalog.rules
        ],
        "concepts": [
            {"id": concept.id, "title": concept.title, "url": concept.url}
            for concept in catalog.concepts
        ],
        "guide": dict(catalog.guide),
    }


def dumps(catalog: Catalog) -> str:
    """The catalog as indented JSON text ending in a newline."""
    return json.dumps(catalog_to_dict(catalog), indent=2, ensure_ascii=False) + "\n"
