# --------------------------------------------------------------------------
# Selections and rule evaluation.
#
# A selection maps axis ids to a choice id (single-select axes) or a tuple of
# choice ids (multi-select axes). ``evaluate`` applies the catalog's rules to
# it: ``implies`` rules first (to a fixed point), then ``requires``, ``adds``
# and ``note`` rules in catalog order.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .model import Axis, Catalog, CatalogError, Rule, SelectionValue

#: A (possibly partial) selection: ``{axis_id: choice or (choices...)}``.
Selection = Mapping[str, SelectionValue]

#: ``when`` value matching any selection except ``None`` / an empty list.
WILDCARD = "*"


def _active(catalog: Catalog | None) -> Catalog:
    if catalog is not None:
        return catalog
    from .loader import load_catalog

    return load_catalog()


def _none_id(axis: Axis) -> str:
    return axis.options[-1].id


def _axis_value(axis: Axis, raw: Any) -> SelectionValue:
    """One axis' value from a config, in selection form."""
    if isinstance(raw, Mapping):
        raw = raw.get("type")
    none_id = _none_id(axis)
    if axis.multi:
        if raw is None:
            return ()
        items = [raw] if isinstance(raw, str) else raw
        if not isinstance(items, (list, tuple)):
            return ()
        selected: list[str] = []
        for item in items:
            if isinstance(item, str) and item != none_id and item not in selected:
                selected.append(item)
        return tuple(selected)
    return raw if isinstance(raw, str) and raw else none_id


def selection_from_config(
    config: Mapping[str, Any], catalog: Catalog | None = None
) -> dict[str, SelectionValue]:
    """
    Read every axis of a project configuration into a selection.

    Accepts the canonical shape and the interactive builder's: ``database``
    as ``{"type": ...}`` (any axis may use that spelling), multi axes as a
    list or a single string. Missing single axes read as ``"None"``, missing
    multi axes as ``()``; the ``deployment`` axis is included.

    :param config: Project configuration mapping
    :param catalog: Catalog to read the axes from (default: English catalog)
    :return: ``{axis_id: value}`` for every axis of the catalog
    """
    active = _active(catalog)
    return {axis.id: _axis_value(axis, config.get(axis.id)) for axis in active.axes}


@dataclass(frozen=True, slots=True)
class RuleOutcome:
    """What the rules make of a selection."""

    errors: tuple[str, ...]
    notes: tuple[str, ...]
    implied: Mapping[str, tuple[str, ...]]
    runtime: tuple[str, ...]
    dev: tuple[str, ...]


def _complete(selection: Selection, catalog: Catalog) -> dict[str, SelectionValue]:
    completed: dict[str, SelectionValue] = {}
    for axis in catalog.axes:
        value = selection.get(axis.id)
        if axis.multi:
            if value is None:
                completed[axis.id] = ()
            elif isinstance(value, str):
                completed[axis.id] = () if value == _none_id(axis) else (value,)
            else:
                completed[axis.id] = tuple(v for v in value if v != _none_id(axis))
        else:
            completed[axis.id] = value if isinstance(value, str) else _none_id(axis)
    return completed


def _values(value: SelectionValue) -> tuple[str, ...]:
    return value if isinstance(value, tuple) else (value,)


def _condition_holds(
    axis: Axis, value: SelectionValue, accepted: tuple[str, ...]
) -> bool:
    if accepted == (WILDCARD,):
        return bool(value) if axis.multi else value != _none_id(axis)
    return any(item in accepted for item in _values(value))


def _matches(
    rule: Rule, selection: Mapping[str, SelectionValue], catalog: Catalog
) -> bool:
    return all(
        _condition_holds(catalog.axis(axis_id), selection[axis_id], accepted)
        for axis_id, accepted in rule.when.items()
    )


def _described(axis: Axis, value: SelectionValue) -> str:
    name = axis.id.replace("_", " ")
    values = _values(value)
    if not values or values == (_none_id(axis),):
        return f"no {name}"
    return f"{name} '{', '.join(values)}'"


#: Placeholders a ``requires`` message is formatted with.
_REQUIRES_PLACEHOLDERS = ("allowed", "selected")


def _requires_message(message: str, allowed: str, selected: str) -> str:
    return message.format(allowed=allowed, selected=selected)


def check_message(kind: str, message: str | None, where: str) -> None:
    """
    Check that a rule message can be shown when its rule fires.

    ``requires`` messages are formatted with ``{allowed}`` and ``{selected}``
    (both strings); ``note`` messages are shown as written.

    :param kind: Rule kind
    :param message: The message (``None`` for kinds without one)
    :param where: Location for the error message
    :raises CatalogError: If formatting the message would fail
    """
    if kind != "requires" or message is None:
        return
    try:
        _requires_message(message, *_REQUIRES_PLACEHOLDERS)
    except (KeyError, IndexError, ValueError, AttributeError, TypeError) as error:
        raise CatalogError(
            f"{where}: cannot be formatted with "
            f"{', '.join('{' + name + '}' for name in _REQUIRES_PLACEHOLDERS)} "
            f"({type(error).__name__}: {error})"
        ) from error


def _apply_implications(
    selection: dict[str, SelectionValue], catalog: Catalog
) -> dict[str, list[str]]:
    implied: dict[str, list[str]] = {}
    implies = [rule for rule in catalog.rules if rule.kind == "implies"]
    # A pass is a pure function of the selection, so a selection seen before
    # means the passes run in a circle and never reach a fixed point.
    seen = {tuple(selection.items())}
    while True:
        changed = False
        for rule in implies:
            if not _matches(rule, selection, catalog):
                continue
            for axis_id, values in rule.add.items():
                axis = catalog.axis(axis_id)
                current = selection[axis_id]
                if axis.multi:
                    assert isinstance(current, tuple)
                    missing = [v for v in values if v not in current]
                    if missing:
                        selection[axis_id] = current + tuple(missing)
                        implied.setdefault(axis_id, []).extend(missing)
                        changed = True
                elif current != values[0]:
                    selection[axis_id] = values[0]
                    implied.setdefault(axis_id, []).append(values[0])
                    changed = True
        if not changed:
            return implied
        state = tuple(selection.items())
        if state in seen:
            raise CatalogError(
                "catalog: the 'implies' rules do not settle for this selection "
                f"(rules: {', '.join(rule.id for rule in implies)})"
            )
        seen.add(state)


def _accepted_choices(axis: Axis, accepted: tuple[str, ...]) -> set[str]:
    if accepted == (WILDCARD,):
        return {option.id for option in axis.options if not option.none}
    return set(accepted)


def _can_hold_together(first: Rule, second: Rule, catalog: Catalog) -> bool:
    """Whether some selection satisfies the conditions of both rules."""
    for axis_id in first.when.keys() & second.when.keys():
        axis = catalog.axis(axis_id)
        if axis.multi:
            continue
        both = _accepted_choices(axis, first.when[axis_id]) & _accepted_choices(
            axis, second.when[axis_id]
        )
        if not both:
            return False
    return True


def check_implications(catalog: Catalog) -> None:
    """
    Reject ``implies`` rules that would set one single-select axis to two
    values for the same selection (evaluation would flip between them).

    :param catalog: Catalog whose rules are checked
    :raises CatalogError: For the first conflicting pair
    """
    implies = [rule for rule in catalog.rules if rule.kind == "implies"]
    for position, first in enumerate(implies):
        for second in implies[position + 1 :]:
            for axis_id in first.add.keys() & second.add.keys():
                if catalog.axis(axis_id).multi:
                    continue
                if first.add[axis_id] == second.add[axis_id]:
                    continue
                if _can_hold_together(first, second, catalog):
                    raise CatalogError(
                        f"rules '{first.id}' and '{second.id}' can apply to the "
                        f"same selection and set '{axis_id}' to different values"
                    )


def _extend_unique(target: list[str], items: tuple[str, ...]) -> None:
    for item in items:
        if item not in target:
            target.append(item)


def evaluate(selection: Selection, catalog: Catalog | None = None) -> RuleOutcome:
    """
    Apply the catalog's rules to a selection.

    :param selection: ``{axis_id: value}``; missing axes read as ``None``
    :param catalog: Catalog whose rules (and message language) apply
        (default: English catalog)
    :return: Errors and notes in rule order, values ``implies`` rules added,
        and the packages ``adds`` rules contribute
    """
    active = _active(catalog)
    current = _complete(selection, active)
    implied = _apply_implications(current, active)

    errors: list[str] = []
    notes: list[str] = []
    runtime: list[str] = []
    dev: list[str] = []
    for rule in active.rules:
        if rule.kind == "implies" or not _matches(rule, current, active):
            continue
        if rule.kind == "requires":
            for axis_id, allowed in rule.require.items():
                axis = active.axis(axis_id)
                if _condition_holds(axis, current[axis_id], allowed):
                    continue
                assert rule.message is not None
                errors.append(
                    _requires_message(
                        rule.message,
                        allowed=", ".join(allowed),
                        selected=_described(axis, current[axis_id]),
                    )
                )
        elif rule.kind == "adds":
            _extend_unique(runtime, rule.runtime)
            _extend_unique(dev, rule.dev)
        else:
            assert rule.message is not None
            notes.append(rule.message)

    return RuleOutcome(
        errors=tuple(errors),
        notes=tuple(notes),
        implied=MappingProxyType(
            {axis_id: tuple(values) for axis_id, values in implied.items()}
        ),
        runtime=tuple(runtime),
        dev=tuple(dev),
    )
