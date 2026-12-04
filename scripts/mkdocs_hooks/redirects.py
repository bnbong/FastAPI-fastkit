# --------------------------------------------------------------------------
# MkDocs hook: redirect pages for documentation addresses that moved.
#
# mkdocs.yml lists this file under ``hooks:``. After each locale's build
# (mkdocs-static-i18n runs ``on_post_build`` once per locale, with
# ``site_dir`` the site root and ``theme.language`` the locale) it writes
# ``<old>/index.html`` with a meta refresh to the new page, for every entry
# of REDIRECTS. A page that is still built at the old address (a locale page
# not yet rewritten) is left alone; the redirect appears once its source
# file is deleted. A redirect page from an earlier build into the same site
# directory (it carries MARKER) is rewritten, so a changed target applies.
#
# When you move or delete a page, add its old path here.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import html
import logging
import os
import posixpath
from typing import Any, Mapping

log = logging.getLogger("mkdocs.hooks.fastkit_redirects")

#: Old page path (``docs/<lang>/`` relative, without ``.md``) -> new page
#: URL path (directory URL without the trailing slash, optional ``#anchor``).
REDIRECTS: dict[str, str] = {
    "user-guide/installation": "start/installation",
    "user-guide/quick-start": "learn/generate",
    "user-guide/choosing-a-starter": "how-to/choose-a-level",
    "user-guide/creating-projects": "how-to/customise-features",
    "user-guide/adding-routes": "learn/extend",
    "user-guide/using-templates": "how-to/example-projects",
    "user-guide/cli-reference": "reference/cli",
    "tutorial/getting-started": "learn/generate",
    "tutorial/basic-api-server": "learn/understand",
    "tutorial/first-project": "learn/extend",
    "tutorial/domain-starter": "learn/migrate",
    "tutorial/auth-jwt": "how-to/example-projects#fastapi-auth-jwt",
    "tutorial/sqlmodel": "how-to/example-projects#fastapi-sqlmodel",
    "tutorial/llm-agent": "how-to/example-projects#fastapi-llm-agent",
    "tutorial/custom-response-handling": (
        "how-to/example-projects#fastapi-custom-response"
    ),
    "tutorial/mcp-integration": "how-to/example-projects#fastapi-mcp",
    "reference/faq": "how-to/troubleshooting",
    "reference/preset-feature-matrix": "reference/levels-and-features",
    "reference/template-quality-assurance": "contributing/template-creation-guide",
    "reference/translation-status": "contributing/translation-guide",
    "contributing/code-guidelines": "contributing/development-setup",
    # 1.x pages deleted with their templates.
    "tutorial/async-crud-api": "how-to/example-projects#fastapi-sqlmodel",
    "tutorial/database-integration": "learn/migrate",
    "tutorial/docker-deployment": "learn/deploy",
}

#: Marks a page this hook wrote, so a later build into the same site
#: directory may replace it (a real page at the old address is never replaced).
MARKER = "<!-- fastkit:redirect -->"

_PAGE = """<!doctype html>
{marker}
<html lang="{lang}">
<head>
<meta charset="utf-8">
<title>Redirecting...</title>
<link rel="canonical" href="{url}">
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={url}">
</head>
<body>
<p>This page has moved: <a href="{url}">{url}</a></p>
</body>
</html>
"""


def relative_url(old: str, new: str) -> str:
    """URL of the ``new`` page as seen from the ``old`` page's directory URL.

    >>> relative_url("tutorial/auth-jwt", "how-to/example-projects#fastapi-auth-jwt")
    '../../how-to/example-projects/#fastapi-auth-jwt'
    """
    path, _, anchor = new.partition("#")
    url = posixpath.relpath(path, old) + "/"
    return url + "#" + anchor if anchor else url


def _written_by_hook(path: str) -> bool:
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return MARKER in handle.read(4096)
    except OSError:
        return False


def write_redirects(site_dir: str, lang: str) -> int:
    """Write the redirect pages of one locale; return how many were written."""
    prefix = [] if lang == "en" else [lang]
    written = 0
    for old, new in REDIRECTS.items():
        dest = os.path.join(site_dir, *prefix, *old.split("/"), "index.html")
        if os.path.exists(dest) and not _written_by_hook(dest):
            continue
        url = html.escape(relative_url(old, new), quote=True)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(_PAGE.format(marker=MARKER, lang=html.escape(lang), url=url))
        written += 1
    return written


def on_post_build(config: Mapping[str, Any], **kwargs: Any) -> None:
    lang = config["theme"]["language"] or "en"
    written = write_redirects(config["site_dir"], lang)
    log.info("fastkit redirects: %d page(s) written for '%s'", written, lang)
