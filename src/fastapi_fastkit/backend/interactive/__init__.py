# --------------------------------------------------------------------------
# Interactive module for FastAPI-fastkit
#
# Provides the prompts, the guided ``init`` dialogue, the project summary
# used for interactive project creation and the "Next steps" panel printed
# after it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from .next_steps import render_next_steps
from .prompts import (
    prompt_authentication_selection,
    prompt_caching_selection,
    prompt_custom_packages,
    prompt_database_selection,
    prompt_deployment_options,
    prompt_logging_selection,
    prompt_migrations_selection,
    prompt_monitoring_selection,
    prompt_package_manager_selection,
    prompt_testing_selection,
    prompt_tooling_selection,
    prompt_utilities_selection,
)
from .selectors import multi_select_prompt, render_selection_table
from .summary import ProjectSummary, render_project_summary
from .validators import (
    sanitize_custom_packages,
    validate_feature_compatibility,
    validate_package_name,
)

__all__ = [
    "ProjectSummary",
    "prompt_database_selection",
    "prompt_authentication_selection",
    "prompt_logging_selection",
    "prompt_migrations_selection",
    "prompt_tooling_selection",
    "prompt_testing_selection",
    "prompt_deployment_options",
    "prompt_custom_packages",
    "prompt_caching_selection",
    "prompt_monitoring_selection",
    "prompt_utilities_selection",
    "prompt_package_manager_selection",
    "render_next_steps",
    "render_project_summary",
    "render_selection_table",
    "multi_select_prompt",
    "validate_package_name",
    "validate_feature_compatibility",
    "sanitize_custom_packages",
]
