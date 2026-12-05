# --------------------------------------------------------------------------
# Test cases for catalog/export.py and ``python -m fastapi_fastkit.catalog``
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from fastapi_fastkit import __version__
from fastapi_fastkit.catalog import catalog_to_dict, dumps, load_catalog
from fastapi_fastkit.catalog.__main__ import main

CATALOG = load_catalog()


class TestDumps:
    def test_round_trip(self) -> None:
        data = json.loads(dumps(CATALOG))

        assert data == catalog_to_dict(CATALOG)
        assert list(data) == [
            "schema_version",
            "fastkit_version",
            "lang",
            "defaults",
            "levels",
            "presets",
            "preset_aliases",
            "templates",
            "package_managers",
            "axes",
            "rules",
            "concepts",
            "guide",
        ]
        assert data["fastkit_version"] == __version__
        assert data["lang"] == "en"
        assert data["preset_aliases"] == {"minimal": "single-module"}

    def test_output_is_stable(self) -> None:
        assert dumps(CATALOG) == dumps(load_catalog())
        assert dumps(CATALOG).endswith("}\n")

    def test_every_axis_and_option_is_present(self) -> None:
        data = catalog_to_dict(CATALOG)

        assert [axis["id"] for axis in data["axes"]] == [a.id for a in CATALOG.axes]
        for exported, axis in zip(data["axes"], CATALOG.axes):
            assert [o["id"] for o in exported["options"]] == list(axis.choice_ids)
        basic = data["axes"][3]["options"][0]
        assert basic["id"] == "Basic"
        assert basic["dev"] == ["pytest", "pytest-asyncio", "httpx", "httpx2"]
        production = next(
            level for level in data["levels"] if level["id"] == "production"
        )
        assert production["bundle"]["deployment"] == ["Docker", "docker-compose"]
        rule = next(r for r in data["rules"] if r["id"] == "sqlite-for-tests")
        assert rule["when"] == {"database": ["PostgreSQL", "MySQL"]}

    def test_nothing_machine_specific(self) -> None:
        text = dumps(CATALOG)

        assert os.getcwd() not in text
        assert str(Path.home()) not in text
        assert "\\\\" not in text
        assert '"executable"' not in text


class TestMain:
    def test_export_to_stdout(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["export"]) == 0

        assert json.loads(capsys.readouterr().out) == catalog_to_dict(CATALOG)

    def test_export_to_a_file(self, tmp_path: Path) -> None:
        out = tmp_path / "catalog.ko.json"

        assert main(["export", "--lang", "ko", "--out", str(out)]) == 0

        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["lang"] == "ko"

    def test_strings(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["strings"]) == 0

        parsed = tomllib.loads(capsys.readouterr().out)
        assert parsed["axes"]["database"]["label"] == "Database"

    def test_unknown_language_is_refused(self) -> None:
        with pytest.raises(SystemExit):
            main(["export", "--lang", "xx"])

    @pytest.mark.parametrize("command", [["export"], ["strings"]])
    def test_module_runs(self, command: list[str]) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "fastapi_fastkit.catalog", *command],
            capture_output=True,
            check=True,
        )

        text = result.stdout.decode("utf-8")
        if command == ["export"]:
            assert json.loads(text)["schema_version"] == 1
        else:
            assert tomllib.loads(text)["levels"]["hello"]["label"] == "Hello"
