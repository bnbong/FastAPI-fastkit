# --------------------------------------------------------------------------
# Errors raised by the generation API.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Iterable

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.utils.messages import Message


class GenerationError(BackendExceptions):
    """Generation failed; ``messages`` holds what was emitted before it did."""

    def __init__(self, message: str, messages: Iterable[Message] = ()) -> None:
        super().__init__(message)
        self.messages: tuple[Message, ...] = tuple(messages)


class SpecError(GenerationError):
    """The generation spec (or the config it was built from) is unusable."""


class ChoiceError(SpecError):
    """A level or template choice (or the config it came from) is unusable."""


__all__ = ["ChoiceError", "GenerationError", "SpecError"]
