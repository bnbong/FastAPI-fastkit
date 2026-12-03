# --------------------------------------------------------------------------
# Translation overlays for the catalog.
#
# English text lives in ``catalog.toml``. ``i18n/<lang>.toml`` overlays
# replace the text fields listed in ``_FIELDS``; a key the overlay leaves out
# keeps its English text, and a key the base catalog does not have is an
# error (no orphans). Ids, package names and URLs are never translated.
# The ``[guide]`` table is flat (``key = "text"``); its placeholders must
# match the English text.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import string
from dataclasses import replace
from types import MappingProxyType
from typing import Any, Mapping, TypeVar

from .loader import check_guide_text, guide_placeholders
from .model import Axis, Catalog, CatalogError, Option
from .rules import check_message

#: Translatable fields per kind (the overlay's top-level tables).
_FIELDS: dict[str, tuple[str, ...]] = {
    "levels": ("label", "description", "read_first", "extend"),
    "presets": ("summary",),
    "templates": ("description", "read_first", "extend"),
    "package_managers": ("description",),
    "axes": ("label", "description"),
    "rules": ("message",),
    "concepts": ("title",),
}
_OPTION_FIELDS = ("label", "summary", "guide")

#: The flat table of guide texts (``Catalog.guide``).
_GUIDE = "guide"

_T = TypeVar("_T")


def _placeholders(text: str, where: str) -> set[str]:
    try:
        return {
            field
            for _, field, _, _ in string.Formatter().parse(text)
            if field is not None
        }
    except ValueError as error:
        raise CatalogError(f"{where}: not a valid format string ({error})") from error


def _text_fields(
    entry: Mapping[str, Any], allowed: tuple[str, ...], where: str
) -> dict[str, str]:
    if not isinstance(entry, Mapping):
        raise CatalogError(f"{where}: expected a table")
    result: dict[str, str] = {}
    for key, value in entry.items():
        if key not in allowed:
            raise CatalogError(f"{where}: '{key}' is not translatable")
        if not isinstance(value, str) or not value:
            raise CatalogError(f"{where}.{key}: must be a non-empty string")
        result[key] = value
    return result


def _translated(item: _T, fields: dict[str, str], where: str) -> _T:
    for key in fields:
        if not getattr(item, key):
            raise CatalogError(
                f"{where}.{key}: the base catalog has no English text to translate"
            )
    return replace(item, **fields)  # type: ignore[type-var]


def _overlay_options(axis: Axis, raw: Any, where: str) -> tuple[Option, ...]:
    if not isinstance(raw, Mapping):
        raise CatalogError(f"{where}: expected a table")
    options = list(axis.options)
    index = {option.id: position for position, option in enumerate(options)}
    for option_id, entry in raw.items():
        option_where = f'{where}."{option_id}"'
        if option_id not in index:
            raise CatalogError(f"{option_where}: unknown option")
        fields = _text_fields(entry, _OPTION_FIELDS, option_where)
        position = index[option_id]
        options[position] = _translated(options[position], fields, option_where)
    return tuple(options)


def _overlay_guide(catalog: Catalog, raw: Any, where: str) -> Mapping[str, str]:
    if not isinstance(raw, Mapping):
        raise CatalogError(f"{where}: expected a table")
    guide = dict(catalog.guide)
    for key, text in raw.items():
        key_where = f"{where}.{key}"
        if key not in guide:
            raise CatalogError(f"{key_where}: unknown key")
        if not isinstance(text, str) or not text:
            raise CatalogError(f"{key_where}: must be a non-empty string")
        check_guide_text(key, text, key_where)
        english = guide_placeholders(guide[key], key_where)
        if guide_placeholders(text, key_where) != english:
            raise CatalogError(
                f"{key_where}: placeholders must match the English text "
                f"({', '.join(sorted(english)) or 'none'})"
            )
        guide[key] = text
    return MappingProxyType(guide)


def apply_overlay(catalog: Catalog, overlay: Mapping[str, Any], lang: str) -> Catalog:
    """
    Return ``catalog`` with the overlay's text applied (pure).

    :param catalog: The English base catalog
    :param overlay: Parsed overlay, shaped like :func:`translatable_strings`
    :param lang: Language recorded on the result
    :return: The translated catalog
    :raises CatalogError: For an unknown kind, id or field, a non-string
        value, or a rule message whose placeholders differ from English
    """
    changes: dict[str, Any] = {"lang": lang}
    for kind, entries in overlay.items():
        if kind == _GUIDE:
            changes[_GUIDE] = _overlay_guide(catalog, entries, f"i18n/{lang}.guide")
            continue
        if kind not in _FIELDS:
            raise CatalogError(f"i18n/{lang}: unknown table '{kind}'")
        if not isinstance(entries, Mapping):
            raise CatalogError(f"i18n/{lang}.{kind}: expected a table")
        items = list(getattr(catalog, kind))
        index = {item.id: position for position, item in enumerate(items)}
        for item_id, entry in entries.items():
            where = f'i18n/{lang}.{kind}."{item_id}"'
            if item_id not in index:
                raise CatalogError(f"{where}: unknown id")
            position = index[item_id]
            item = items[position]
            if kind == "axes" and isinstance(entry, Mapping) and "options" in entry:
                entry = dict(entry)
                options = _overlay_options(
                    item, entry.pop("options"), f"{where}.options"
                )
                item = replace(item, options=options)
            fields = _text_fields(entry, _FIELDS[kind], where)
            if kind == "rules" and "message" in fields:
                english = _placeholders(item.message or "", f"{where}.message")
                if _placeholders(fields["message"], f"{where}.message") != english:
                    raise CatalogError(
                        f"{where}.message: placeholders must match the English "
                        f"message ({', '.join(sorted(english)) or 'none'})"
                    )
                check_message(item.kind, fields["message"], f"{where}.message")
            items[position] = _translated(item, fields, where)
        changes[kind] = tuple(items)
    return replace(catalog, **changes)


def translatable_strings(catalog: Catalog) -> dict[str, Any]:
    """
    The overlay skeleton filled with the catalog's (English) text.

    Covers every translatable field that has text: level labels,
    descriptions and next-steps texts, preset summaries, template
    descriptions and next-steps texts, package-manager descriptions, axis
    labels and descriptions, option summaries, guide texts and the labels of
    ``None`` options, rule messages, concept titles and the guide table.

    :param catalog: Catalog to read
    :return: ``{kind: {id: {field: text}}}``; axes carry an ``options``
        table; ``guide`` is flat: ``{key: text}``
    """
    result: dict[str, Any] = {}
    for kind, fields in _FIELDS.items():
        entries: dict[str, Any] = {}
        for item in getattr(catalog, kind):
            values: dict[str, Any] = {
                field: getattr(item, field) for field in fields if getattr(item, field)
            }
            if kind == "axes":
                options: dict[str, Any] = {}
                for option in item.options:
                    texts: dict[str, str] = {}
                    if option.none:
                        texts["label"] = option.label
                    if option.summary is not None:
                        texts["summary"] = option.summary
                    if option.guide is not None:
                        texts["guide"] = option.guide
                    if texts:
                        options[option.id] = texts
                if options:
                    values["options"] = options
            if values:
                entries[item.id] = values
        result[kind] = entries
    result[_GUIDE] = dict(catalog.guide)
    return result
