# --------------------------------------------------------------------------
# The fastkit catalog: levels, presets, templates, package managers, feature
# axes with their options and packages, rules and FastAPI concepts.
#
# ``catalog.toml`` is the single source for CLI prompts, config validation,
# docs tables and the web generator. The package is pure stdlib and imports
# nothing else from fastkit, so it loads first and under Pyodide.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from .export import catalog_to_dict, dumps
from .i18n import apply_overlay, translatable_strings
from .loader import LANGUAGES, available_languages, load_catalog, parse_catalog
from .model import (
    Axis,
    Catalog,
    CatalogError,
    Concept,
    Defaults,
    Level,
    Option,
    PackageManager,
    Preset,
    Rule,
    SelectionValue,
    Template,
    canonical_name,
    requirement_name,
)
from .rules import RuleOutcome, Selection, evaluate, selection_from_config

__all__ = [
    "LANGUAGES",
    "Axis",
    "Catalog",
    "CatalogError",
    "Concept",
    "Defaults",
    "Level",
    "Option",
    "PackageManager",
    "Preset",
    "Rule",
    "RuleOutcome",
    "Selection",
    "SelectionValue",
    "Template",
    "apply_overlay",
    "available_languages",
    "canonical_name",
    "catalog_to_dict",
    "dumps",
    "evaluate",
    "load_catalog",
    "parse_catalog",
    "requirement_name",
    "selection_from_config",
    "translatable_strings",
]
