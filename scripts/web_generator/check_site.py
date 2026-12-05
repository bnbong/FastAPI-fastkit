#!/usr/bin/env python3
# --------------------------------------------------------------------------
# Check a built docs site for the web generator page
#
#   mkdocs build --strict -d site
#   python scripts/web_generator/check_site.py site
#
# - the assets exist once, at site/assets/fastkit-generator/, and hold every
#   file the manifest, pyodide.toml and the languages need;
# - each locale's start/web-generator/index.html has the mount element and
#   the module script, and that script exists next to the page.
# Stdlib only; exit 1 with one line per problem.
# --------------------------------------------------------------------------
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
import tomllib
from typing import List, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "pyodide.toml")
LANGUAGES = ("en", "ko", "ja", "zh", "es", "fr", "de")
ASSETS = posixpath.join("assets", "fastkit-generator")
PAGE = posixpath.join("start", "web-generator", "index.html")
MOUNT = 'id="fastkit-generator"'
SCRIPT = re.compile(
    r'<script\b[^>]*\btype="module"[^>]*\bsrc="([^"]*web-generator\.mjs)"'
)


def page_path(site: str, lang: str) -> str:
    parts = [site] + ([] if lang == "en" else [lang]) + PAGE.split("/")
    return os.path.join(*parts)


def manifests(site: str) -> List[str]:
    found = []
    for dirpath, _dirnames, filenames in os.walk(site):
        if "manifest.json" in filenames and "fastkit-generator" in dirpath.replace(
            os.sep, "/"
        ):
            found.append(os.path.relpath(os.path.join(dirpath, "manifest.json"), site))
    return sorted(found)


def check_assets(site: str, languages: Sequence[str], config_path: str) -> List[str]:
    problems: List[str] = []
    found = manifests(site)
    expected = os.path.join(*ASSETS.split("/"), "manifest.json")
    if found != [expected]:
        problems.append(
            f"expected one asset directory at {ASSETS}/, found manifests: {found or 'none'}"
        )
    assets = os.path.join(site, *ASSETS.split("/"))
    manifest_path = os.path.join(assets, "manifest.json")
    if not os.path.isfile(manifest_path):
        return problems
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    with open(config_path, "rb") as handle:
        config = tomllib.load(handle)

    if manifest.get("schema") != 1:
        problems.append(f"manifest schema is {manifest.get('schema')!r}, expected 1")
    if manifest.get("pyodide_version") != config["version"]:
        problems.append(
            f"manifest names Pyodide {manifest.get('pyodide_version')}, pyodide.toml {config['version']}"
        )
    wheel = str(manifest.get("wheel", ""))
    wheel_path = os.path.join(assets, wheel)
    if not wheel or "/" in wheel or not os.path.isfile(wheel_path):
        problems.append(f"the wheel named in the manifest is missing: {wheel!r}")
    else:
        with open(wheel_path, "rb") as handle:
            if hashlib.sha256(handle.read()).hexdigest() != manifest.get(
                "wheel_sha256"
            ):
                problems.append(f"{wheel} does not match wheel_sha256 in the manifest")

    required = ["NOTICE.txt"] + [f"model-{lang}.json" for lang in languages]
    required += [posixpath.join("pyodide", name) for name in config["core_files"]]
    lock_path = os.path.join(assets, "pyodide", "pyodide-lock.json")
    if os.path.isfile(lock_path):
        with open(lock_path, encoding="utf-8") as handle:
            packages = json.load(handle).get("packages", {})
        pending = [str(p).lower() for p in manifest.get("packages", [])]
        seen: set[str] = set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            entry = packages.get(key)
            if not entry:
                problems.append(
                    f"package {key!r} from the manifest is not in pyodide-lock.json"
                )
                continue
            required.append(posixpath.join("pyodide", entry["file_name"]))
            pending.extend(str(d).lower() for d in entry.get("depends", []))
    for rel in required:
        if not os.path.isfile(os.path.join(assets, *rel.split("/"))):
            problems.append(f"missing asset: {ASSETS}/{rel}")
    return problems


def check_pages(site: str, languages: Sequence[str]) -> List[str]:
    problems: List[str] = []
    for lang in languages:
        path = page_path(site, lang)
        rel = os.path.relpath(path, site)
        if not os.path.isfile(path):
            problems.append(f"{lang}: page missing: {rel}")
            continue
        with open(path, encoding="utf-8") as handle:
            html = handle.read()
        if MOUNT not in html:
            problems.append(f"{lang}: {rel} has no {MOUNT} element")
        match = SCRIPT.search(html)
        if not match:
            problems.append(f"{lang}: {rel} has no module script for web-generator.mjs")
            continue
        src = match.group(1)
        if "://" in src or src.startswith("/"):
            problems.append(
                f"{lang}: {rel} loads the script from {src!r}, expected a relative path"
            )
            continue
        target = os.path.normpath(os.path.join(os.path.dirname(path), *src.split("/")))
        if not os.path.isfile(target):
            problems.append(f"{lang}: {rel} loads {src}, which is not in the site")
    return problems


def check_site(
    site: str, languages: Sequence[str] = LANGUAGES, config_path: str = DEFAULT_CONFIG
) -> List[str]:
    if not os.path.isdir(site):
        return [f"{site} is not a directory"]
    return check_assets(site, languages, config_path) + check_pages(site, languages)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check the web generator page in a built docs site."
    )
    parser.add_argument("site", help="mkdocs build output directory")
    parser.add_argument(
        "--languages",
        default=",".join(LANGUAGES),
        help="comma-separated locales to check (default: all seven)",
    )
    args = parser.parse_args(argv)
    languages = [lang.strip() for lang in args.languages.split(",") if lang.strip()]
    problems = check_site(args.site, languages)
    for problem in problems:
        print(f"check_site: {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"check_site: web generator page and assets ok ({', '.join(languages)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
