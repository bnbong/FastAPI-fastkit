# --------------------------------------------------------------------------
# Small AST helpers shared by the doctor checks.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
from typing import Optional


def call_name(call: ast.Call) -> str:
    """The called name: ``f`` for ``f()``, ``attr`` for ``obj.attr()``."""
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def dotted_name(node: ast.AST) -> str:
    """``a.b.c`` for a Name / Attribute chain, else an empty string."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def keyword(call: ast.Call, name: str) -> Optional[ast.keyword]:
    return next((kw for kw in call.keywords if kw.arg == name), None)


def has_kwargs_unpack(call: ast.Call) -> bool:
    return any(kw.arg is None for kw in call.keywords)


def str_constant(node: Optional[ast.AST]) -> Optional[str]:
    """The value of a string literal node, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def is_env_read(call: ast.Call) -> bool:
    """``os.getenv(...)``, ``getenv(...)`` or ``os.environ.get(...)``."""
    name = dotted_name(call.func)
    return name in ("os.getenv", "getenv") or name.endswith("environ.get")


def target_name(node: ast.AST) -> str:
    """Name assigned to by an assignment target (``x``, ``obj.x``)."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


__all__ = [
    "call_name",
    "dotted_name",
    "has_kwargs_unpack",
    "is_env_read",
    "keyword",
    "str_constant",
    "target_name",
]
