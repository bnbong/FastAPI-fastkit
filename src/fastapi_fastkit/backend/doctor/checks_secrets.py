# --------------------------------------------------------------------------
# Doctor checks about secrets: .env handling and example keys.
#
# These find the problems v1.5.2 fixed in newly generated projects
# (committed .env, missing ignore rules, the shared example SECRET_KEY,
# SESSION_SECRET_KEY with a default) in projects generated before it.
# No check ever reports a value: only file and variable names.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import fnmatch
from typing import Callable, List, Tuple

from .context import GitUnavailable, ProjectContext
from .envfile import build_env_example, find_env_value_keys
from .known import ENV_EXAMPLE_NAMES, KNOWN_EXAMPLE_SECRETS
from .model import Check, CheckSkipped, Finding, FixRefused, PlannedEdit, Severity
from .pyast import (
    call_name,
    dotted_name,
    has_kwargs_unpack,
    is_env_read,
    keyword,
    str_constant,
    target_name,
)

GENERATE_KEY_COMMAND = 'python -c "import secrets; print(secrets.token_urlsafe(32))"'

#: Why the secret checks skip a project without settings (``fastapi-hello``).
NO_CONFIGURATION = (
    "the project has no settings, .env file or environment reads, so it holds "
    "no secret"
)


def _is_env_variant(name: str) -> bool:
    """``.env`` or ``.env.<something>``, excluding the committed examples."""
    return (name == ".env" or name.startswith(".env.")) and name not in (
        ENV_EXAMPLE_NAMES
    )


def env_files(ctx: ProjectContext) -> List[str]:
    """Local env files at the project root (``.env``, ``.env.local``, ...)."""
    return ctx.walk_files(lambda rel: "/" not in rel and _is_env_variant(rel))


def append_lines(text: str, newline: str, lines: List[str]) -> str:
    """Append ``lines`` to file text read with ``read_text_preserving_newlines``.

    Text read in CRLF mode is ``\\n``-separated and gets CRLF back on
    write. Untranslated text (LF, or mixed) gets ``\\r\\n`` separators when
    it already contains any, ``\\n`` otherwise.
    """
    sep = "\r\n" if (newline == "" and "\r\n" in text) else "\n"
    prefix = ""
    if text and not text.endswith("\n"):
        prefix = sep
    if text.strip():
        prefix += sep  # blank line between the old content and the block
    return text + prefix + sep.join(lines) + sep


# ----------------------------------------------------------------------
# 1. .env tracked by git
# ----------------------------------------------------------------------


class EnvTrackedCheck(Check):
    id = "env-tracked"
    title = ".env is committed to git"
    passed = "No .env file is committed to git"
    severity = Severity.HIGH
    remediation = (
        "Run `git rm --cached <file>` for each file listed and commit; the file "
        "stays on disk. Then rotate every secret it contained (SECRET_KEY, "
        "database passwords, API keys such as ANTHROPIC_API_KEY / "
        "LLM_AUTH_TOKEN / MCP_API_KEY, FIRST_SUPERUSER_PASSWORD, ...): "
        "removing a file from the index does not remove it from Git history. "
        "Rewrite history only if the old values must also disappear from the "
        "repository. This is never fixed automatically."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        try:
            tracked = ctx.git_tracked(".env", ".env.*")
        except GitUnavailable as e:
            raise CheckSkipped(str(e)) from e
        leaked = [path for path in tracked if "/" not in path and _is_env_variant(path)]
        if not leaked:
            return []
        return [
            self.finding(
                f"{', '.join(leaked)} is in the git index and is pushed with "
                "every commit.",
                *leaked,
            )
        ]


# ----------------------------------------------------------------------
# 2. .gitignore rules for .env
# ----------------------------------------------------------------------

GITIGNORE_BLOCK = [
    "# Local environment files hold secrets; commit .env.example instead.",
    ".env",
    ".env.*",
    "!.env.example",
]


def gitignore_ignores(lines: List[str], name: str) -> bool:
    """Whether a root ``.gitignore`` ignores the root-level file ``name``.

    Implements the subset of gitignore matching that applies to a file in
    the repository root: comments, negation, anchoring, directory-only
    patterns and ``**/``; the last matching pattern wins.
    """
    ignored = False
    for raw in lines:
        line = raw.rstrip("\r").rstrip()
        if not line or line.startswith("#"):
            continue
        negate = line.startswith("!")
        if negate:
            line = line[1:]
        if line.startswith("\\"):
            line = line[1:]
        if line.endswith("/"):
            continue  # directories only; ``name`` is a file
        while line.startswith("**/"):
            line = line[3:]
        line = line.lstrip("/")
        if not line or "/" in line:
            continue  # a pattern for a path below the root
        if fnmatch.fnmatchcase(name, line):
            ignored = not negate
    return ignored


class GitignoreEnvCheck(Check):
    id = "gitignore-env"
    title = ".gitignore does not keep .env out of git"
    passed = "Git ignores .env and .env.* files, except .env.example"
    severity = Severity.MEDIUM
    fixable = True
    remediation = "Add these lines to .gitignore (the fix appends them):\n" + "\n".join(
        GITIGNORE_BLOCK[1:]
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        try:
            ignored = ctx.git_ignored([".env", ".env.local", ".env.example"])
        except GitUnavailable:
            ignored = None
        if ignored is not None:
            # Inside a work tree git decides, so the rules of a parent
            # directory (a monorepo root) count as well.
            problems = self._problems(ignored.__contains__)
            if not problems:
                return []
            if not ctx.exists(".gitignore"):
                problems.insert(0, "the project has no .gitignore")
            message = "; ".join(problems)
            return [self.finding(message[:1].upper() + message[1:] + ".", ".gitignore")]
        read = ctx.read_text(".gitignore")
        if read is None:
            if ctx.exists(".gitignore"):
                raise CheckSkipped(".gitignore is not readable UTF-8 text")
            return [self.finding("The project has no .gitignore.", ".gitignore")]
        lines = read[0].split("\n")
        problems = self._problems(lambda name: gitignore_ignores(lines, name))
        if not problems:
            return []
        return [self.finding("; ".join(problems) + ".", ".gitignore")]

    @staticmethod
    def _problems(is_ignored: Callable[[str], bool]) -> List[str]:
        problems = []
        if not is_ignored(".env"):
            problems.append(".env is not ignored")
        if not is_ignored(".env.local"):
            problems.append(".env.* files (such as .env.local) are not ignored")
        if is_ignored(".env.example"):
            problems.append(".env.example is ignored and cannot be committed")
        return problems

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        read = ctx.read_text(".gitignore")
        if read is None:
            return [
                PlannedEdit(
                    path=".gitignore",
                    content="\n".join(GITIGNORE_BLOCK) + "\n",
                    newline="\n",
                    original=None,
                    summary="create .gitignore with the .env rules",
                    check_id=self.id,
                )
            ]
        text, newline = read
        return [
            PlannedEdit(
                path=".gitignore",
                content=append_lines(text, newline, GITIGNORE_BLOCK),
                newline=newline,
                original=text,
                original_newline=newline,
                summary="append the .env rules to .gitignore",
                check_id=self.id,
            )
        ]


# ----------------------------------------------------------------------
# 3. .env.example missing
# ----------------------------------------------------------------------


class EnvExampleMissingCheck(Check):
    id = "env-example-missing"
    title = ".env exists but .env.example does not"
    passed = "No .env without a matching .env.example"
    severity = Severity.MEDIUM
    fixable = True
    remediation = (
        "Commit a .env.example that lists every variable without real values, "
        "so others know what to set. The fix writes it from .env: comments are "
        "dropped, and every value is removed except plain values of settings "
        "that are never secret (ENVIRONMENT, DEBUG, HOST, PORT, token "
        "lifetimes, MCP_* titles, ...); a value with user info, unusual "
        "characters or anything token-like is removed even then. Review the "
        "file before committing it. A committed .env.sample, .env.template or "
        ".env.dist counts as well."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        if not ctx.is_file(".env"):
            raise CheckSkipped("the project has no .env")
        # Any committed variant (.env.sample, .env.template, ...) does the job.
        if any(ctx.exists(name) for name in ENV_EXAMPLE_NAMES):
            return []
        return [self.finding("There is no .env.example next to .env.", ".env")]

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        read = ctx.read_text(".env")
        if read is None:
            raise FixRefused(".env is not readable UTF-8 text")
        content, kept, blanked = build_env_example(read[0])
        summary = (
            f"create .env.example from .env: {len(blanked)} value(s) removed, "
            f"{len(kept)} non-secret value(s) kept"
        )
        return [
            PlannedEdit(
                path=".env.example",
                content=content,
                newline="\n",
                original=None,
                summary=summary,
                check_id=self.id,
            )
        ]


# ----------------------------------------------------------------------
# 4. Example secrets still in use
# ----------------------------------------------------------------------


def _secret_assignments(tree: ast.Module) -> List[Tuple[int, str]]:
    """``(line, name)`` of every place a known example secret is set.

    Covers assignments and settings defaults (``SECRET_KEY: str = ...``),
    keyword arguments (``secret_key=...``, ``Field(default=...)``),
    function defaults and ``os.getenv("NAME", <default>)``. Membership
    tests and frozensets of known values (the templates' SECRET_KEY guard)
    do not count.
    """
    found: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            if str_constant(node.value) in KNOWN_EXAMPLE_SECRETS:
                targets = (
                    node.targets if isinstance(node, ast.Assign) else [node.target]
                )
                for target in targets:
                    found.append((node.lineno, target_name(target) or "<value>"))
        elif isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg and str_constant(kw.value) in KNOWN_EXAMPLE_SECRETS:
                    found.append((node.lineno, kw.arg))
            if (
                is_env_read(node)
                and len(node.args) >= 2
                and str_constant(node.args[1]) in KNOWN_EXAMPLE_SECRETS
            ):
                name = str_constant(node.args[0]) or "<environment default>"
                found.append((node.lineno, name))
        elif isinstance(node, ast.arguments):
            positional = node.posonlyargs + node.args
            pairs = list(
                zip(positional[len(positional) - len(node.defaults) :], node.defaults)
            )
            pairs += [
                (arg, default)
                for arg, default in zip(node.kwonlyargs, node.kw_defaults)
                if default is not None
            ]
            for arg, default in pairs:
                if str_constant(default) in KNOWN_EXAMPLE_SECRETS:
                    found.append((default.lineno, arg.arg))
    return sorted(set(found))


class ExampleSecretCheck(Check):
    id = "example-secret"
    title = "An example secret shipped by fastkit is still in use"
    passed = "No example secret shipped by fastkit is in use"
    severity = Severity.HIGH
    remediation = (
        "Generate a key with\n"
        f"    {GENERATE_KEY_COMMAND}\n"
        "and set it as SECRET_KEY in .env and in every deployment environment; "
        "remove hard-coded example values from the code. Changing SECRET_KEY "
        "invalidates every token and session signed with the old key, so users "
        "have to log in again."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        findings: List[Finding] = []
        for relative in env_files(ctx):
            read = ctx.read_text(relative)
            if read is None:
                continue
            keys = find_env_value_keys(read[0], KNOWN_EXAMPLE_SECRETS)
            if keys:
                findings.append(
                    self.finding(
                        f"{relative} sets {', '.join(keys)} to an example value.",
                        relative,
                    )
                )
        for relative, tree in ctx.iter_python_trees():
            for line, name in _secret_assignments(tree):
                findings.append(
                    self.finding(
                        f"{relative}:{line} sets {name} to an example value.",
                        relative,
                    )
                )
        if not findings and not ctx.has_configuration():
            raise CheckSkipped(NO_CONFIGURATION)
        return findings


# ----------------------------------------------------------------------
# 13. Session / OAuth2 secret
# ----------------------------------------------------------------------


def _has_default(value: "ast.expr | None") -> bool:
    """Whether a settings field value gives the field a default.

    ``NAME: str`` and ``NAME: str = Field(...)`` (or ``Field()`` without
    ``default``/``default_factory``) are required fields.
    """
    if value is None:
        return False
    if isinstance(value, ast.Call) and call_name(value) == "Field":
        if value.args:
            first = value.args[0]
            return not (isinstance(first, ast.Constant) and first.value is Ellipsis)
        return any(
            kw.arg in ("default", "default_factory")
            and not (isinstance(kw.value, ast.Constant) and kw.value.value is Ellipsis)
            for kw in value.keywords
        )
    return True


def _session_secret_problems(tree: ast.Module) -> List[Tuple[int, str]]:
    """Places a session signing key gets a fallback value or is hard-coded.

    A separate ``SESSION_SECRET_KEY`` that is *required* (a settings field
    without default, ``os.environ["SESSION_SECRET_KEY"]``, ``os.getenv``
    without default) is a deliberate choice and is not reported.
    """
    found: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if (
                is_env_read(node)
                and node.args
                and str_constant(node.args[0]) == "SESSION_SECRET_KEY"
                and (len(node.args) >= 2 or keyword(node, "default") is not None)
            ):
                found.append(
                    (node.lineno, "reads SESSION_SECRET_KEY with a default value")
                )
            uses_session_middleware = call_name(node) == "SessionMiddleware" or any(
                dotted_name(arg).endswith("SessionMiddleware") for arg in node.args
            )
            if uses_session_middleware and not has_kwargs_unpack(node):
                secret = keyword(node, "secret_key")
                if secret is not None and str_constant(secret.value) is not None:
                    found.append(
                        (
                            node.lineno,
                            "passes a hard-coded secret_key to SessionMiddleware",
                        )
                    )
        elif isinstance(node, ast.ClassDef):
            for statement in node.body:
                if (
                    isinstance(statement, ast.AnnAssign)
                    and target_name(statement.target) == "SESSION_SECRET_KEY"
                    and _has_default(statement.value)
                ) or (
                    isinstance(statement, ast.Assign)
                    and any(
                        target_name(t) == "SESSION_SECRET_KEY"
                        for t in statement.targets
                    )
                ):
                    found.append(
                        (
                            statement.lineno,
                            "declares a SESSION_SECRET_KEY setting with a default "
                            "value",
                        )
                    )
    return sorted(set(found))


class SessionSecretCheck(Check):
    id = "session-secret"
    title = "Session signing key has a default value or is hard-coded"
    passed = "No session signing key has a default value or is hard-coded"
    severity = Severity.HIGH
    remediation = (
        "Sign the session cookie with the project's SECRET_KEY:\n"
        "    app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)\n"
        "and remove SESSION_SECRET_KEY (and its default) from the code and .env. "
        "If you keep a separate session key on purpose, make it required (a "
        "settings field without default) so the app cannot start with a "
        "fallback value. "
        "Modules generated by `fastkit init` since v1.5.2 read SECRET_KEY from "
        ".env and refuse a missing or example key outside development; a newly "
        "generated project with Session-based or OAuth2 auth shows the full "
        "module."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        findings: List[Finding] = []
        for relative, tree in ctx.iter_python_trees():
            for line, problem in _session_secret_problems(tree):
                findings.append(self.finding(f"{relative}:{line} {problem}.", relative))
        if not findings and not ctx.has_configuration():
            raise CheckSkipped(NO_CONFIGURATION)
        return findings


__all__ = [
    "EnvExampleMissingCheck",
    "EnvTrackedCheck",
    "ExampleSecretCheck",
    "GITIGNORE_BLOCK",
    "GitignoreEnvCheck",
    "NO_CONFIGURATION",
    "SessionSecretCheck",
    "append_lines",
    "env_files",
    "gitignore_ignores",
]
