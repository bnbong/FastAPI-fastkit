# --------------------------------------------------------------------------
# User-facing messages as data.
#
# Generation must not print: the browser build has no terminal, and the CLI
# wants to decide when panels appear. The ``print_*`` helpers in
# ``fastapi_fastkit.utils.output`` (click/rich-free, used by the generation
# path) and in ``fastapi_fastkit.utils.main`` (the rich renderer) hand their
# message to :func:`emit` first; while a :func:`capture_messages` block is active the message is recorded
# here instead of being drawn, and the caller replays it later.
#
# Standard library only, so it can be imported anywhere (and under Pyodide).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Iterator, List, Literal, Optional, cast

MessageLevel = Literal["info", "success", "warning", "error"]

#: Levels :func:`emit` accepts, in no particular order.
MESSAGE_LEVELS: tuple[str, ...] = ("info", "success", "warning", "error")


@dataclass(frozen=True)
class Message:
    """One message a ``print_*`` helper would have shown."""

    level: MessageLevel
    text: str
    title: str


_SINK: ContextVar[Optional[List[Message]]] = ContextVar(
    "fastkit_message_sink", default=None
)


@contextmanager
def capture_messages() -> Iterator[List[Message]]:
    """
    Record messages instead of printing them for the duration of the block.

    Blocks nest: the innermost one receives the messages. The yielded list
    keeps growing while the block runs and stays readable afterwards.
    """
    sink: List[Message] = []
    token = _SINK.set(sink)
    try:
        yield sink
    finally:
        _SINK.reset(token)


def emit(level: str, text: str, title: str) -> bool:
    """
    Record a message when a capture is active.

    :param level: One of :data:`MESSAGE_LEVELS`
    :param text: Message text
    :param title: Panel title
    :return: True when the message was recorded (the caller must not print
        it), False when nothing is capturing
    :raises ValueError: If ``level`` is not a known level
    """
    if level not in MESSAGE_LEVELS:
        raise ValueError(f"Unknown message level: {level!r}")
    sink = _SINK.get()
    if sink is None:
        return False
    sink.append(Message(cast(MessageLevel, level), text, title))
    return True


def is_capturing() -> bool:
    """Return True while a :func:`capture_messages` block is active."""
    return _SINK.get() is not None


__all__ = [
    "MESSAGE_LEVELS",
    "Message",
    "MessageLevel",
    "capture_messages",
    "emit",
    "is_capturing",
]
