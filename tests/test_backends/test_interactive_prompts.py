# --------------------------------------------------------------------------
# Test cases for backend/interactive/prompts.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import dataclasses
from unittest.mock import patch

import click
import pytest

from fastapi_fastkit.backend.interactive import prompts
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig


class TestPromptDatabaseSelection:
    """Test cases for prompt_database_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_database_selection_postgresql(self, mock_prompt) -> None:
        """Test selecting PostgreSQL database."""
        # given
        settings = FastkitConfig()
        # Assuming PostgreSQL is first in catalog
        mock_prompt.return_value = 1

        # when
        result = prompts.prompt_database_selection(settings)

        # then
        assert "type" in result
        assert "packages" in result


class TestPromptAuthenticationSelection:
    """Test cases for prompt_authentication_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_authentication_selection(self, mock_prompt) -> None:
        """Test selecting authentication method."""
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 1  # First option

        # when
        result = prompts.prompt_authentication_selection(settings)

        # then
        assert isinstance(result, str)


class TestPromptPackageManagerSelection:
    """Test cases for prompt_package_manager_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_package_manager_selection(self, mock_prompt) -> None:
        """Test selecting package manager."""
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 1

        # when
        result = prompts.prompt_package_manager_selection(settings)

        # then
        assert isinstance(result, str)
        assert result in ["pip", "uv", "pdm", "poetry"]


class TestPromptCustomPackages:
    """Test cases for prompt_custom_packages function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.console.input")
    def test_prompt_custom_packages_with_input(self, mock_input) -> None:
        """Test entering custom packages."""
        # given
        mock_input.return_value = "requests, aiohttp, httpx"

        # when
        result = prompts.prompt_custom_packages()

        # then
        assert isinstance(result, list)
        assert "requests" in result
        assert "aiohttp" in result
        assert "httpx" in result

    @patch("fastapi_fastkit.backend.interactive.prompts.console.input")
    def test_prompt_custom_packages_empty(self, mock_input) -> None:
        """Test skipping custom packages."""
        # given
        mock_input.return_value = ""

        # when
        result = prompts.prompt_custom_packages()

        # then
        assert result == []


class TestPromptDeploymentOptions:
    """Test cases for prompt_deployment_options function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_deployment_options_none(self, mock_prompt) -> None:
        """Test selecting no deployment options."""
        # given
        mock_prompt.return_value = 3  # "None" option

        # when
        result = prompts.prompt_deployment_options()

        # then
        assert result == []

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_deployment_options_docker(self, mock_prompt) -> None:
        """Test selecting Docker deployment."""
        # given
        mock_prompt.return_value = 1  # "Docker" option

        # when
        result = prompts.prompt_deployment_options()

        # then
        assert "Docker" in result

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_prompt_deployment_options_docker_compose(self, mock_prompt) -> None:
        """Test selecting docker-compose deployment."""
        # given
        mock_prompt.return_value = 2  # "docker-compose" option

        # when
        result = prompts.prompt_deployment_options()

        # then
        assert "Docker" in result
        assert "docker-compose" in result


class TestPromptLoggingSelection:
    """Test cases for prompt_logging_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_selects_structured_logging(self, mock_prompt) -> None:
        """Test picking the structured (JSON) logging option."""
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 1

        # when
        result = prompts.prompt_logging_selection(settings)

        # then
        assert result == "structured"

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_defaults_to_none(self, mock_prompt) -> None:
        """Test that the prompt defaults to the last (None) option."""
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 2

        # when
        result = prompts.prompt_logging_selection(settings)

        # then
        assert result == "None"
        assert mock_prompt.call_args.kwargs["default"] == 2


class TestPromptMigrationsSelection:
    """Test cases for prompt_migrations_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_recommends_alembic_for_sql_databases(
        self, mock_render, mock_prompt
    ) -> None:
        """A relational database recommends Alembic; the default stays None.

        The default is what the project gets without customising, so the
        database no longer changes it.
        """
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 2

        # when
        result = prompts.prompt_migrations_selection(settings, "PostgreSQL")

        # then
        assert result == "None"
        assert mock_prompt.call_args.kwargs["default"] == 2
        assert (
            "(recommended for SQL databases)"
            in mock_render.call_args.args[1]["Alembic"]
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_explicit_default_is_preselected(self, mock_prompt) -> None:
        """The production bundle passes Alembic as the default."""
        # given
        mock_prompt.return_value = 1

        # when
        result = prompts.prompt_migrations_selection(
            FastkitConfig(), "PostgreSQL", default="Alembic"
        )

        # then
        assert result == "Alembic"
        assert mock_prompt.call_args.kwargs["default"] == 1

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_defaults_to_none_without_a_sql_database(self, mock_prompt) -> None:
        """Alembic has nothing to migrate on MongoDB, so it is not default."""
        # given
        settings = FastkitConfig()
        mock_prompt.return_value = 2

        # when
        result = prompts.prompt_migrations_selection(settings, "MongoDB")

        # then
        assert result == "None"
        assert mock_prompt.call_args.kwargs["default"] == 2


class TestPromptToolingSelection:
    """Test cases for prompt_tooling_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_parses_a_comma_separated_multi_select(self, mock_console) -> None:
        """Test selecting several tooling options at once."""
        # given
        settings = FastkitConfig()
        mock_console.input.return_value = "1,5"

        # when
        result = prompts.prompt_tooling_selection(settings)

        # then
        assert result == ["ruff", "makefile"]

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_empty_input_skips_tooling(self, mock_console) -> None:
        """Test that pressing Enter selects nothing."""
        # given
        settings = FastkitConfig()
        mock_console.input.return_value = ""

        # when
        result = prompts.prompt_tooling_selection(settings)

        # then
        assert result == []

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_invalid_input_is_asked_again(self, mock_console) -> None:
        """A non-numeric answer is refused and asked again, never dropped."""
        # given
        settings = FastkitConfig()
        mock_console.input.side_effect = ["ruff, makefile", "9", "1"]

        # when
        result = prompts.prompt_tooling_selection(settings)

        # then
        assert result == ["ruff"]
        assert mock_console.input.call_count == 3
        printed = [str(c.args[0]) for c in mock_console.print.call_args_list]
        assert (
            printed.count(
                "[red]Invalid selection. Enter numbers between 1 and 5, separated "
                "by commas.[/red]"
            )
            == 2
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_preselection_is_kept_by_enter(self, mock_console) -> None:
        """Enter keeps the bundle's tools; the prompt names their numbers."""
        # given
        mock_console.input.return_value = ""

        # when
        result = prompts.prompt_tooling_selection(
            FastkitConfig(), preselected=("ruff", "github-actions")
        )

        # then
        assert result == ["ruff", "github-actions"]
        mock_console.input.assert_called_once_with(
            "\n[cyan]Your choice (Enter keeps 1,3; 0 for none):[/cyan] "
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_zero_clears_the_preselection(self, mock_console) -> None:
        # given
        mock_console.input.return_value = "0"

        # when
        result = prompts.prompt_tooling_selection(
            FastkitConfig(), preselected=("ruff",)
        )

        # then
        assert result == []

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_an_answer_replaces_the_preselection(self, mock_console) -> None:
        # given: repeated numbers count once
        mock_console.input.return_value = "2, 2,1"

        # when
        result = prompts.prompt_tooling_selection(
            FastkitConfig(), preselected=("ruff", "github-actions")
        )

        # then
        assert result == ["pre-commit", "ruff"]

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_zero_without_a_preselection_is_invalid(self, mock_console) -> None:
        # given
        mock_console.input.side_effect = ["0", ""]

        # when
        result = prompts.prompt_tooling_selection(FastkitConfig())

        # then
        assert result == []
        assert mock_console.input.call_count == 2
        assert all(
            c.args[0] == "\n[cyan]Your choice (or press Enter to skip):[/cyan] "
            for c in mock_console.input.call_args_list
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_never_offers_the_none_sentinel(self, mock_console) -> None:
        """``None`` is the absence of a selection, not a selectable option."""
        # given
        settings = FastkitConfig()
        mock_console.input.side_effect = ["1,2,3,4,5,6", "1,2,3,4,5"]

        # when
        result = prompts.prompt_tooling_selection(settings)

        # then: 6 would be None; it is out of range and asked again
        assert "None" not in result
        assert len(result) == 5
        assert mock_console.input.call_count == 2


class TestPromptUtilitiesSelection:
    """Test cases for prompt_utilities_selection function."""

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_descriptions_name_what_is_generated(self, mock_console) -> None:
        """Rate-Limiting uses ``limits``; built-in behaviour is not a choice."""
        # given
        settings = FastkitConfig()
        mock_console.input.return_value = ""

        # when
        result = prompts.prompt_utilities_selection(settings)

        # then
        assert result == []
        printed = " ".join(str(c.args[0]) for c in mock_console.print.call_args_list)
        assert "Rate-Limiting Per-client API rate limits (limits)" in printed
        assert "WebSocket Example WebSocket endpoint (websockets)" in printed
        assert "slowapi" not in printed
        # CORS and pagination are always generated: described, not numbered.
        assert "CORS support" in printed and "paginated" in printed
        assert "Built-in" not in printed
        numbered = [
            str(c.args[0])
            for c in mock_console.print.call_args_list
            if str(c.args[0]).lstrip().startswith("[cyan]")
        ]
        assert not any("CORS" in line or "Pagination" in line for line in numbered)

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_numbers_follow_the_offered_options(self, mock_console) -> None:
        """Option 1 is the first offered utility, not a built-in one."""
        # given
        settings = FastkitConfig()
        mock_console.input.return_value = "1,2"

        # when
        result = prompts.prompt_utilities_selection(settings)

        # then
        assert result == ["Rate-Limiting", "WebSocket"]


class TestCatalogDrivenPrompts:
    """Option lists, texts and defaults come from the catalog."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_prompts_show_the_catalog_summaries(self, mock_render, mock_prompt) -> None:
        """Every offered option has a summary, None options included."""
        # given
        mock_prompt.return_value = 1
        settings = FastkitConfig()
        catalog = load_catalog()

        # when
        tasks = prompts.prompt_async_tasks_selection(settings)
        caching = prompts.prompt_caching_selection(settings)

        # then
        assert (tasks, caching) == ("Celery", "Redis")
        task_options = mock_render.call_args_list[0].args[1]
        cache_options = mock_render.call_args_list[1].args[1]
        for axis_id, shown in (
            ("async_tasks", task_options),
            ("caching", cache_options),
        ):
            axis = catalog.axis(axis_id)
            assert shown == {option.id: option.summary for option in axis.options}
            assert all(shown.values())
        # "None" is the default of both prompts.
        assert [c.kwargs["default"] for c in mock_prompt.call_args_list] == [3, 2]

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_prompts_without_summaries_show_packages(
        self, mock_render, mock_prompt
    ) -> None:
        """An option without a catalog summary keeps the ``Packages: ...`` text."""
        # given
        mock_prompt.return_value = 1
        axis = load_catalog().axis("async_tasks")
        bare = dataclasses.replace(
            axis,
            options=tuple(
                dataclasses.replace(option, summary=None) for option in axis.options
            ),
        )

        # when
        with patch.object(prompts, "_axis", return_value=bare):
            tasks = prompts.prompt_async_tasks_selection(FastkitConfig())

        # then
        assert tasks == "Celery"
        assert mock_render.call_args_list[0].args[1] == {
            "Celery": "Packages: celery[redis], redis[hiredis]",
            "Dramatiq": "Packages: dramatiq[redis], redis[hiredis]",
            "None": "Packages: None",
        }

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_monitoring_uses_catalog_summaries(self, mock_render, mock_prompt) -> None:
        """Monitoring options are described by their catalog summaries."""
        # given
        mock_prompt.return_value = 3

        # when
        result = prompts.prompt_monitoring_selection(FastkitConfig())

        # then
        assert result == "Prometheus"
        assert mock_render.call_args.args[1] == {
            "Loguru": "Enhanced logging with Loguru",
            "OpenTelemetry": "Distributed tracing and metrics",
            "Prometheus": "Prometheus metrics instrumentation",
            "None": "No additional monitoring",
        }
        assert mock_prompt.call_args.kwargs["default"] == 4

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_testing_default_is_the_second_option(
        self, mock_render, mock_prompt
    ) -> None:
        """Enter on the testing prompt keeps selecting the second entry."""
        # given
        mock_prompt.return_value = 2

        # when
        result = prompts.prompt_testing_selection(FastkitConfig())

        # then
        assert mock_prompt.call_args.kwargs["default"] == 2
        assert result == "Coverage"

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    @patch("fastapi_fastkit.backend.interactive.prompts.render_selection_table")
    def test_migrations_with_an_unknown_database(
        self, mock_render, mock_prompt
    ) -> None:
        """An unknown database is not relational: Alembic is not recommended."""
        # given
        mock_prompt.return_value = 2

        # when
        result = prompts.prompt_migrations_selection(FastkitConfig(), "Oracle")

        # then
        assert result == "None"
        assert mock_prompt.call_args.kwargs["default"] == 2
        assert (
            "(needs a relational database)" in mock_render.call_args.args[1]["Alembic"]
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_utilities_invalid_input_is_asked_again(self, mock_console) -> None:
        """Non-numeric input is refused; Enter then skips the step."""
        # given
        mock_console.input.side_effect = ["one, two", ""]

        # when
        result = prompts.prompt_utilities_selection(FastkitConfig())

        # then
        assert result == []
        assert mock_console.input.call_count == 2

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_utilities_preselection(self, mock_console) -> None:
        # given
        mock_console.input.return_value = ""

        # when
        result = prompts.prompt_utilities_selection(
            FastkitConfig(), preselected=("WebSocket",)
        )

        # then
        assert result == ["WebSocket"]
        mock_console.input.assert_called_once_with(
            "\n[cyan]Your choice (Enter keeps 2; 0 for none):[/cyan] "
        )

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_deployment_options_come_from_the_catalog(
        self, mock_prompt, mock_console
    ) -> None:
        """Deployment targets and their texts are the catalog's."""
        # given
        mock_prompt.return_value = 3

        # when
        prompts.prompt_deployment_options()

        # then
        printed = [str(c.args[0]) for c in mock_console.print.call_args_list]
        assert "  [cyan]1[/cyan]. Docker - Generate Dockerfile" in printed
        assert "  [cyan]3[/cyan]. None - No deployment configuration" in printed
        assert mock_prompt.call_args.kwargs["default"] == 3

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_deployment_default_follows_the_selection(
        self, mock_prompt, mock_console
    ) -> None:
        """docker-compose wins over Docker; nothing selected means None."""
        # given
        mock_prompt.return_value = 2

        # when
        compose = prompts.prompt_deployment_options(
            default=("Docker", "docker-compose")
        )
        compose_default = mock_prompt.call_args.kwargs["default"]
        prompts.prompt_deployment_options(default=("Docker",))
        docker_default = mock_prompt.call_args.kwargs["default"]

        # then
        assert compose == ["Docker", "docker-compose"]
        assert (compose_default, docker_default) == (2, 1)


class TestPromptDefaults:
    """Single-select prompts take the value Enter keeps."""

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_database_default(self, mock_prompt) -> None:
        # given
        mock_prompt.return_value = 5

        # when
        result = prompts.prompt_database_selection(FastkitConfig(), default="SQLite")

        # then
        assert result["type"] == "SQLite"
        assert mock_prompt.call_args.kwargs["default"] == 5

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_database_options_show_catalog_summaries(self, mock_prompt) -> None:
        # given
        mock_prompt.return_value = 1

        # when
        with patch(
            "fastapi_fastkit.backend.interactive.prompts.render_selection_table"
        ) as render:
            prompts.prompt_database_selection(FastkitConfig())

        # then
        options = render.call_args.args[1]
        assert options["PostgreSQL"] == "PostgreSQL through async SQLAlchemy (asyncpg)"
        assert options["None"] == "No database"
        assert mock_prompt.call_args.kwargs["default"] == 6

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_single_select_defaults(self, mock_prompt) -> None:
        # given
        mock_prompt.return_value = 1
        settings = FastkitConfig()

        # when
        prompts.prompt_authentication_selection(settings, default="JWT")
        auth_default = mock_prompt.call_args.kwargs["default"]
        prompts.prompt_logging_selection(settings, default="structured")
        logging_default = mock_prompt.call_args.kwargs["default"]
        prompts.prompt_testing_selection(settings, default="None")
        testing_default = mock_prompt.call_args.kwargs["default"]

        # then
        assert (auth_default, logging_default, testing_default) == (1, 1, 4)

    @patch("fastapi_fastkit.backend.interactive.prompts.click.prompt")
    def test_package_manager_default(self, mock_prompt) -> None:
        # given
        mock_prompt.return_value = 1

        # when
        prompts.prompt_package_manager_selection(FastkitConfig(), default="pip")
        pip_default = mock_prompt.call_args.kwargs["default"]
        prompts.prompt_package_manager_selection(FastkitConfig())
        catalog_default = mock_prompt.call_args.kwargs["default"]

        # then
        assert (pip_default, catalog_default) == (1, 2)


class TestPromptsAlwaysTerminate:
    """No prompt can loop forever: endless invalid input and EOF both stop."""

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_endless_invalid_multi_select_input_stops(self, mock_console) -> None:
        # given: the same wrong answer, forever
        mock_console.input.return_value = "not a number"

        # when / then
        with pytest.raises(prompts.PromptAborted, match="No valid answer after 10"):
            prompts.prompt_tooling_selection(FastkitConfig())
        assert mock_console.input.call_count == prompts.MAX_ATTEMPTS

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_end_of_input_stops_a_multi_select(self, mock_console) -> None:
        # given
        mock_console.input.side_effect = EOFError

        # when / then
        with pytest.raises(prompts.PromptAborted, match="Input ended") as raised:
            prompts.prompt_utilities_selection(FastkitConfig())
        assert raised.value.exit_code == 1

    @patch("fastapi_fastkit.backend.interactive.prompts.console")
    def test_end_of_input_stops_custom_packages(self, mock_console) -> None:
        mock_console.input.side_effect = EOFError

        with pytest.raises(prompts.PromptAborted):
            prompts.prompt_custom_packages()

    def test_endless_out_of_range_numbers_stop_a_single_select(self) -> None:
        # given: a real click.prompt whose terminal keeps answering 99
        answers = []

        def answer(text: str) -> str:
            answers.append(text)
            return "99"

        # when / then
        with (
            patch("click.termui.visible_prompt_func", side_effect=answer),
            pytest.raises(prompts.PromptAborted),
        ):
            prompts.prompt_caching_selection(FastkitConfig())
        assert len(answers) == prompts.MAX_ATTEMPTS

    def test_bounded_passes_valid_values_through(self) -> None:
        proc = prompts.bounded(click.IntRange(1, 3))

        assert proc("2") == 2
        with pytest.raises(click.BadParameter):
            proc("7")
