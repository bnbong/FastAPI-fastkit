#!/usr/bin/env python3
# --------------------------------------------------------------------------
# Build the files the web generator page loads (docs/en/assets/fastkit-generator)
#
# Run with an interpreter in which the fastkit wheel given by --wheel is
# installed: the form models are computed by that installed package.
#
#   python -m pip wheel --no-deps -w dist .
#   python -m pip install dist/fastapi_fastkit-*.whl
#   python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
#       --out docs/en/assets/fastkit-generator
#
# Stdlib only. Every download is checked: the Pyodide npm tarball against the
# pinned integrity in pyodide.toml, the package wheels against the sha256 in
# the tarball's pyodide-lock.json.
# --------------------------------------------------------------------------
from __future__ import annotations

import argparse
import base64
import glob
import hashlib
import io
import json
import os
import posixpath
import re
import shutil
import sys
import tarfile
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "pyodide.toml")
DEFAULT_CACHE = os.path.join(".cache", "web-generator")
MANIFEST_SCHEMA = 1
PYODIDE_DIR = "pyodide"
TARBALL_PREFIX = "package/"
FASTKIT_SOURCE = "https://github.com/bnbong/FastAPI-fastkit"
CPYTHON_SOURCE = "https://github.com/python/cpython"
WHEEL_NAME = re.compile(
    r"^fastapi_fastkit-(?P<version>[^-]+)(-\d[^-]*)?-py3-none-any\.whl$", re.I
)

Fetch = Callable[[str], bytes]


class BuildError(Exception):
    """A problem that stops the build; the message is printed as one line."""


@dataclass(frozen=True)
class PyodideConfig:
    version: str
    tarball: str
    integrity: str
    wheel_base: str
    packages: List[str]
    core_files: List[str]
    license: str
    source: str
    notices: Dict[str, Dict[str, str]] = field(default_factory=dict)


def load_config(path: str = DEFAULT_CONFIG) -> PyodideConfig:
    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    try:
        config = PyodideConfig(
            version=str(data["version"]),
            tarball=str(data["tarball"]),
            integrity=str(data["integrity"]),
            wheel_base=str(data["wheel_base"]),
            packages=[str(p) for p in data["packages"]],
            core_files=[str(f) for f in data["core_files"]],
            license=str(data["license"]),
            source=str(data["source"]),
            notices={str(k): dict(v) for k, v in data.get("notices", {}).items()},
        )
    except (KeyError, TypeError, AttributeError) as exc:
        raise BuildError(f"{path}: missing or invalid key {exc}") from exc
    for name in config.core_files:
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise BuildError(f"{path}: core file {name!r} must be a plain file name")
    if not config.wheel_base.endswith("/"):
        raise BuildError(f"{path}: wheel_base must end with '/'")
    return config


# ---------------------------------------------------------------- integrity


def check_integrity(data: bytes, integrity: str, what: str) -> None:
    """Check ``data`` against an npm/SRI integrity string (``sha512-<base64>``)."""
    algorithm, sep, expected = integrity.partition("-")
    if not sep or algorithm not in ("sha256", "sha384", "sha512"):
        raise BuildError(f"unsupported integrity value for {what}: {integrity!r}")
    actual = base64.b64encode(hashlib.new(algorithm, data).digest()).decode("ascii")
    if actual != expected:
        raise BuildError(f"{what} does not match its pinned {algorithm} integrity")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_sha256(data: bytes, expected: str, what: str) -> None:
    if sha256_hex(data) != expected.lower():
        raise BuildError(f"{what} does not match the sha256 in pyodide-lock.json")


def sha256_checker(expected: str, what: str) -> Callable[[bytes], None]:
    def check(data: bytes) -> None:
        check_sha256(data, expected, what)

    return check


# ---------------------------------------------------------------- downloads


def https_host(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise BuildError(f"refusing a non-https URL: {url}")
    return parts.hostname


def fetch_url(url: str) -> bytes:
    https_host(url)
    request = urllib.request.Request(
        url, headers={"User-Agent": "fastkit-build-assets"}
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data: bytes = response.read()
            return data
    except (urllib.error.URLError, OSError) as exc:
        raise BuildError(f"download failed: {url}: {exc}") from exc


def fetch_checked(
    url: str, allowed_host: str, fetch: Fetch, check: Callable[[bytes], None]
) -> bytes:
    """Download ``url`` only from ``allowed_host`` and run ``check`` on it."""
    host = https_host(url)
    if host != allowed_host:
        raise BuildError(
            f"refusing to download from {host} (expected {allowed_host}): {url}"
        )
    data = fetch(url)
    check(data)
    return data


def cached_or_fetch(
    cache_path: Optional[str],
    url: str,
    allowed_host: str,
    fetch: Fetch,
    check: Callable[[bytes], None],
) -> bytes:
    """Return the cached file when it passes ``check``, else download it."""
    if cache_path and os.path.isfile(cache_path):
        with open(cache_path, "rb") as handle:
            data = handle.read()
        try:
            check(data)
            return data
        except BuildError:
            pass  # stale or damaged cache entry: download again
    data = fetch_checked(url, allowed_host, fetch, check)
    if cache_path:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        tmp = cache_path + ".part"
        with open(tmp, "wb") as handle:
            handle.write(data)
        os.replace(tmp, cache_path)
    return data


# ---------------------------------------------------------------- tarball


def safe_member_name(name: str) -> bool:
    if not name or "\\" in name or "\x00" in name:
        return False
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return False
    return ".." not in name.split("/")


def extract_core(tar_bytes: bytes, core_files: Sequence[str], dest: str) -> List[str]:
    """
    Copy ``package/<name>`` for each core file out of the npm tarball.

    The whole archive is refused when any member has an unsafe path or is a
    link; nothing but the listed regular files is written.
    """
    wanted = {TARBALL_PREFIX + name: name for name in core_files}
    found: Dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as archive:
            for member in archive.getmembers():
                if not safe_member_name(member.name):
                    raise BuildError(
                        f"unsafe path in the Pyodide tarball: {member.name!r}"
                    )
                if member.issym() or member.islnk():
                    raise BuildError(f"link in the Pyodide tarball: {member.name!r}")
                if member.name not in wanted:
                    continue
                if not member.isfile():
                    raise BuildError(
                        f"not a regular file in the Pyodide tarball: {member.name!r}"
                    )
                handle = archive.extractfile(member)
                assert handle is not None  # regular file
                found[wanted[member.name]] = handle.read()
    except tarfile.TarError as exc:
        raise BuildError(f"the Pyodide tarball cannot be read: {exc}") from exc
    missing = [name for name in core_files if name not in found]
    if missing:
        raise BuildError(f"missing in the Pyodide tarball: {', '.join(missing)}")
    os.makedirs(dest, exist_ok=True)
    for name in core_files:
        with open(os.path.join(dest, name), "wb") as handle:
            handle.write(found[name])
    return list(core_files)


# ---------------------------------------------------------------- lock


def resolve_packages(
    lock: Mapping[str, Any], names: Iterable[str]
) -> List[Dict[str, Any]]:
    """Lock entries for ``names`` and their ``depends``, dependencies first."""
    packages = lock.get("packages")
    if not isinstance(packages, dict):
        raise BuildError("pyodide-lock.json has no packages table")
    ordered: List[Dict[str, Any]] = []
    seen: set[str] = set()

    def visit(name: str, chain: tuple[str, ...]) -> None:
        key = name.lower()
        if key in seen:
            return
        if key in chain:
            raise BuildError(
                f"dependency cycle in pyodide-lock.json: {' -> '.join(chain + (key,))}"
            )
        entry = packages.get(key)
        if not isinstance(entry, dict):
            raise BuildError(f"package {name!r} is not in pyodide-lock.json")
        for dep in entry.get("depends", []):
            visit(str(dep), chain + (key,))
        seen.add(key)
        ordered.append({"key": key, **entry})

    for name in names:
        visit(name, ())
    return ordered


def wheel_url(wheel_base: str, file_name: str) -> str:
    if not file_name or "/" in file_name or "\\" in file_name or ":" in file_name:
        raise BuildError(f"unexpected file name in pyodide-lock.json: {file_name!r}")
    if file_name in (".", ".."):
        raise BuildError(f"unexpected file name in pyodide-lock.json: {file_name!r}")
    return wheel_base + urllib.parse.quote(file_name)


def fetch_package_wheels(
    entries: Sequence[Mapping[str, Any]],
    config: PyodideConfig,
    dest: str,
    fetch: Fetch,
    cache_dir: Optional[str],
) -> List[str]:
    host = https_host(config.wheel_base)
    written = []
    for entry in entries:
        file_name = str(entry.get("file_name", ""))
        expected = str(entry.get("sha256", ""))
        url = wheel_url(config.wheel_base, file_name)
        if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            raise BuildError(f"no sha256 for {file_name} in pyodide-lock.json")
        cache_path = os.path.join(cache_dir, file_name) if cache_dir else None
        data = cached_or_fetch(
            cache_path,
            url,
            host,
            fetch,
            sha256_checker(expected, file_name),
        )
        with open(os.path.join(dest, file_name), "wb") as handle:
            handle.write(data)
        written.append(file_name)
    return written


# ---------------------------------------------------------------- fastkit wheel


def resolve_wheel_arg(pattern: str) -> str:
    """``--wheel`` may be a glob (CI passes ``dist/fastapi_fastkit-*.whl``)."""
    matches = sorted(glob.glob(pattern)) if glob.has_magic(pattern) else [pattern]
    matches = [m for m in matches if os.path.isfile(m)]
    if len(matches) != 1:
        found = ", ".join(matches) if matches else "nothing"
        raise BuildError(
            f"--wheel must name exactly one wheel file ({pattern!r} matched {found})"
        )
    return matches[0]


def wheel_version(path: str) -> str:
    match = WHEEL_NAME.match(os.path.basename(path))
    if not match:
        raise BuildError(
            f"not a fastapi_fastkit pure-Python wheel name: {os.path.basename(path)}"
        )
    return match.group("version")


def check_installed_version(wheel_path: str, installed_version: str) -> str:
    version = wheel_version(wheel_path)
    if version != installed_version:
        raise BuildError(
            f"the installed fastapi_fastkit is {installed_version} but the wheel is {version}; "
            "install the wheel into this interpreter first"
        )
    return version


# ---------------------------------------------------------------- outputs


# Written first into every output directory, so a later run may clear the
# directory even when that build failed halfway. A dot file: MkDocs leaves
# hidden files out of the site, so the marker is never published.
MARKER = ".fastkit-generator-assets"
MARKER_TEXT = "Built by scripts/web_generator/build_assets.py; rebuilt on every run.\n"
MANIFEST_KEYS = frozenset(
    {
        "schema",
        "fastkit_version",
        "commit",
        "wheel",
        "wheel_sha256",
        "pyodide_version",
        "packages",
    }
)


def is_earlier_build(out: str) -> bool:
    """A directory left by a build from before the marker: its manifest is ours."""
    path = os.path.join(out, "manifest.json")
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "rb") as handle:
            manifest = json.loads(handle.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    return (
        isinstance(manifest, dict)
        and set(manifest) == MANIFEST_KEYS
        and manifest.get("schema") == MANIFEST_SCHEMA
    )


def prepare_out_dir(out: str) -> None:
    """
    Empty ``out`` and mark it as ours, or refuse.

    Only an empty directory, one holding the marker, or an earlier build
    recognised by its manifest is cleared.
    """
    if os.path.isdir(out):
        clearable = (
            not os.listdir(out)
            or os.path.isfile(os.path.join(out, MARKER))
            or is_earlier_build(out)
        )
        if not clearable:
            raise BuildError(
                f"{out} is not empty and was not made by build_assets.py; "
                "refusing to clear it"
            )
        shutil.rmtree(out)
    elif os.path.exists(out):
        raise BuildError(f"{out} exists and is not a directory")
    os.makedirs(out)
    with open(os.path.join(out, MARKER), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(MARKER_TEXT)
    os.makedirs(os.path.join(out, PYODIDE_DIR))


def write_json(path: str, data: Any, *, indent: Optional[int] = None) -> None:
    text = json.dumps(data, ensure_ascii=False, sort_keys=False, indent=indent)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text + "\n")


def write_models(
    out: str, languages: Sequence[str], form_model: Callable[[str], Dict[str, Any]]
) -> List[str]:
    names = []
    for lang in languages:
        name = f"model-{lang}.json"
        write_json(os.path.join(out, name), form_model(lang))
        names.append(name)
    return names


def build_manifest(
    *,
    fastkit_version: str,
    commit: str,
    wheel: str,
    wheel_sha256: str,
    pyodide_version: str,
    packages: Sequence[str],
) -> Dict[str, Any]:
    return {
        "schema": MANIFEST_SCHEMA,
        "fastkit_version": fastkit_version,
        "commit": commit,
        "wheel": wheel,
        "wheel_sha256": wheel_sha256,
        "pyodide_version": pyodide_version,
        "packages": list(packages),
    }


# Plain text on purpose: MkDocs would render a NOTICE.md under docs/ as a page
# (once per locale) instead of copying the file.
def notice_text(
    config: PyodideConfig,
    lock: Mapping[str, Any],
    entries: Sequence[Mapping[str, Any]],
    fastkit_version: str,
) -> str:
    python_version = str(lock.get("info", {}).get("python", "unknown"))
    lines = [
        "Third-party software in this directory",
        "=======================================",
        "",
        "The web generator page runs these files unmodified in your browser.",
        "",
        f"- Pyodide {config.version}: {config.license}. Source: {config.source}"
        f" (files from {config.tarball}).",
        f"- CPython {python_version}, inside pyodide/pyodide.asm.wasm and"
        f" pyodide/python_stdlib.zip: PSF-2.0. Source: {CPYTHON_SOURCE}",
    ]
    for entry in entries:
        key = str(entry["key"])
        notice = config.notices.get(key)
        if not notice or "license" not in notice or "source" not in notice:
            raise BuildError(
                f"pyodide.toml has no [notices.{key}] with license and source"
            )
        lines.append(
            f"- {entry.get('name', key)} {entry.get('version', '')}"
            f" (pyodide/{entry['file_name']}): {notice['license']}. Source: {notice['source']}"
        )
    lines.append(f"- FastAPI-fastkit {fastkit_version}: MIT. Source: {FASTKIT_SOURCE}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main


@dataclass
class BuildResult:
    out: str
    files: List[str]
    manifest: Dict[str, Any]


def build(
    *,
    wheel: str,
    out: str,
    cache_dir: Optional[str],
    commit: str,
    config: PyodideConfig,
    fetch: Fetch,
    installed_version: str,
    languages: Sequence[str],
    form_model: Callable[[str], Dict[str, Any]],
) -> BuildResult:
    version = check_installed_version(wheel, installed_version)
    with open(wheel, "rb") as handle:
        wheel_bytes = handle.read()

    version_cache = os.path.join(cache_dir, config.version) if cache_dir else None
    tarball_cache = (
        os.path.join(
            version_cache,
            posixpath.basename(urllib.parse.urlsplit(config.tarball).path),
        )
        if version_cache
        else None
    )
    tar_bytes = cached_or_fetch(
        tarball_cache,
        config.tarball,
        https_host(config.tarball),
        fetch,
        lambda d: check_integrity(d, config.integrity, "the Pyodide tarball"),
    )

    prepare_out_dir(out)
    pyodide_dir = os.path.join(out, PYODIDE_DIR)
    files = [
        PYODIDE_DIR + "/" + n
        for n in extract_core(tar_bytes, config.core_files, pyodide_dir)
    ]

    lock_path = os.path.join(pyodide_dir, "pyodide-lock.json")
    if not os.path.isfile(lock_path):
        raise BuildError("pyodide-lock.json must be one of the core files")
    with open(lock_path, "rb") as handle:
        lock = json.loads(handle.read().decode("utf-8"))
    lock_version = str(lock.get("info", {}).get("version", config.version))
    if lock_version != config.version:
        raise BuildError(
            f"pyodide-lock.json is for Pyodide {lock_version}, not {config.version}"
        )
    entries = resolve_packages(lock, config.packages)
    wheels = fetch_package_wheels(entries, config, pyodide_dir, fetch, version_cache)
    files += [PYODIDE_DIR + "/" + n for n in wheels]

    wheel_name = os.path.basename(wheel)
    with open(os.path.join(out, wheel_name), "wb") as handle:
        handle.write(wheel_bytes)
    files.append(wheel_name)

    files += write_models(out, languages, form_model)
    manifest = build_manifest(
        fastkit_version=version,
        commit=commit,
        wheel=wheel_name,
        wheel_sha256=sha256_hex(wheel_bytes),
        pyodide_version=config.version,
        packages=config.packages,
    )
    with open(
        os.path.join(out, "NOTICE.txt"), "w", encoding="utf-8", newline="\n"
    ) as handle:
        handle.write(notice_text(config, lock, entries, version))
    files.append("NOTICE.txt")
    write_json(os.path.join(out, "manifest.json"), manifest, indent=2)
    files.append("manifest.json")
    return BuildResult(out=out, files=files, manifest=manifest)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__ or "Build the web generator assets."
    )
    parser.add_argument(
        "--wheel", required=True, help="the fastapi_fastkit wheel (a glob is allowed)"
    )
    parser.add_argument(
        "--out",
        required=True,
        help="output directory, e.g. docs/en/assets/fastkit-generator",
    )
    parser.add_argument(
        "--cache",
        default=DEFAULT_CACHE,
        help=f"download cache (default: {DEFAULT_CACHE})",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="do not read or write the download cache",
    )
    parser.add_argument(
        "--commit", default="local", help="commit shown on the page (default: local)"
    )
    parser.add_argument("--config", default=DEFAULT_CONFIG, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        import fastapi_fastkit
        from fastapi_fastkit.catalog import LANGUAGES
        from fastapi_fastkit.generation.browser import form_model

        config = load_config(args.config)
        result = build(
            wheel=resolve_wheel_arg(args.wheel),
            out=args.out,
            cache_dir=None if args.no_cache else args.cache,
            commit=args.commit,
            config=config,
            fetch=fetch_url,
            installed_version=fastapi_fastkit.__version__,
            languages=LANGUAGES,
            form_model=form_model,
        )
    except BuildError as exc:
        print(f"build_assets: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:
        print(
            f"build_assets: fastapi_fastkit is not installed in this interpreter ({exc})",
            file=sys.stderr,
        )
        return 1
    print(f"build_assets: wrote {len(result.files)} files to {result.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
