# --------------------------------------------------------------------------
# Test cases for backend/interactive/guided.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import replace
from unittest.mock import patch

import click
import pytest

from fastapi_fastkit.backend.interactive import guided
from fastapi_fastkit.backend.interactive.selectors import MAX_ATTEMPTS, PromptAborted
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.levels import ProjectChoice
from fastapi_fastkit.generation.spec import ProjectInfo


class TestParseLevel:
    @pytest.mark.parametrize(
        "value,expected",
        [
            ("1", "hello"),
            ("5", "production"),
            ("Domain", "domain"),
            (" layered ", "layered"),
        ],
    )
    def test_numbers_and_names(self, value: str, expected: str) -> None:
        assert guided.parse_level(value) == expected

    @pytest.mark.parametrize("value", ["0", "6", "", "galaxy", "-1"])
    def test_rejects_everything_else(self, value: str) -> None:
        with pytest.raises(
            click.BadParameter, match="Enter a number from 1 to 5 or a level name."
        ):
            guided.parse_level(value)


def test_levels_table_uses_catalog_text() -> None:
    catalog = load_catalog()
    changed = replace(
        catalog,
        levels=tuple(
            (
                replace(level, description="Patched words")
                if level.id == "layered"
                else level
            )
            for level in catalog.levels
        ),
    )
    with (
        patch.object(guided, "load_catalog", return_value=changed),
        patch.object(guided, "console") as console,
    ):
        guided.render_levels_table()

    table = console.print.call_args_list[0].args[0]
    assert table.title == "Levels"
    cells = [list(column.cells) for column in table.columns]
    assert cells[1] == [level.id for level in catalog.levels]
    assert cells[2][2] == "Patched words"
    assert cells[2][0].endswith(" [bold green](default)[/bold green]")
    hint = console.print.call_args_list[1].args[0]
    assert "New to FastAPI? Start with hello." in hint


def test_ask_project_name_gives_up_after_too_many_invalid_names() -> None:
    with (
        patch.object(guided.click, "prompt", return_value="1bad") as prompt,
        patch.object(guided, "print_error"),
        pytest.raises(PromptAborted),
    ):
        guided.ask_project_name(lambda name: None)
    assert prompt.call_count == MAX_ATTEMPTS


def test_ask_project_details_gives_up_on_endless_bad_email() -> None:
    with (
        patch.object(guided.click, "prompt", return_value="bad"),
        patch.object(guided, "print_error"),
        pytest.raises(PromptAborted),
    ):
        guided.ask_project_details("", "")


def test_rule_errors_stop_after_too_many_attempts() -> None:
    # given: FastAPI-Users on MongoDB, chosen again and again
    choice = ProjectChoice(
        project=ProjectInfo(name="x"), level="domain", database="MongoDB"
    )
    with (
        patch.object(
            guided, "prompt_authentication_selection", return_value="FastAPI-Users"
        ) as ask,
        patch.object(guided, "print_error"),
        pytest.raises(PromptAborted),
    ):
        guided.customise_features(FastkitConfig(), choice)
    assert ask.call_count == MAX_ATTEMPTS


def test_level_prompt_gives_up_on_endless_invalid_input() -> None:
    with (
        patch("click.termui.visible_prompt_func", return_value="galaxy") as read,
        patch.object(guided, "console"),
        pytest.raises(PromptAborted),
    ):
        guided.ask_level()
    assert read.call_count == MAX_ATTEMPTS


def test_ask_customise_wording() -> None:
    with patch.object(guided.click, "confirm", return_value=True) as confirm:
        guided.ask_customise(True)
        guided.ask_customise(False)
    texts = [c.args[0] for c in confirm.call_args_list]
    assert texts == [
        "\nCustomise features?",
        "\nCustomise package manager and project details?",
    ]
    assert all(c.kwargs["default"] is False for c in confirm.call_args_list)


def test_ask_new_folder_and_confirm_creation() -> None:
    with patch.object(guided.click, "confirm", return_value=False) as confirm:
        assert guided.ask_new_folder("shop", default=False) is False
        assert guided.confirm_creation() is False
    assert confirm.call_args_list[0].args[0] == (
        "Create the project in a new folder 'shop'?"
    )
    assert confirm.call_args_list[1].args[0] == "\nCreate the project?"
    assert confirm.call_args_list[1].kwargs["default"] is True
