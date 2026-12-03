# --------------------------------------------------------------------------
# Values fastkit itself has shipped as examples, in any version.
#
# A project that still uses one of these runs with a secret everybody can
# read in fastkit's public repository. The set is collected from the
# templates' ``KNOWN_EXAMPLE_SECRET_KEYS``, the ``.env`` / ``.env.example``
# templates and the ``fastkit init`` fragments, including the values of
# releases before v1.5.2 (``git log -p`` on the templates and fragments).
# ``tests/test_backends/test_doctor_checks.py`` fails when a template adds a
# new example key that is missing here.
#
# Shared by ``fastkit doctor`` and generation (which refuses to write these
# values); ``fastapi_fastkit.backend.doctor.known`` re-exports the names.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------

#: Example secrets (SECRET_KEY, session keys, MCP API key placeholders).
KNOWN_EXAMPLE_SECRETS = frozenset(
    {
        # .env templates and KNOWN_EXAMPLE_SECRET_KEYS (every version)
        "changethis",
        "changethis-please-generate-a-real-32-byte-key",
        "changethis-please-use-openssl-rand-hex-32",
        # fastapi-mcp settings default and the ``fastkit init`` JWT module
        # before v1.5.2
        "your-secret-key-here-change-in-production",
        "your-secret-key-here",
        # ``fastkit init`` Session / OAuth2 modules before v1.5.2
        # (SESSION_SECRET_KEY default)
        "change-me-in-production",
        # fastapi-mcp .env template (commented example of MCP_API_KEY)
        "your-mcp-api-key-here",
    }
)

#: Passwords of the hard-coded demo accounts fastapi-mcp shipped before
#: v1.5.2 (``user1`` / ``user2`` / ``admin``).
MCP_DEMO_PASSWORDS = frozenset({"password123", "password456", "admin123"})

#: ``.env`` variants meant to be committed (no real values).
ENV_EXAMPLE_NAMES = frozenset(
    {".env.example", ".env.sample", ".env.template", ".env.dist", ".env.defaults"}
)

#: Variables whose value is never a secret in a fastkit project. Only these
#: keep their value when ``.env.example`` is written from ``.env``, and
#: only when the value itself does not look like a secret.
NON_SECRET_ENV_NAMES = frozenset(
    {
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "ALGORITHM",
        "API_V1_PREFIX",
        "API_V1_STR",
        "BACKEND_CORS_ORIGINS",
        "DEBUG",
        "ENABLE_DEMO_USERS",
        "ENV",
        "ENVIRONMENT",
        "FRONTEND_HOST",
        "HOST",
        "JWT_ALGORITHM",
        "LLM_MAX_TOKENS",
        "LLM_MODEL",
        "LLM_PROVIDER",
        "LLM_TEMPERATURE",
        "LOG_FORMAT",
        "LOG_LEVEL",
        "MCP_DESCRIPTION",
        "MCP_ENABLED",
        "MCP_MOUNT_PATH",
        "MCP_TITLE",
        "PORT",
        "POSTGRES_DB",
        "POSTGRES_PORT",
        "POSTGRES_SERVER",
        "PROJECT_NAME",
        "REFRESH_TOKEN_EXPIRE_DAYS",
        "SESSION_MAX_AGE",
        "TZ",
        "VERSION",
        "WORKERS",
    }
)

__all__ = [
    "ENV_EXAMPLE_NAMES",
    "KNOWN_EXAMPLE_SECRETS",
    "MCP_DEMO_PASSWORDS",
    "NON_SECRET_ENV_NAMES",
]
