# --------------------------------------------------------------------------
# Values fastkit itself has shipped as examples, in any version.
#
# The sets live in ``fastapi_fastkit.core.known`` so generation can use them
# without importing the doctor package (which loads click and rich); this
# module keeps the old import path working.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from fastapi_fastkit.core.known import (
    ENV_EXAMPLE_NAMES,
    KNOWN_EXAMPLE_SECRETS,
    MCP_DEMO_PASSWORDS,
    NON_SECRET_ENV_NAMES,
)

__all__ = [
    "ENV_EXAMPLE_NAMES",
    "KNOWN_EXAMPLE_SECRETS",
    "MCP_DEMO_PASSWORDS",
    "NON_SECRET_ENV_NAMES",
]
