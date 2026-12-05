# --------------------------------------------------------------------------
# Secret values written into a generated project's local ``.env``.
#
# ``SECRET_KEY`` is the only random value generation produces. It comes from
# an injectable factory so tests (and the web/CLI comparison) can get
# reproducible trees without a CLI switch for predictable secrets.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import base64
import hashlib
import itertools
import secrets
from typing import Callable

#: Returns one fresh secret per call.
SecretFactory = Callable[[], str]


def default_secret_factory() -> str:
    """Return a random URL-safe secret (43 characters)."""
    return secrets.token_urlsafe(32)


def seeded_secret_factory(seed: str) -> SecretFactory:
    """
    Return a factory whose values depend only on ``seed`` and the call count.

    The values have the shape of :func:`default_secret_factory` output (43
    URL-safe base64 characters, no padding). Meant for tests; never use a
    seeded factory for a real project.

    :param seed: Any string; equal seeds give equal sequences
    :return: Factory producing the n-th value of the seed's sequence
    """
    counter = itertools.count()

    def factory() -> str:
        digest = hashlib.sha256(f"{seed}:{next(counter)}".encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    return factory


__all__ = ["SecretFactory", "default_secret_factory", "seeded_secret_factory"]
