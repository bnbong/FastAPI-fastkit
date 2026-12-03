# --------------------------------------------------------------------------
# Input validation utilities for interactive mode
#
# The functions live in ``fastapi_fastkit.utils.validation`` (no click/rich,
# so the generation path can use them); this module keeps the old import
# path working.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from fastapi_fastkit.utils.validation import (
    EMAIL_REGEX,
    ProjectNameProblem,
    project_name_problem,
    sanitize_custom_packages,
    validate_email_format,
    validate_feature_compatibility,
    validate_package_name,
    validate_project_name,
)

__all__ = [
    "EMAIL_REGEX",
    "ProjectNameProblem",
    "project_name_problem",
    "sanitize_custom_packages",
    "validate_email_format",
    "validate_feature_compatibility",
    "validate_package_name",
    "validate_project_name",
]
