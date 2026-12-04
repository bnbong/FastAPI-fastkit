# --------------------------------------------------------------------------
# The generation API.
#
# ``generate(spec, target_dir)`` writes one project from a
# :class:`GenerationSpec`, without prompts, subprocesses, tool probing or
# console output. The CLI (through ``ProjectScaffolder``) and the browser
# build both call it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from fastapi_fastkit.generation.dependencies import (
    choice_dependency_conflict,
    dependency_name_conflict,
)
from fastapi_fastkit.generation.errors import ChoiceError, GenerationError, SpecError
from fastapi_fastkit.generation.levels import (
    ProjectChoice,
    choice_from_config,
    choice_spec,
    choice_to_config,
    database_choices,
    default_database,
    default_selection,
    effective_selection,
    level_ids,
    selection_notes,
    uses_template_mode,
)
from fastapi_fastkit.generation.pipeline import (
    GenerationPlan,
    GenerationResult,
    generate,
    plan,
)
from fastapi_fastkit.generation.secrets import (
    SecretFactory,
    default_secret_factory,
    seeded_secret_factory,
)
from fastapi_fastkit.generation.spec import (
    GenerationSpec,
    ProjectInfo,
    spec_from_config,
)

__all__ = [
    "ChoiceError",
    "GenerationError",
    "GenerationPlan",
    "GenerationResult",
    "GenerationSpec",
    "ProjectChoice",
    "ProjectInfo",
    "SecretFactory",
    "SpecError",
    "choice_dependency_conflict",
    "choice_from_config",
    "choice_spec",
    "choice_to_config",
    "database_choices",
    "default_database",
    "default_secret_factory",
    "default_selection",
    "dependency_name_conflict",
    "effective_selection",
    "generate",
    "level_ids",
    "plan",
    "seeded_secret_factory",
    "selection_notes",
    "spec_from_config",
    "uses_template_mode",
]
