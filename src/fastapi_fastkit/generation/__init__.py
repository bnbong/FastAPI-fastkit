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
from fastapi_fastkit.generation.errors import GenerationError, SpecError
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
    "GenerationError",
    "GenerationPlan",
    "GenerationResult",
    "GenerationSpec",
    "ProjectInfo",
    "SecretFactory",
    "SpecError",
    "default_secret_factory",
    "generate",
    "plan",
    "seeded_secret_factory",
    "spec_from_config",
]
