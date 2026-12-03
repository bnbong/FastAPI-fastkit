# --------------------------------------------------------------------------
# The generation path imports and runs without click and rich.
#
# The browser build loads only fastkit, jinja2 and markupsafe, so nothing the
# generation API imports may pull in click or rich (or the CLI-only packages
# ``utils.main``, ``backend.interactive`` and ``backend.doctor``, which load
# them). Each check runs in a fresh interpreter whose import system refuses
# ``rich`` and ``click``; the static test in ``test_no_side_effects.py`` only
# sees direct imports, this one follows every transitive import.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict, List

import pytest

import fastapi_fastkit

#: Directory that holds the ``fastapi_fastkit`` package being tested.
PACKAGE_PARENT = str(Path(fastapi_fastkit.__file__).resolve().parent.parent)

#: Modules that load click or rich and must stay out of the generation path.
CLI_ONLY_MODULES = (
    "fastapi_fastkit.utils.main",
    "fastapi_fastkit.backend.interactive",
    "fastapi_fastkit.backend.doctor",
)

#: Installs the blocker; every child script starts with it. ``argv[1]`` is
#: the package parent (``-I`` ignores ``PYTHONPATH``), ``argv[2]`` a scratch
#: directory.
PRELUDE = textwrap.dedent("""
    import importlib.abc
    import json
    import os
    import subprocess
    import sys

    sys.path.insert(0, sys.argv[1])
    WORK = sys.argv[2]
    BLOCKED = ("rich", "click")


    class Blocker(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if name.split(".")[0] in BLOCKED:
                raise ImportError(f"blocked import of {name}")
            return None


    sys.meta_path.insert(0, Blocker())
    for name in list(sys.modules):
        if name.split(".")[0] in BLOCKED:
            del sys.modules[name]


    def _no_subprocess(*args, **kwargs):
        raise AssertionError(f"subprocess started during generation: {args!r}")


    for _name in ("run", "Popen", "call", "check_call", "check_output"):
        setattr(subprocess, _name, _no_subprocess)

    try:
        import rich  # noqa: F401
    except ImportError:
        pass
    else:
        raise AssertionError("the blocker did not stop 'import rich'")

    report = {}
    """)

#: Ends every child script: which CLI-only or blocked modules got loaded.
EPILOGUE = textwrap.dedent("""
    report["loaded"] = sorted(
        name
        for name in sys.modules
        if name.split(".")[0] in BLOCKED
        or name.startswith(tuple(json.loads(os.environ["FASTKIT_CLI_ONLY"])))
    )
    print("REPORT " + json.dumps(report, sort_keys=True))
    """)

#: Generates every level for every package manager.
GENERATION_SCRIPT = textwrap.dedent("""
    import fastapi_fastkit.generation as generation
    import fastapi_fastkit.generation.guide as guide
    from fastapi_fastkit.generation import (
        ProjectChoice,
        ProjectInfo,
        choice_spec,
        generate,
        plan,
        seeded_secret_factory,
    )

    CASES = [
        ("hello", {}),
        ("single-file", {"database": "SQLite"}),
        ("layered", {"database": "PostgreSQL"}),
        ("domain", {"database": "MySQL", "features": {"authentication": "JWT"}}),
        ("production", {}),
    ]
    MANAGERS = ["uv", "pip", "pdm", "poetry"]

    results = []
    for level, extra in CASES:
        for manager in MANAGERS:
            name = f"{level.replace('-', '_')}_{manager}"
            choice = ProjectChoice(
                project=ProjectInfo(name, "Ada", "ada@example.com", "boundary"),
                level=level,
                package_manager=manager,
                **extra,
            )
            spec = choice_spec(choice)
            target = os.path.join(WORK, name)
            planned = plan(spec, target)
            result = generate(
                spec, target, secret_factory=seeded_secret_factory(name)
            )
            on_disk = sorted(
                os.path.relpath(os.path.join(root, file), target).replace(os.sep, "/")
                for root, _dirs, files in os.walk(target)
                for file in files
            )
            steps = guide.next_steps(
                result.facts,
                guide.Environment(
                    folder=name, venv="none", env_file="absent", windows=False
                ),
            )
            sections = guide.feature_sections(result.facts)
            results.append(
                {
                    "case": name,
                    "files": len(result.files),
                    "plan_matches": list(planned.files) == list(result.files),
                    "disk_matches": on_disk == list(result.files),
                    "steps": len(steps),
                    "sections": len(sections),
                    "template": result.template,
                }
            )
    report["results"] = results
    """)

#: Drives the browser module's form API (WP2's ``generation/browser.py``).
BROWSER_SCRIPT = textwrap.dedent("""
    import io
    import zipfile

    from fastapi_fastkit.generation import browser, seeded_secret_factory

    def form(level, **values):
        data = {
            "schema": browser.FORM_SCHEMA,
            "project_name": "browser_" + level.replace("-", "_"),
            "level": level,
            "database": None,
            "customise": False,
            "features": {},
            "package_manager": "uv",
            "author": "",
            "author_email": "",
            "description": "",
            "extra_packages": [],
        }
        data.update(values)
        return data

    results = []
    for level in ("hello", "production"):
        checked = browser.check_form(form(level))
        archive, meta = browser.build(
            form(level), secret_factory=seeded_secret_factory(level), work_dir=WORK
        )
        names = zipfile.ZipFile(io.BytesIO(archive)).namelist()
        results.append(
            {
                "level": level,
                "ok": checked["ok"],
                "files": len(checked["files"]),
                "zip_entries": len(names),
                "meta_files": len(meta["files"]),
            }
        )
    report["model_levels"] = len(browser.form_model("en")["levels"])
    report["results"] = results
    """)


def _run_blocked(script: str, work_dir: Path) -> Dict[str, Any]:
    """Run ``script`` in an isolated interpreter with rich/click blocked."""
    env = dict(os.environ)
    env["FASTKIT_CLI_ONLY"] = json.dumps(list(CLI_ONLY_MODULES))
    env.pop("PYTEST_CURRENT_TEST", None)
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            PRELUDE + script + EPILOGUE,
            PACKAGE_PARENT,
            str(work_dir),
        ],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=600,
        check=False,
    )
    assert completed.returncode == 0, (
        f"child failed ({completed.returncode})\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
    lines = [
        line for line in completed.stdout.splitlines() if line.startswith("REPORT ")
    ]
    assert len(lines) == 1, completed.stdout
    report: Dict[str, Any] = json.loads(lines[0][len("REPORT ") :])
    return report


def test_generation_imports_and_runs_without_click_or_rich(tmp_path: Path) -> None:
    report = _run_blocked(GENERATION_SCRIPT, tmp_path)

    assert report["loaded"] == []
    results: List[Dict[str, Any]] = report["results"]
    assert len(results) == 20
    for result in results:
        assert result["files"] > 0, result
        assert result["plan_matches"], result
        assert result["disk_matches"], result
        assert result["steps"] > 0, result
    by_case = {result["case"]: result for result in results}
    # hello and the template levels have no feature sections; domain with
    # JWT and the production bundle have some.
    assert by_case["hello_uv"]["sections"] == 0
    assert by_case["domain_uv"]["sections"] > 0
    assert by_case["production_poetry"]["sections"] > 0


def test_generation_imports_without_cli_only_modules(tmp_path: Path) -> None:
    script = textwrap.dedent("""
        import fastapi_fastkit.generation
        import fastapi_fastkit.generation.guide
        import fastapi_fastkit.utils.output
        import fastapi_fastkit.utils.project_meta
        import fastapi_fastkit.utils.validation
        import fastapi_fastkit.core.known
        """)
    report = _run_blocked(script, tmp_path)

    assert report["loaded"] == []


def test_browser_module_runs_without_click_or_rich(tmp_path: Path) -> None:
    report = _run_blocked(BROWSER_SCRIPT, tmp_path)

    assert report["loaded"] == []
    assert report["model_levels"] >= 5
    for result in report["results"]:
        assert result["ok"], result
        assert result["files"] == result["zip_entries"] == result["meta_files"]


def test_blocked_import_is_reported(tmp_path: Path) -> None:
    """The harness itself fails loudly when the child imports click or rich."""
    with pytest.raises(AssertionError, match="blocked import of (click|rich)"):
        _run_blocked("import fastapi_fastkit.utils.main\n", tmp_path)
