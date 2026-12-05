# --------------------------------------------------------------------------
# Doctor checks about project files: line endings, packaging and tooling.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import fnmatch
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    declared_requires_python,
    replace_project_dependencies,
)
from fastapi_fastkit.core.settings import DEFAULT_PYTHON_VERSION
from fastapi_fastkit.utils.textio import CRLF, read_text_preserving_newlines

from .context import GitUnavailable, ProjectContext
from .model import Check, CheckSkipped, Finding, FixRefused, PlannedEdit, Severity

#: Template whose ``.gitattributes`` is used when the project's own
#: template is unknown or ships none (every template that ships one ships
#: the same file).
FALLBACK_TEMPLATE = "fastapi-default"

#: File names the templates' ``.gitattributes`` pins to LF: they run under a
#: POSIX shell or inside a Linux container.
LF_PINNED_NAMES = (
    "*.sh",
    "*.bash",
    "Dockerfile*",
    "*.dockerfile",
    ".dockerignore",
    "docker-compose*.yml",
    "docker-compose*.yaml",
    "compose*.yml",
    "compose*.yaml",
    "Makefile",
    ".env",
    ".env.*",
    "*.env",
)

# ----------------------------------------------------------------------
# 7a. .gitattributes missing
# ----------------------------------------------------------------------


def needs_lf_line_endings(relative_path: str) -> bool:
    """Whether a file is one the ``.gitattributes`` of the templates pins to LF.

    A project without any such file (``fastapi-hello``) has nothing a CRLF
    checkout could break, so it needs no ``.gitattributes``.
    """
    name = relative_path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in LF_PINNED_NAMES)


def template_gitattributes(ctx: ProjectContext) -> Optional[str]:
    """The ``.gitattributes`` fastkit templates ship, read from the template."""
    if not ctx.template_root:
        return None
    for template in (ctx.template, FALLBACK_TEMPLATE):
        if not template:
            continue
        path = os.path.join(ctx.template_root, template, ".gitattributes-tpl")
        if os.path.isfile(path):
            try:
                text, _ = read_text_preserving_newlines(path)
            except (OSError, UnicodeDecodeError):
                continue
            return text.replace(CRLF, "\n")
    return None


class GitattributesMissingCheck(Check):
    id = "gitattributes-missing"
    title = "No .gitattributes pins LF line endings"
    passed = "A .gitattributes file applies to the project"
    severity = Severity.LOW
    fixable = True
    remediation = (
        "Add the .gitattributes fastkit templates ship (the fix writes it). It "
        "keeps shell scripts, Dockerfiles, compose files and .env files at LF "
        "even with core.autocrlf=true, so they still run in Linux containers "
        "when the project is checked out on Windows. In an existing "
        "repository, run `git add --renormalize .` afterwards and commit, or "
        "files already committed with CRLF show up as modified."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        if ctx.exists(".gitattributes"):
            return []
        if not ctx.walk_files(needs_lf_line_endings):
            raise CheckSkipped(
                "the project has no shell scripts, Dockerfiles, compose files, "
                "Makefile or .env files, whose line endings matter"
            )
        try:
            # Inside a work tree a parent .gitattributes (a monorepo root)
            # may already pin the line endings.
            attributes = ctx.git_attributes(["Dockerfile", "scripts/x.sh"], "eol")
            # git also reads the project's own .gitattributes from the index
            # when it was deleted from disk; that copy goes with the next
            # commit, so it does not count.
            deleted = bool(ctx.git_tracked(".gitattributes"))
        except GitUnavailable:
            attributes, deleted = {}, False
        if deleted:
            return [
                self.finding(
                    "The project's .gitattributes was deleted; git only reads "
                    "the committed copy until the deletion is committed.",
                    ".gitattributes",
                )
            ]
        if attributes and all(
            values.get("eol") == "lf" for values in attributes.values()
        ):
            return []
        return [self.finding("The project has no .gitattributes.", ".gitattributes")]

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        # A deleted, still tracked .gitattributes gets its committed content
        # back: exactly the rules git applies now, so nothing a parent
        # .gitattributes sets is overridden by different rules.
        try:
            content = ctx.git_index_text(".gitattributes")
        except GitUnavailable:
            content = None
        if content is not None:
            return [
                PlannedEdit(
                    path=".gitattributes",
                    content=content.replace(CRLF, "\n"),
                    newline="\n",
                    original=None,
                    summary="restore the committed .gitattributes",
                    check_id=self.id,
                )
            ]
        content = template_gitattributes(ctx)
        if content is None:
            raise FixRefused("fastkit's template .gitattributes could not be read")
        return [
            PlannedEdit(
                path=".gitattributes",
                content=content,
                newline="\n",
                original=None,
                summary="create .gitattributes from the fastkit templates",
                check_id=self.id,
            )
        ]


# ----------------------------------------------------------------------
# 7b. CRLF in shell scripts and Dockerfiles
# ----------------------------------------------------------------------


def is_lf_only_file(relative_path: str) -> bool:
    """Files that break with CRLF: shell scripts and Dockerfiles."""
    name = relative_path.rsplit("/", 1)[-1]
    lowered = name.lower()
    return (
        lowered.endswith((".sh", ".bash", ".dockerfile"))
        or name.startswith("Dockerfile")
        or lowered == "dockerfile"
    )


class CrlfScriptsCheck(Check):
    id = "crlf-scripts"
    title = "Shell scripts or Dockerfiles have CRLF line endings"
    passed = "No shell script or Dockerfile has CRLF line endings"
    severity = Severity.MEDIUM
    fixable = True
    remediation = (
        "Convert the files to LF (the fix does) and add .gitattributes so Git "
        "keeps them that way. With CRLF, `bash` fails with "
        "`$'\\r': command not found` and containers with "
        "`env: 'bash\\r': No such file or directory`."
    )

    def _crlf_files(self, ctx: ProjectContext) -> List[Tuple[str, str, str]]:
        found = []
        for relative in ctx.walk_files(is_lf_only_file):
            read = ctx.read_text(relative)
            if read is None:
                continue
            text, newline = read
            if newline == CRLF or "\r\n" in text:
                found.append((relative, text, newline))
        return found

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        return [
            self.finding(f"{relative} has CRLF line endings.", relative)
            for relative, _, _ in self._crlf_files(ctx)
        ]

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        return [
            PlannedEdit(
                path=relative,
                content=text.replace(CRLF, "\n"),
                newline="\n",
                original=text,
                original_newline=newline,
                summary=f"convert {relative} from CRLF to LF line endings",
                check_id=self.id,
                show_diff=False,
            )
            for relative, text, newline in self._crlf_files(ctx)
        ]


# ----------------------------------------------------------------------
# 8. requires-python below the template floor
# ----------------------------------------------------------------------

TEMPLATE_PYTHON_FLOOR: Tuple[int, int] = tuple(  # type: ignore[assignment]
    int(part) for part in DEFAULT_PYTHON_VERSION.split(".")[:2]
)

_CLAUSE = re.compile(
    r"^\s*(?:(?P<op>~=|===|==|!=|<=|>=|<|>|\^|~)\s*)?(?P<version>[0-9][0-9.*]*)"
)


def _version_tuple(text: str) -> Tuple[int, int]:
    parts = [p for p in text.split(".") if p and p != "*"]
    major = int(parts[0]) if parts else 0
    minor = int(parts[1]) if len(parts) > 1 else 0
    return major, minor


def python_floor(constraint: str) -> Optional[Tuple[int, int]]:
    """The lowest ``(major, minor)`` a Python constraint allows.

    Understands PEP 440 clauses and Poetry's ``^`` / ``~`` / ``||``. Returns
    None when the constraint sets no lower bound at all.
    """
    floors: List[Optional[Tuple[int, int]]] = []
    for alternative in constraint.split("||"):
        floor: Optional[Tuple[int, int]] = None
        for clause in alternative.split(","):
            match = _CLAUSE.match(clause)
            if not match:
                continue
            op = match.group("op") or "=="
            if op in ("<", "<=", "!="):
                continue
            version = _version_tuple(match.group("version"))
            floor = version if floor is None else max(floor, version)
        floors.append(floor)
    if not floors or any(floor is None for floor in floors):
        return None
    return min(floor for floor in floors if floor is not None)


class RequiresPythonCheck(Check):
    id = "requires-python"
    title = "requires-python allows Python versions the template does not support"
    passed = "requires-python stays within the Python versions the template supports"
    severity = Severity.LOW
    remediation = (
        f'Set requires-python = ">={DEFAULT_PYTHON_VERSION}" in [project] '
        "(pyproject.toml). fastkit templates use Python "
        f"{DEFAULT_PYTHON_VERSION} syntax and libraries; an older floor lets "
        "installers pick an interpreter the code does not run on."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        text, data = ctx.pyproject()
        if text is None or data is None:
            raise CheckSkipped("pyproject.toml is missing or not valid TOML")
        constraint = declared_requires_python(text)
        if constraint is None:
            return [
                self.finding(
                    "pyproject.toml declares no requires-python.", "pyproject.toml"
                )
            ]
        floor = python_floor(constraint)
        if floor is not None and floor >= TEMPLATE_PYTHON_FLOOR:
            return []
        return [
            self.finding(
                f'requires-python = "{constraint}" allows Python older than '
                f"{DEFAULT_PYTHON_VERSION}.",
                "pyproject.toml",
            )
        ]


# ----------------------------------------------------------------------
# 9. plain sqlalchemy with the asyncio extension and no greenlet
# ----------------------------------------------------------------------

_REQUIREMENT = re.compile(
    r"^(?P<lead>\s*)(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
    r"(?P<extras>\s*\[[^\]]*\])?(?P<rest>.*)$"
)


#: A requirement line the sqlalchemy fix may rewrite: a name, optional
#: extras, version clauses and an environment marker; no options
#: (``--hash``), direct URLs (``@``) or line continuations. Every run of
#: whitespace has exactly one place in the pattern (``\s*(?:,\s*)?``, not
#: ``\s*,?\s*``), so a line that does not match fails in linear time instead
#: of backtracking exponentially.
_SIMPLE_REQUIREMENT = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*\s*(?:\[[A-Za-z0-9._,\s-]*\]\s*)?"
    r"(?:(?:~=|===|==|!=|<=|>=|<|>)\s*[A-Za-z0-9.*+!_-]+\s*(?:,\s*)?)*"
    r"(?:;[^\\@]*)?$"
)


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _split_requirement(spec: str) -> Optional[Tuple[str, List[str], str]]:
    """``(normalised name, extras, rest)`` of a requirement string."""
    match = _REQUIREMENT.match(spec)
    if not match:
        return None
    extras_text = (match.group("extras") or "").strip()[1:-1]
    extras = [e.strip().lower() for e in extras_text.split(",") if e.strip()]
    return _normalise(match.group("name")), extras, match.group("rest")


def is_plain_sqlalchemy(spec: str) -> bool:
    parsed = _split_requirement(spec)
    return (
        parsed is not None and parsed[0] == "sqlalchemy" and "asyncio" not in parsed[1]
    )


def with_asyncio_extra(spec: str) -> str:
    """``SQLAlchemy>=2.0`` -> ``SQLAlchemy[asyncio]>=2.0`` (extras merged)."""
    match = _REQUIREMENT.match(spec)
    if not match:
        return spec
    extras_text = (match.group("extras") or "").strip()[1:-1]
    extras = [e.strip() for e in extras_text.split(",") if e.strip()]
    extras.append("asyncio")
    return (
        f"{match.group('lead')}{match.group('name')}[{','.join(extras)}]"
        f"{match.group('rest')}"
    )


def _requirement_lines(text: str) -> List[str]:
    lines = []
    for line in text.split("\n"):
        stripped = line.split("#", 1)[0].strip()
        if stripped and not stripped.startswith("-"):
            lines.append(stripped)
    return lines


def _project_dependencies(data: Dict[str, Any]) -> List[str]:
    deps: List[str] = []
    project = data.get("project")
    if isinstance(project, dict) and isinstance(project.get("dependencies"), list):
        deps += [d for d in project["dependencies"] if isinstance(d, str)]
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    if isinstance(poetry, dict):
        for name, value in poetry.items():
            extras = value.get("extras", []) if isinstance(value, dict) else []
            deps.append(f"{name}[{','.join(extras)}]" if extras else name)
    return deps


def _imports_async_sqlalchemy(ctx: ProjectContext) -> bool:
    import ast

    for _, tree in ctx.iter_python_trees(include_tests=True):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "sqlalchemy.ext.asyncio"
            ):
                return True
            if isinstance(node, ast.Import) and any(
                alias.name.startswith("sqlalchemy.ext.asyncio") for alias in node.names
            ):
                return True
    return False


class SqlalchemyAsyncioCheck(Check):
    id = "sqlalchemy-asyncio"
    title = "Async SQLAlchemy is used without greenlet"
    passed = "No code uses async SQLAlchemy without greenlet declared"
    severity = Severity.MEDIUM
    fixable = True
    remediation = (
        "Depend on `sqlalchemy[asyncio]` instead of `sqlalchemy` (or add "
        "`greenlet`) in pyproject.toml and requirements.txt, then reinstall. "
        "Plain sqlalchemy can install without greenlet, and the app or Alembic "
        "then fails at import."
    )

    def _state(self, ctx: ProjectContext) -> Tuple[List[str], bool]:
        """``(files declaring plain sqlalchemy, greenlet declared anywhere)``."""
        plain_in: List[str] = []
        all_deps: List[str] = []
        _, data = ctx.pyproject()
        if data is not None:
            deps = _project_dependencies(data)
            all_deps += deps
            if any(is_plain_sqlalchemy(d) for d in deps):
                plain_in.append("pyproject.toml")
        read = ctx.read_text("requirements.txt")
        if read is not None:
            deps = _requirement_lines(read[0])
            all_deps += deps
            if any(is_plain_sqlalchemy(d) for d in deps):
                plain_in.append("requirements.txt")
        has_greenlet = any(
            (_split_requirement(d) or ("",))[0] == "greenlet" for d in all_deps
        )
        return plain_in, has_greenlet

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        plain_in, has_greenlet = self._state(ctx)
        if not plain_in or has_greenlet or not _imports_async_sqlalchemy(ctx):
            return []
        return [
            self.finding(
                f"{' and '.join(plain_in)} depend on plain sqlalchemy, the code "
                "imports sqlalchemy.ext.asyncio and nothing declares greenlet.",
                *plain_in,
            )
        ]

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        plain_in, _ = self._state(ctx)
        edits: List[PlannedEdit] = []
        if "pyproject.toml" in plain_in:
            edits.append(self._pyproject_edit(ctx))
        if "requirements.txt" in plain_in:
            edits.append(self._requirements_edit(ctx))
        return edits

    def _pyproject_edit(self, ctx: ProjectContext) -> PlannedEdit:
        read = ctx.read_text("pyproject.toml")
        _, data = ctx.pyproject()
        if read is None or data is None:
            raise FixRefused("pyproject.toml could not be read")
        text, newline = read
        project = data.get("project")
        deps = project.get("dependencies") if isinstance(project, dict) else None
        if not isinstance(deps, list) or not any(
            isinstance(d, str) and is_plain_sqlalchemy(d) for d in deps
        ):
            raise FixRefused(
                "sqlalchemy is not declared in [project].dependencies "
                "(Poetry table?); edit pyproject.toml by hand"
            )
        updated_deps = [
            (
                with_asyncio_extra(d)
                if isinstance(d, str) and is_plain_sqlalchemy(d)
                else d
            )
            for d in deps
        ]
        try:
            updated = replace_project_dependencies(text, updated_deps)
        except PyprojectMergeError as e:
            raise FixRefused(f"pyproject.toml cannot be edited safely: {e}") from e
        if updated is None:
            raise FixRefused("[project].dependencies could not be located")
        return PlannedEdit(
            path="pyproject.toml",
            content=updated,
            newline=newline,
            original=text,
            original_newline=newline,
            summary="depend on sqlalchemy[asyncio] in pyproject.toml",
            check_id=self.id,
        )

    def _requirements_edit(self, ctx: ProjectContext) -> PlannedEdit:
        read = ctx.read_text("requirements.txt")
        if read is None:
            raise FixRefused("requirements.txt could not be read")
        text, newline = read
        if "--hash" in text:
            raise FixRefused(
                "requirements.txt is hash-pinned (--hash); regenerate it with "
                "sqlalchemy[asyncio] (and greenlet's hashes) using your lock tool"
            )
        lines = text.split("\n")
        for index, line in enumerate(lines):
            body, sep, comment = line.partition("#")
            if body.strip() and is_plain_sqlalchemy(body.strip()):
                if not _SIMPLE_REQUIREMENT.match(body.strip()):
                    raise FixRefused(
                        f"requirements.txt line {index + 1} is not a plain "
                        "requirement (options, a URL or a line continuation); "
                        "edit it by hand"
                    )
                lines[index] = with_asyncio_extra(body) + sep + comment
        return PlannedEdit(
            path="requirements.txt",
            content="\n".join(lines),
            newline=newline,
            original=text,
            original_newline=newline,
            summary="depend on sqlalchemy[asyncio] in requirements.txt",
            check_id=self.id,
        )


# ----------------------------------------------------------------------
# 12. pre-commit pinned to a python3.x interpreter
# ----------------------------------------------------------------------

_DEFAULT_LANGUAGE_VERSION = re.compile(r"^default_language_version:\s*(#.*)?$")
_PYTHON_PIN = re.compile(r"""^\s+python:\s*['"]?python3(\.\d+)?['"]?\s*(#.*)?$""")


def _pinned_python_lines(lines: List[str]) -> Tuple[Optional[int], List[int]]:
    """``(header index, indices of python pins)`` in a pre-commit config."""
    for index, line in enumerate(lines):
        if _DEFAULT_LANGUAGE_VERSION.match(line.rstrip("\r")):
            end = _block_end(lines, index)
            pins = [
                i
                for i in range(index + 1, end)
                if _PYTHON_PIN.match(lines[i].rstrip("\r"))
            ]
            return index, pins
    return None, []


def _block_end(lines: List[str], header: int) -> int:
    """Index just past the last indented line under ``header``."""
    end = header + 1
    cursor = header + 1
    while cursor < len(lines):
        current = lines[cursor].rstrip("\r")
        if current.strip() and not current[:1].isspace():
            break
        if current.strip():
            end = cursor + 1
        cursor += 1
    return end


class PreCommitPythonCheck(Check):
    id = "pre-commit-python"
    title = ".pre-commit-config.yaml pins a python3.x interpreter"
    passed = ".pre-commit-config.yaml does not pin a python3.x interpreter"
    severity = Severity.LOW
    fixable = True
    remediation = (
        "Remove `python: python3.x` from default_language_version in "
        ".pre-commit-config.yaml (the fix does). The pin makes every commit "
        "fail where that exact interpreter is not on PATH (Git GUI clients, "
        "Windows, other Python versions); hooks then run with the Python "
        "pre-commit itself uses."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        read = ctx.read_text(".pre-commit-config.yaml")
        if read is None:
            raise CheckSkipped("the project has no .pre-commit-config.yaml")
        _, pins = _pinned_python_lines(read[0].split("\n"))
        if not pins:
            return []
        return [
            self.finding(
                ".pre-commit-config.yaml sets default_language_version.python "
                "to a python3.x interpreter.",
                ".pre-commit-config.yaml",
            )
        ]

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        read = ctx.read_text(".pre-commit-config.yaml")
        if read is None:
            raise FixRefused(".pre-commit-config.yaml could not be read")
        text, newline = read
        lines = text.split("\n")
        header, pins = _pinned_python_lines(lines)
        if header is None or not pins:
            return []
        end = _block_end(lines, header)
        others = [
            i
            for i in range(header + 1, end)
            if i not in pins
            and lines[i].strip()
            and not lines[i].strip().startswith("#")
        ]
        if others:
            kept = [line for i, line in enumerate(lines) if i not in pins]
        else:
            # Nothing else under the key: drop the whole block and one of the
            # blank lines it leaves behind.
            kept = lines[:header] + lines[end:]
            at_start_or_after_blank = header == 0 or not kept[header - 1].strip()
            if (
                header < len(kept)
                and not kept[header].strip()
                and at_start_or_after_blank
            ):
                del kept[header]
        return [
            PlannedEdit(
                path=".pre-commit-config.yaml",
                content="\n".join(kept),
                newline=newline,
                original=text,
                original_newline=newline,
                summary="remove the python3.x pin from .pre-commit-config.yaml",
                check_id=self.id,
            )
        ]


__all__ = [
    "CrlfScriptsCheck",
    "LF_PINNED_NAMES",
    "GitattributesMissingCheck",
    "PreCommitPythonCheck",
    "RequiresPythonCheck",
    "SqlalchemyAsyncioCheck",
    "is_lf_only_file",
    "is_plain_sqlalchemy",
    "needs_lf_line_endings",
    "python_floor",
    "template_gitattributes",
    "with_asyncio_extra",
]
