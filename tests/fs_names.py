# --------------------------------------------------------------------------
# File names the running file system encoding cannot hold.
#
# A project directory is named after the project, so a test that writes
# ``café_api`` to disk needs a file system encoding that can encode "é".
# Linux under a C locale with UTF-8 mode off (PYTHONUTF8=0, the CI
# encoding-guard job) uses ASCII for file names; neither ``fastkit init`` nor
# ``browser.build`` can create such a directory there, so the test is
# skipped instead of failing on the environment. macOS and Windows always
# encode file names as UTF-8.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import sys
from typing import Optional

import pytest


def unencodable_name_reason(name: str) -> Optional[str]:
    """Why ``name`` cannot be a file name here, or ``None`` when it can.

    ``sys.getfilesystemencoding()`` is read at call time (``os.fsencode``
    captures it at import), and the check is strict: no error handler may
    replace or escape a character the encoding lacks.
    """
    encoding = sys.getfilesystemencoding()
    try:
        name.encode(encoding)
    except UnicodeEncodeError:
        return (
            f"{name!r} cannot be a file name under the file system encoding "
            f"{encoding!r} (a non-UTF-8 C locale); the CLI could not create "
            "this project directory either"
        )
    return None


def skip_unless_encodable_name(name: str) -> None:
    """Skip the running test when ``name`` cannot be written to disk here."""
    reason = unencodable_name_reason(name)
    if reason:
        pytest.skip(reason)
