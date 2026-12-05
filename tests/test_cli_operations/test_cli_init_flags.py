# --------------------------------------------------------------------------
# Unit tests of ``init``'s flag parsing and of the machine defaults the CLI
# fills in (git identity, package manager).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import subprocess
from typing import Any, List
from unittest.mock import MagicMock, patch

import pytest

from fastapi_fastkit.commands import defaults
from fastapi_fastkit.commands.init import FeatureFlagError, parse_feature_flags

# The autouse fixture in tests/conftest.py replaces these two for every
# test; the references below were taken at import time, before it ran.
REAL_GIT_IDENTITY = defaults.git_identity
REAL_DEFAULT_PACKAGE_MANAGER = defaults.default_package_manager


class TestParseFeatureFlags:
    def test_values_are_matched_case_insensitively(self) -> None:
        assert parse_feature_flags(["authentication=jwt", "logging=STRUCTURED"]) == {
            "authentication": "JWT",
            "logging": "structured",
        }

    def test_multi_axes_take_a_list(self) -> None:
        assert parse_feature_flags(["tooling=Ruff, pre-commit"]) == {
            "tooling": ("ruff", "pre-commit")
        }

    def test_none_on_a_multi_axis_selects_nothing(self) -> None:
        assert parse_feature_flags(["tooling=None", "deployment=none"]) == {
            "tooling": (),
            "deployment": (),
        }

    def test_deployment_is_accepted(self) -> None:
        assert parse_feature_flags(["deployment=docker-compose"]) == {
            "deployment": ("docker-compose",)
        }

    def test_value_may_contain_an_equals_sign_split_once(self) -> None:
        with pytest.raises(FeatureFlagError, match="Unknown 'caching' option 'a=b'"):
            parse_feature_flags(["caching=a=b"])

    def test_no_flags(self) -> None:
        assert parse_feature_flags([]) == {}

    @pytest.mark.parametrize(
        "raw,message",
        [
            (["authentication"], "Invalid --feature 'authentication': expected"),
            (["=JWT"], "Invalid --feature '=JWT'"),
            (["authentication="], "Invalid --feature 'authentication='"),
            (["colour=red"], "Unknown feature 'colour' in --feature. Allowed: "),
            (["database=SQLite"], "Use --database to choose the database."),
            (
                ["caching=Redis", "caching=None"],
                "--feature caching is given more than once.",
            ),
            (["caching=Redis,None"], "--feature caching takes one value."),
            (["tooling=ruff,black"], "Unknown 'tooling' option 'black'. Allowed"),
        ],
    )
    def test_errors(self, raw: List[str], message: str) -> None:
        with pytest.raises(FeatureFlagError) as raised:
            parse_feature_flags(raw)
        assert str(raised.value).startswith(message)

    def test_unknown_axis_lists_every_axis(self) -> None:
        with pytest.raises(FeatureFlagError) as raised:
            parse_feature_flags(["colour=red"])
        message = str(raised.value)
        for axis in ("authentication", "tooling", "logging", "deployment"):
            assert axis in message
        assert "database" not in message


def _completed(stdout: str, returncode: int = 0) -> MagicMock:
    return MagicMock(stdout=stdout, returncode=returncode)


class TestGitIdentity:
    @patch("fastapi_fastkit.commands.defaults.subprocess.run")
    def test_reads_name_and_email(self, run: MagicMock) -> None:
        run.side_effect = [_completed("Jane Doe\n"), _completed("jane@example.com\n")]

        assert REAL_GIT_IDENTITY() == ("Jane Doe", "jane@example.com")
        first = run.call_args_list[0]
        assert first.args[0][-3:] == ["config", "--get", "user.name"]
        assert first.kwargs["encoding"] == "utf-8"
        assert first.kwargs["errors"] == "replace"
        assert first.kwargs["timeout"] == defaults.GIT_TIMEOUT
        assert first.kwargs["check"] is False

    @patch(
        "fastapi_fastkit.commands.defaults.subprocess.run",
        side_effect=FileNotFoundError("git"),
    )
    def test_git_missing(self, run: MagicMock) -> None:
        assert REAL_GIT_IDENTITY() == ("", "")

    @patch(
        "fastapi_fastkit.commands.defaults.subprocess.run",
        side_effect=subprocess.TimeoutExpired(["git"], 5),
    )
    def test_timeout(self, run: MagicMock) -> None:
        assert REAL_GIT_IDENTITY() == ("", "")

    @patch("fastapi_fastkit.commands.defaults.subprocess.run")
    def test_unset_values(self, run: MagicMock) -> None:
        run.return_value = _completed("", returncode=1)

        assert REAL_GIT_IDENTITY() == ("", "")

    @patch("fastapi_fastkit.commands.defaults.subprocess.run")
    def test_invalid_email_is_dropped(self, run: MagicMock) -> None:
        run.side_effect = [_completed("Jane"), _completed("not-an-email")]

        assert REAL_GIT_IDENTITY() == ("Jane", "")

    @patch("fastapi_fastkit.commands.defaults.subprocess.run")
    def test_missing_stdout(self, run: MagicMock) -> None:
        run.return_value = _completed(None)  # type: ignore[arg-type]

        assert REAL_GIT_IDENTITY() == ("", "")


class TestDefaultPackageManager:
    @pytest.mark.parametrize(
        "available,expected",
        [(True, ("uv", "")), (False, ("pip", "uv is not installed"))],
    )
    def test_uv_when_installed(self, available: bool, expected: Any) -> None:
        with patch(
            "fastapi_fastkit.commands.defaults.UvManager.is_available",
            return_value=available,
        ):
            assert REAL_DEFAULT_PACKAGE_MANAGER() == expected

    def test_conftest_keeps_the_machine_out(self) -> None:
        assert defaults.git_identity() == ("", "")
        assert defaults.default_package_manager() == ("uv", "")
