#!/usr/bin/env python3
# --------------------------------------------------------------------------
# Check that the web generator makes the same projects as the fastkit CLI
#
#   python scripts/web_generator/compare_with_cli.py \
#       --assets docs/en/assets/fastkit-generator \
#       --cases tests/fixtures/web_generator/cases.json
#
# runs every case through the page's generator core in Pyodide under Node
# (generate.mjs), runs the command line the page shows with the `fastkit`
# console script of the same wheel, and compares the two (compare.py).
#
#   python scripts/web_generator/compare_with_cli.py --zip demo.zip -- init --project-name demo ...
#
# compares one zip downloaded from the page with the command shown next to it.
# Both forms exit 1 on any difference. Stdlib only.
# --------------------------------------------------------------------------
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import compare  # noqa: E402

GENERATE_MJS = os.path.join(HERE, "generate.mjs")
CLI_TIMEOUT = 120
NODE_TIMEOUT = 900


class CompareError(Exception):
    """A problem that stops the run before cases are compared."""


@dataclass
class CaseOutcome:
    case_id: str
    problems: List[str]
    file_count: int

    @property
    def ok(self) -> bool:
        return not self.problems


# Variables that could hand the CLI a git identity, another repository or
# another fastkit copy; cli_env drops them.
DROPPED_ENV = frozenset(
    {
        "VIRTUAL_ENV",
        "PYTHONPATH",
        "PYTHONHOME",
        "PYTHONSTARTUP",
        "PYTHONUSERBASE",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_CONFIG",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_SYSTEM",
        "EMAIL",
    }
)
DROPPED_ENV_PREFIXES = (
    "GIT_CONFIG_KEY_",
    "GIT_CONFIG_VALUE_",
    "GIT_AUTHOR_",
    "GIT_COMMITTER_",
)


def inherited_identity(name: str) -> bool:
    upper = name.upper()  # Windows environment names are case-insensitive
    return upper in DROPPED_ENV or upper.startswith(DROPPED_ENV_PREFIXES)


def cli_env(base: Mapping[str, str], work: str) -> Dict[str, str]:
    """Environment for the CLI: empty git identity, own HOME, no colour."""
    home = os.path.join(work, "home")
    os.makedirs(home, exist_ok=True)
    git_config = os.path.join(work, "gitconfig")
    with open(git_config, "w", encoding="utf-8"):
        pass
    env = {name: value for name, value in base.items() if not inherited_identity(name)}
    env.update(
        {
            "HOME": home,
            "USERPROFILE": home,
            "XDG_CONFIG_HOME": os.path.join(home, ".config"),
            "GIT_CONFIG_GLOBAL": git_config,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": work,
            "NO_COLOR": "1",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    return env


def strip_program(argv: Sequence[str]) -> List[str]:
    """The page's command starts with ``fastkit``; the runner wants what follows."""
    args = list(argv)
    if args and args[0] == "fastkit":
        args = args[1:]
    if not args or args[0] != "init":
        raise CompareError(
            f"expected a `fastkit init ...` command, got {' '.join(argv)!r}"
        )
    return args


def run_cli(
    fastkit: str, argv: Sequence[str], cwd: str, env: Mapping[str, str]
) -> List[str]:
    """Run ``fastkit <argv>`` in an empty ``cwd``; problems as lines (empty = ran fine)."""
    os.makedirs(cwd, exist_ok=True)
    try:
        completed = subprocess.run(
            [fastkit, *argv],
            cwd=cwd,
            env=dict(env),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=CLI_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return [f"fastkit did not finish within {CLI_TIMEOUT} s"]
    except OSError as exc:
        return [f"fastkit could not be started: {exc}"]
    if completed.returncode != 0:
        output = (completed.stdout + completed.stderr).strip().splitlines()[-20:]
        return [f"fastkit exited with status {completed.returncode}"] + [
            "  " + line for line in output
        ]
    return []


def compare_case(
    case_id: str,
    zip_bytes: bytes,
    root: str,
    argv: Sequence[str],
    *,
    fastkit: str,
    work: str,
    env: Mapping[str, str],
    planned: Optional[Sequence[str]] = None,
) -> CaseOutcome:
    cwd = os.path.join(work, "cli", case_id)
    problems = run_cli(fastkit, argv, cwd, env)
    if problems:
        return CaseOutcome(case_id, problems, 0)
    entries = sorted(os.listdir(cwd))
    if entries != [root]:
        return CaseOutcome(
            case_id, [f"the CLI workspace holds {entries}, expected [{root!r}]"], 0
        )
    problems = compare.compare_zip_with_dir(zip_bytes, root, os.path.join(cwd, root))
    try:
        web_files = compare.read_zip(zip_bytes, root).files
    except zipfile.BadZipFile:
        return CaseOutcome(case_id, problems, 0)
    if planned is not None and sorted(planned) != sorted(web_files):
        missing = sorted(set(web_files) - set(planned))
        extra = sorted(set(planned) - set(web_files))
        problems.append(
            f"the page's file list differs from the zip (not listed: {missing}, not in zip: {extra})"
        )
    return CaseOutcome(case_id, problems, len(web_files))


def report(outcome: CaseOutcome) -> None:
    if outcome.ok:
        print(f"ok    {outcome.case_id} ({outcome.file_count} files)")
        return
    print(f"FAIL  {outcome.case_id}")
    for line in outcome.problems:
        print(f"      {line}")


def resolve_program(name: str, what: str) -> str:
    found = shutil.which(name)
    if not found:
        raise CompareError(f"{what} not found: {name}")
    return found


def run_generate(
    node: str, assets: str, cases: str, out: str, only: Optional[str]
) -> None:
    command = [node, GENERATE_MJS, "--assets", assets, "--cases", cases, "--out", out]
    if only:
        command += ["--only", only]
    try:
        completed = subprocess.run(command, timeout=NODE_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        raise CompareError(
            f"generate.mjs did not finish within {NODE_TIMEOUT} s"
        ) from exc
    if completed.returncode != 0:
        raise CompareError(f"generate.mjs failed with status {completed.returncode}")


def parse_only(text: Optional[str]) -> Optional[List[str]]:
    """Case ids from ``--only`` (trimmed, empty parts dropped), None without it."""
    if text is None:
        return None
    ids = [part.strip() for part in text.split(",") if part.strip()]
    if not ids:
        raise CompareError("--only names no case id")
    return ids


def load_cases(path: str) -> List[Dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise CompareError(f"cannot read the cases file {path}: {exc}") from exc
    cases = data if isinstance(data, list) else data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise CompareError(f"{path} holds no cases")
    return cases


def select_cases(
    cases: Sequence[Mapping[str, Any]], only: Optional[Sequence[str]]
) -> List[Mapping[str, Any]]:
    if only is None:
        return list(cases)
    known = {case["id"] for case in cases}
    unknown = [case_id for case_id in only if case_id not in known]
    if unknown:
        raise CompareError(f"unknown case id: {', '.join(unknown)}")
    return [case for case in cases if case["id"] in set(only)]


def compare_all(args: argparse.Namespace, work: str) -> int:
    only = parse_only(args.only)
    selected = select_cases(load_cases(args.cases), only)
    node = resolve_program(args.node, "node")
    fastkit = resolve_program(args.fastkit, "fastkit")
    web_dir = os.path.join(work, "web")
    run_generate(
        node, args.assets, args.cases, web_dir, ",".join(only) if only else None
    )
    env = cli_env(os.environ, work)

    failures = 0
    count = 0
    for case in selected:
        case_id = case["id"]
        count += 1
        with open(os.path.join(web_dir, f"{case_id}.json"), encoding="utf-8") as handle:
            record = json.load(handle)
        with open(os.path.join(web_dir, f"{case_id}.zip"), "rb") as handle:
            zip_bytes = handle.read()
        outcome = compare_case(
            case_id,
            zip_bytes,
            record["root"],
            strip_program(record["argv"]),
            fastkit=fastkit,
            work=work,
            env=env,
            planned=record.get("files"),
        )
        report(outcome)
        failures += not outcome.ok
    print(f"{count - failures} of {count} cases equal")
    return 1 if failures or not count else 0


def compare_one_zip(args: argparse.Namespace, work: str) -> int:
    fastkit = resolve_program(args.fastkit, "fastkit")
    with open(args.zip, "rb") as handle:
        zip_bytes = handle.read()
    try:
        root = compare.zip_root(zip_bytes)
    except zipfile.BadZipFile as exc:
        raise CompareError(f"{args.zip} is not a zip file: {exc}") from exc
    if not root:
        raise CompareError(f"{args.zip} does not hold exactly one top-level folder")
    outcome = compare_case(
        "zip",
        zip_bytes,
        root,
        strip_program(args.argv),
        fastkit=fastkit,
        work=work,
        env=cli_env(os.environ, work),
    )
    report(outcome)
    return 0 if outcome.ok else 1


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare web generator output with the fastkit CLI.",
        usage="%(prog)s --assets DIR --cases JSON [options]\n"
        "       %(prog)s --zip FILE [--fastkit PATH] -- init --project-name ...",
    )
    parser.add_argument("--assets", help="built assets (build_assets.py --out)")
    parser.add_argument(
        "--cases", help="cases file, e.g. tests/fixtures/web_generator/cases.json"
    )
    parser.add_argument("--only", help="comma-separated case ids")
    parser.add_argument(
        "--node", default="node", help="Node.js executable (default: node)"
    )
    parser.add_argument(
        "--fastkit", default="fastkit", help="fastkit executable (default: fastkit)"
    )
    parser.add_argument("--keep", help="keep the web and CLI outputs in this directory")
    parser.add_argument(
        "--zip", help="compare this downloaded zip with the command after --"
    )
    parser.add_argument("argv", nargs="*", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.zip:
        if not args.argv:
            parser.error("--zip needs the page's command after --")
    elif not (args.assets and args.cases):
        parser.error("--assets and --cases are required (or --zip)")
    elif args.argv:
        parser.error("unexpected arguments: " + " ".join(args.argv))
    return args


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.keep:
        if os.path.exists(args.keep) and os.listdir(args.keep):
            print(
                f"compare_with_cli: --keep directory {args.keep} is not empty",
                file=sys.stderr,
            )
            return 2
        work = os.path.abspath(args.keep)
        os.makedirs(work, exist_ok=True)
        cleanup = None
    else:
        cleanup = tempfile.TemporaryDirectory(prefix="fastkit-web-compare-")
        work = os.path.realpath(cleanup.name)
    try:
        if args.zip:
            return compare_one_zip(args, work)
        return compare_all(args, work)
    except CompareError as exc:
        print(f"compare_with_cli: {exc}", file=sys.stderr)
        return 1
    finally:
        if cleanup is not None:
            cleanup.cleanup()


if __name__ == "__main__":
    sys.exit(main())
