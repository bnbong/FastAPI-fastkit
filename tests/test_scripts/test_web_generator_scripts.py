# --------------------------------------------------------------------------
# Offline tests of the web generator build and comparison scripts.
#
# scripts/web_generator/ is not a package: each script is loaded from its
# file. Nothing here touches the network, Node or Pyodide; downloads go
# through fake fetch functions and the tarball, lock and zips are built here.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import base64
import hashlib
import importlib.util
import io
import json
import os
import stat
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "web_generator"


def _load(name: str) -> ModuleType:
    module_name = f"web_generator_{name}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


build_assets = _load("build_assets")
compare = _load("compare")
compare_with_cli = _load("compare_with_cli")
check_site = _load("check_site")

# Two well-formed SECRET_KEY values (43 base64url characters) standing in
# for the key the web page and the CLI each generate.
FAKE_KEY_A = "A" * 40 + "_-9"
FAKE_KEY_B = "b" * 43
CORE = [
    "pyodide.mjs",
    "pyodide.asm.mjs",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
]


# ---------------------------------------------------------------- helpers


def _sri(data: bytes, algorithm: str = "sha512") -> str:
    return (
        f"{algorithm}-"
        + base64.b64encode(hashlib.new(algorithm, data).digest()).decode()
    )


def _tarball(
    files: Dict[str, bytes],
    *,
    links: Iterable[Tuple[str, str]] = (),
    dirs: Iterable[str] = (),
) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        for name, target in links:
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            archive.addfile(info)
        for name in dirs:
            info = tarfile.TarInfo(name)
            info.type = tarfile.DIRTYPE
            archive.addfile(info)
    return buffer.getvalue()


JINJA = b"jinja2 wheel bytes"
MARKUPSAFE = b"markupsafe wheel bytes"


def _lock(**overrides: Any) -> Dict[str, Any]:
    lock: Dict[str, Any] = {
        "info": {"python": "3.14.2"},
        "packages": {
            "jinja2": {
                "name": "Jinja2",
                "version": "3.1.6",
                "file_name": "jinja2-3.1.6-py3-none-any.whl",
                "sha256": hashlib.sha256(JINJA).hexdigest(),
                "depends": ["markupsafe"],
            },
            "markupsafe": {
                "name": "MarkupSafe",
                "version": "3.0.3",
                "file_name": "markupsafe-3.0.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
                "sha256": hashlib.sha256(MARKUPSAFE).hexdigest(),
                "depends": [],
            },
        },
    }
    lock.update(overrides)
    return lock


def _pyodide_tarball(lock: Optional[Dict[str, Any]] = None) -> bytes:
    files = {f"package/{name}": f"core {name}".encode() for name in CORE}
    files["package/pyodide-lock.json"] = json.dumps(lock or _lock()).encode()
    files["package/README.md"] = b"not copied"
    return _tarball(files)


def _config(tar_bytes: bytes, **overrides: Any) -> Any:
    values: Dict[str, Any] = dict(
        version="314.0.8",
        tarball="https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz",
        integrity=_sri(tar_bytes),
        wheel_base="https://cdn.jsdelivr.net/pyodide/v314.0.8/full/",
        packages=["jinja2"],
        core_files=list(CORE),
        license="MPL-2.0",
        source="https://github.com/pyodide/pyodide",
        notices={
            "jinja2": {
                "license": "BSD-3-Clause",
                "source": "https://github.com/pallets/jinja",
            },
            "markupsafe": {
                "license": "BSD-3-Clause",
                "source": "https://github.com/pallets/markupsafe",
            },
        },
    )
    values.update(overrides)
    return build_assets.PyodideConfig(**values)


class FakeFetch:
    def __init__(self, files: Dict[str, bytes]) -> None:
        self.files = files
        self.calls: List[str] = []

    def __call__(self, url: str) -> bytes:
        self.calls.append(url)
        return self.files[url]


def _fetch_for(tar_bytes: bytes) -> FakeFetch:
    base = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"
    return FakeFetch(
        {
            "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz": tar_bytes,
            base + "jinja2-3.1.6-py3-none-any.whl": JINJA,
            base
            + "markupsafe-3.0.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl": MARKUPSAFE,
        }
    )


def _zip(
    entries: Iterable[Tuple[str, bytes]],
    *,
    mode: int = 0o644,
    modes: Optional[Dict[str, int]] = None,
    compress_type: int = zipfile.ZIP_DEFLATED,
    create_system: int = 3,
    file_type: int = stat.S_IFREG,
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 3, 12, 0, 0))
            # The constructor cuts the name at a NUL and, on Windows, turns
            # each backslash into "/"; the name set afterwards is stored as is.
            info.filename = name
            info.compress_type = compress_type
            info.create_system = create_system
            info.external_attr = (file_type | (modes or {}).get(name, mode)) << 16
            archive.writestr(info, data)
    return buffer.getvalue()


class _WindowsSeparators:
    """A view of ``os`` with Windows path separators, for ``zipfile.os``."""

    sep = "\\"
    altsep = "/"

    def __init__(self, real: ModuleType) -> None:
        self._real = real

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


def _tree(files: Dict[str, bytes], modes: Optional[Dict[str, int]] = None) -> Any:
    return compare.Tree(
        files=dict(files), modes={rel: (modes or {}).get(rel, 0o644) for rel in files}
    )


# ---------------------------------------------------------------- build_assets: config


class TestConfig:
    def test_repository_config_loads(self) -> None:
        config = build_assets.load_config()
        assert config.version == "314.0.8"
        assert config.tarball.endswith(f"pyodide-{config.version}.tgz")
        assert config.wheel_base.endswith(f"/v{config.version}/full/")
        assert config.integrity.startswith("sha512-")
        assert config.packages == ["jinja2"]
        assert "pyodide-lock.json" in config.core_files
        assert set(config.notices) >= {"jinja2", "markupsafe"}

    def test_missing_key(self, tmp_path: Path) -> None:
        path = tmp_path / "pyodide.toml"
        path.write_text('version = "1"\n', encoding="utf-8")
        with pytest.raises(build_assets.BuildError, match="missing or invalid key"):
            build_assets.load_config(str(path))

    @pytest.mark.parametrize(
        "change, message",
        [
            ({"core_files": ["../evil.js"]}, "plain file name"),
            ({"wheel_base": "https://cdn.example/full"}, "must end with '/'"),
        ],
    )
    def test_invalid_values(
        self, tmp_path: Path, change: Dict[str, Any], message: str
    ) -> None:
        values: Dict[str, Any] = {
            "version": "1",
            "tarball": "https://registry.npmjs.org/x.tgz",
            "integrity": "sha512-x",
            "wheel_base": "https://cdn.example/full/",
            "packages": ["jinja2"],
            "core_files": ["pyodide.mjs"],
            "license": "MPL-2.0",
            "source": "https://example.org",
        }
        values.update(change)
        lines = [f"{key} = {json.dumps(value)}" for key, value in values.items()]
        path = tmp_path / "pyodide.toml"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with pytest.raises(build_assets.BuildError, match=message):
            build_assets.load_config(str(path))


# ---------------------------------------------------------------- build_assets: integrity


class TestIntegrity:
    def test_matching_sha512(self) -> None:
        build_assets.check_integrity(b"data", _sri(b"data"), "x")

    def test_matching_sha256(self) -> None:
        build_assets.check_integrity(b"data", _sri(b"data", "sha256"), "x")

    def test_mismatch(self) -> None:
        with pytest.raises(build_assets.BuildError, match="the tarball does not match"):
            build_assets.check_integrity(b"other", _sri(b"data"), "the tarball")

    @pytest.mark.parametrize("value", ["md5-abc", "sha512", "abc"])
    def test_unsupported(self, value: str) -> None:
        with pytest.raises(build_assets.BuildError, match="unsupported integrity"):
            build_assets.check_integrity(b"data", value, "x")

    def test_sha256_check(self) -> None:
        build_assets.check_sha256(b"x", hashlib.sha256(b"x").hexdigest().upper(), "f")
        with pytest.raises(build_assets.BuildError, match="f does not match"):
            build_assets.check_sha256(b"y", hashlib.sha256(b"x").hexdigest(), "f")


# ---------------------------------------------------------------- build_assets: tarball


class TestExtractCore:
    def test_copies_only_core_files(self, tmp_path: Path) -> None:
        written = build_assets.extract_core(_pyodide_tarball(), CORE, str(tmp_path))
        assert written == CORE
        assert sorted(os.listdir(tmp_path)) == sorted(CORE)
        assert (tmp_path / "pyodide.mjs").read_bytes() == b"core pyodide.mjs"

    @pytest.mark.parametrize(
        "name",
        [
            "package/../evil.mjs",
            "/etc/passwd",
            "../package/pyodide.mjs",
            "C:/evil",
            "package\\x",
        ],
    )
    def test_unsafe_member_path_refused(self, tmp_path: Path, name: str) -> None:
        tar = _tarball({"package/pyodide.mjs": b"x", name: b"evil"})
        with pytest.raises(build_assets.BuildError, match="unsafe path"):
            build_assets.extract_core(tar, ["pyodide.mjs"], str(tmp_path / "out"))
        assert not (tmp_path / "out").exists()

    def test_symlink_refused(self, tmp_path: Path) -> None:
        tar = _tarball({}, links=[("package/pyodide.mjs", "/etc/passwd")])
        with pytest.raises(
            build_assets.BuildError, match="link in the Pyodide tarball"
        ):
            build_assets.extract_core(tar, ["pyodide.mjs"], str(tmp_path))

    def test_link_elsewhere_refused(self, tmp_path: Path) -> None:
        tar = _tarball(
            {"package/pyodide.mjs": b"x"}, links=[("package/other", "pyodide.mjs")]
        )
        with pytest.raises(build_assets.BuildError, match="link"):
            build_assets.extract_core(tar, ["pyodide.mjs"], str(tmp_path))

    def test_directory_named_like_core_file(self, tmp_path: Path) -> None:
        tar = _tarball({}, dirs=["package/pyodide.mjs"])
        with pytest.raises(build_assets.BuildError, match="not a regular file"):
            build_assets.extract_core(tar, ["pyodide.mjs"], str(tmp_path))

    def test_missing_core_file(self, tmp_path: Path) -> None:
        tar = _tarball({"package/pyodide.mjs": b"x"})
        with pytest.raises(
            build_assets.BuildError,
            match="missing in the Pyodide tarball: python_stdlib.zip",
        ):
            build_assets.extract_core(
                tar, ["pyodide.mjs", "python_stdlib.zip"], str(tmp_path)
            )

    def test_not_a_tarball(self, tmp_path: Path) -> None:
        with pytest.raises(build_assets.BuildError, match="cannot be read"):
            build_assets.extract_core(b"not a tarball", CORE, str(tmp_path))


# ---------------------------------------------------------------- build_assets: lock


class TestResolvePackages:
    def test_dependencies_first(self) -> None:
        entries = build_assets.resolve_packages(_lock(), ["jinja2"])
        assert [e["key"] for e in entries] == ["markupsafe", "jinja2"]
        assert entries[1]["file_name"] == "jinja2-3.1.6-py3-none-any.whl"

    def test_names_are_case_insensitive_and_deduplicated(self) -> None:
        entries = build_assets.resolve_packages(_lock(), ["Jinja2", "markupsafe"])
        assert [e["key"] for e in entries] == ["markupsafe", "jinja2"]

    def test_unknown_package(self) -> None:
        with pytest.raises(
            build_assets.BuildError, match="'rich' is not in pyodide-lock.json"
        ):
            build_assets.resolve_packages(_lock(), ["rich"])

    def test_unknown_dependency(self) -> None:
        lock = _lock()
        lock["packages"]["jinja2"]["depends"] = ["nothere"]
        with pytest.raises(build_assets.BuildError, match="nothere"):
            build_assets.resolve_packages(lock, ["jinja2"])

    def test_cycle(self) -> None:
        lock = _lock()
        lock["packages"]["markupsafe"]["depends"] = ["jinja2"]
        with pytest.raises(build_assets.BuildError, match="cycle"):
            build_assets.resolve_packages(lock, ["jinja2"])

    def test_no_packages_table(self) -> None:
        with pytest.raises(build_assets.BuildError, match="no packages table"):
            build_assets.resolve_packages({"info": {}}, ["jinja2"])


# ---------------------------------------------------------------- build_assets: downloads


class TestDownloads:
    BASE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"

    def test_other_host_refused(self) -> None:
        fetch = FakeFetch({})
        with pytest.raises(
            build_assets.BuildError, match="refusing to download from evil.example"
        ):
            build_assets.fetch_checked(
                "https://evil.example/x.whl", "cdn.jsdelivr.net", fetch, lambda d: None
            )
        assert fetch.calls == []

    @pytest.mark.parametrize(
        "url", ["http://cdn.jsdelivr.net/x.whl", "file:///etc/passwd", "https:///x"]
    )
    def test_non_https_refused(self, url: str) -> None:
        with pytest.raises(build_assets.BuildError, match="non-https"):
            build_assets.fetch_checked(
                url, "cdn.jsdelivr.net", FakeFetch({}), lambda d: None
            )

    @pytest.mark.parametrize(
        "file_name",
        ["../x.whl", "https://evil.example/x.whl", "sub/x.whl", "", "..", "a\\b.whl"],
    )
    def test_lock_file_name_cannot_change_host_or_path(self, file_name: str) -> None:
        with pytest.raises(build_assets.BuildError, match="unexpected file name"):
            build_assets.wheel_url(self.BASE, file_name)

    def test_wheel_url(self) -> None:
        assert build_assets.wheel_url(self.BASE, "a-1.whl") == self.BASE + "a-1.whl"

    def test_cache_hit_skips_download(self, tmp_path: Path) -> None:
        cached = tmp_path / "cache" / "x.whl"
        cached.parent.mkdir()
        cached.write_bytes(b"good")
        fetch = FakeFetch({})
        data = build_assets.cached_or_fetch(
            str(cached),
            self.BASE + "x.whl",
            "cdn.jsdelivr.net",
            fetch,
            lambda d: build_assets.check_sha256(
                d, hashlib.sha256(b"good").hexdigest(), "x"
            ),
        )
        assert data == b"good" and fetch.calls == []

    def test_damaged_cache_is_replaced(self, tmp_path: Path) -> None:
        cached = tmp_path / "cache" / "x.whl"
        cached.parent.mkdir()
        cached.write_bytes(b"damaged")
        fetch = FakeFetch({self.BASE + "x.whl": b"good"})
        data = build_assets.cached_or_fetch(
            str(cached),
            self.BASE + "x.whl",
            "cdn.jsdelivr.net",
            fetch,
            lambda d: build_assets.check_sha256(
                d, hashlib.sha256(b"good").hexdigest(), "x"
            ),
        )
        assert data == b"good" and len(fetch.calls) == 1
        assert cached.read_bytes() == b"good"
        assert not (tmp_path / "cache" / "x.whl.part").exists()

    def test_bad_download_is_not_cached(self, tmp_path: Path) -> None:
        cached = tmp_path / "cache" / "x.whl"
        fetch = FakeFetch({self.BASE + "x.whl": b"tampered"})
        with pytest.raises(build_assets.BuildError, match="does not match"):
            build_assets.cached_or_fetch(
                str(cached),
                self.BASE + "x.whl",
                "cdn.jsdelivr.net",
                fetch,
                lambda d: build_assets.check_sha256(
                    d, hashlib.sha256(b"good").hexdigest(), "x"
                ),
            )
        assert not cached.exists()

    def test_package_wheel_sha_mismatch(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball()
        fetch = _fetch_for(tar)
        fetch.files[self.BASE + "jinja2-3.1.6-py3-none-any.whl"] = b"tampered"
        entries = build_assets.resolve_packages(_lock(), ["jinja2"])
        with pytest.raises(
            build_assets.BuildError,
            match="jinja2-3.1.6-py3-none-any.whl does not match",
        ):
            build_assets.fetch_package_wheels(
                entries, _config(tar), str(tmp_path), fetch, None
            )

    def test_package_without_sha(self, tmp_path: Path) -> None:
        lock = _lock()
        del lock["packages"]["markupsafe"]["sha256"]
        entries = build_assets.resolve_packages(lock, ["jinja2"])
        with pytest.raises(build_assets.BuildError, match="no sha256"):
            build_assets.fetch_package_wheels(
                entries, _config(b""), str(tmp_path), FakeFetch({}), None
            )


# ---------------------------------------------------------------- build_assets: wheel and output


class TestWheelAndOutput:
    def test_resolve_wheel_glob(self, tmp_path: Path) -> None:
        wheel = tmp_path / "fastapi_fastkit-2.0.0-py3-none-any.whl"
        wheel.write_bytes(b"w")
        assert build_assets.resolve_wheel_arg(
            str(tmp_path / "fastapi_fastkit-*.whl")
        ) == str(wheel)
        assert build_assets.resolve_wheel_arg(str(wheel)) == str(wheel)

    def test_resolve_wheel_none_or_several(self, tmp_path: Path) -> None:
        with pytest.raises(build_assets.BuildError, match="matched nothing"):
            build_assets.resolve_wheel_arg(str(tmp_path / "fastapi_fastkit-*.whl"))
        with pytest.raises(build_assets.BuildError, match="matched nothing"):
            build_assets.resolve_wheel_arg(str(tmp_path / "missing.whl"))
        for version in ("1.0.0", "2.0.0"):
            (tmp_path / f"fastapi_fastkit-{version}-py3-none-any.whl").write_bytes(b"w")
        with pytest.raises(build_assets.BuildError, match="exactly one"):
            build_assets.resolve_wheel_arg(str(tmp_path / "fastapi_fastkit-*.whl"))

    def test_wheel_version(self) -> None:
        assert (
            build_assets.wheel_version("dist/fastapi_fastkit-2.0.0-py3-none-any.whl")
            == "2.0.0"
        )
        assert (
            build_assets.wheel_version("FastAPI_fastkit-2.0.0rc1-py3-none-any.whl")
            == "2.0.0rc1"
        )
        with pytest.raises(build_assets.BuildError, match="not a fastapi_fastkit"):
            build_assets.wheel_version("fastapi_fastkit-2.0.0.tar.gz")

    def test_version_mismatch(self) -> None:
        build_assets.check_installed_version(
            "fastapi_fastkit-2.0.0-py3-none-any.whl", "2.0.0"
        )
        with pytest.raises(
            build_assets.BuildError,
            match="installed fastapi_fastkit is 1.9.0 but the wheel is 2.0.0",
        ):
            build_assets.check_installed_version(
                "fastapi_fastkit-2.0.0-py3-none-any.whl", "1.9.0"
            )

    def test_out_dir_with_other_files_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "keep.txt").write_text("x", encoding="utf-8")
        with pytest.raises(build_assets.BuildError, match="refusing to clear"):
            build_assets.prepare_out_dir(str(tmp_path))
        assert (tmp_path / "keep.txt").exists()

    def test_out_dir_that_is_a_file(self, tmp_path: Path) -> None:
        target = tmp_path / "out"
        target.write_text("x", encoding="utf-8")
        with pytest.raises(build_assets.BuildError, match="not a directory"):
            build_assets.prepare_out_dir(str(target))

    def test_empty_dir_is_marked(self, tmp_path: Path) -> None:
        build_assets.prepare_out_dir(str(tmp_path))
        assert sorted(os.listdir(tmp_path)) == [build_assets.MARKER, "pyodide"]
        assert (tmp_path / build_assets.MARKER).read_text(encoding="utf-8") == (
            build_assets.MARKER_TEXT
        )

    def test_marked_dir_is_cleared_after_a_failed_build(self, tmp_path: Path) -> None:
        out = tmp_path / "out"
        build_assets.prepare_out_dir(str(out))
        (out / "pyodide" / "pyodide.mjs").write_bytes(b"half-written")
        # No manifest.json: the build stopped before writing it.
        build_assets.prepare_out_dir(str(out))
        assert sorted(os.listdir(out)) == [build_assets.MARKER, "pyodide"]
        assert os.listdir(out / "pyodide") == []

    def test_earlier_unmarked_build_is_replaced(self, tmp_path: Path) -> None:
        out = tmp_path / "out"
        out.mkdir()
        manifest = build_assets.build_manifest(
            fastkit_version="2.0.0",
            commit="local",
            wheel="fastapi_fastkit-2.0.0-py3-none-any.whl",
            wheel_sha256="0" * 64,
            pyodide_version="314.0.8",
            packages=["jinja2"],
        )
        (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (out / "fastapi_fastkit-1.0.0-py3-none-any.whl").write_bytes(b"old")
        build_assets.prepare_out_dir(str(out))
        assert sorted(os.listdir(out)) == [build_assets.MARKER, "pyodide"]

    @pytest.mark.parametrize(
        "manifest",
        [
            "{}",
            '{"schema": 1}',
            "[1]",
            "not json",
            json.dumps(
                {
                    "schema": 2,
                    "fastkit_version": "x",
                    "commit": "x",
                    "wheel": "x",
                    "wheel_sha256": "x",
                    "pyodide_version": "x",
                    "packages": [],
                }
            ),
        ],
    )
    def test_foreign_manifest_is_not_enough(
        self, tmp_path: Path, manifest: str
    ) -> None:
        (tmp_path / "manifest.json").write_text(manifest, encoding="utf-8")
        (tmp_path / "keep.txt").write_text("x", encoding="utf-8")
        with pytest.raises(build_assets.BuildError, match="refusing to clear"):
            build_assets.prepare_out_dir(str(tmp_path))
        assert (tmp_path / "keep.txt").exists()

    def test_marker_must_be_a_file(self, tmp_path: Path) -> None:
        (tmp_path / build_assets.MARKER).mkdir()
        with pytest.raises(build_assets.BuildError, match="refusing to clear"):
            build_assets.prepare_out_dir(str(tmp_path))


class TestBuild:
    def _build(self, tmp_path: Path, **overrides: Any) -> Any:
        tar = overrides.pop("tar", None) or _pyodide_tarball()
        wheel = tmp_path / "dist" / "fastapi_fastkit-2.0.0-py3-none-any.whl"
        wheel.parent.mkdir(exist_ok=True)
        wheel.write_bytes(b"fastkit wheel")
        kwargs: Dict[str, Any] = dict(
            wheel=str(wheel),
            out=str(tmp_path / "out"),
            cache_dir=str(tmp_path / "cache"),
            commit="abc123",
            config=_config(tar),
            fetch=_fetch_for(tar),
            installed_version="2.0.0",
            languages=["en", "ko"],
            form_model=lambda lang: {
                "schema": 1,
                "lang": lang,
                "label": "레벨" if lang == "ko" else "Level",
            },
        )
        kwargs.update(overrides)
        return build_assets.build(**kwargs)

    def test_writes_every_asset(self, tmp_path: Path) -> None:
        result = self._build(tmp_path)
        out = tmp_path / "out"
        expected = sorted(
            [f"pyodide/{n}" for n in CORE]
            + [
                "pyodide/jinja2-3.1.6-py3-none-any.whl",
                "pyodide/markupsafe-3.0.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
                "fastapi_fastkit-2.0.0-py3-none-any.whl",
                "model-en.json",
                "model-ko.json",
                "NOTICE.txt",
                "manifest.json",
            ]
        )
        assert sorted(result.files) == expected
        on_disk = sorted(
            os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/")
            for d, _, fs in os.walk(out)
            for f in fs
        )
        assert on_disk == sorted(expected + [build_assets.MARKER])

        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        assert manifest == {
            "schema": 1,
            "fastkit_version": "2.0.0",
            "commit": "abc123",
            "wheel": "fastapi_fastkit-2.0.0-py3-none-any.whl",
            "wheel_sha256": hashlib.sha256(b"fastkit wheel").hexdigest(),
            "pyodide_version": "314.0.8",
            "packages": ["jinja2"],
        }
        model = (out / "model-ko.json").read_bytes()
        assert "레벨".encode() in model  # ensure_ascii=False
        assert json.loads(model) == {"schema": 1, "lang": "ko", "label": "레벨"}
        notice = (out / "NOTICE.txt").read_text(encoding="utf-8")
        for text in (
            "Pyodide 314.0.8: MPL-2.0",
            "CPython 3.14.2",
            "Jinja2 3.1.6",
            "MarkupSafe 3.0.3",
            "BSD-3-Clause",
            "FastAPI-fastkit 2.0.0: MIT",
        ):
            assert text in notice

    def test_second_build_uses_the_cache(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball()
        first = _fetch_for(tar)
        self._build(tmp_path, tar=tar, fetch=first)
        assert len(first.calls) == 3
        second = FakeFetch({})
        self._build(tmp_path, tar=tar, fetch=second)
        assert second.calls == []

    def test_tampered_tarball(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball()
        fetch = _fetch_for(tar)
        fetch.files["https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz"] = (
            b"tampered"
        )
        with pytest.raises(
            build_assets.BuildError, match="Pyodide tarball does not match"
        ):
            self._build(tmp_path, tar=tar, fetch=fetch)
        assert not (tmp_path / "out").exists()

    def test_version_mismatch_stops_before_downloading(self, tmp_path: Path) -> None:
        fetch = FakeFetch({})
        with pytest.raises(build_assets.BuildError, match="installed fastapi_fastkit"):
            self._build(tmp_path, fetch=fetch, installed_version="1.0.0")
        assert fetch.calls == []

    def test_lock_for_another_version(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball(_lock(info={"python": "3.14.2", "version": "0.1.0"}))
        with pytest.raises(build_assets.BuildError, match="for Pyodide 0.1.0"):
            self._build(tmp_path, tar=tar)

    def test_lock_must_be_a_core_file(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball()
        config = _config(tar, core_files=["pyodide.mjs"])
        with pytest.raises(
            build_assets.BuildError,
            match="pyodide-lock.json must be one of the core files",
        ):
            self._build(tmp_path, tar=tar, config=config)

    def test_package_without_notice(self, tmp_path: Path) -> None:
        tar = _pyodide_tarball()
        config = _config(
            tar, notices={"jinja2": {"license": "BSD-3-Clause", "source": "x"}}
        )
        with pytest.raises(build_assets.BuildError, match=r"\[notices.markupsafe\]"):
            self._build(tmp_path, tar=tar, config=config)

    def test_without_cache(self, tmp_path: Path) -> None:
        self._build(tmp_path, cache_dir=None)
        assert not (tmp_path / "cache").exists()

    def test_parse_args_defaults(self) -> None:
        args = build_assets.parse_args(["--wheel", "w.whl", "--out", "o"])
        assert args.cache == os.path.join(".cache", "web-generator")
        assert args.commit == "local" and not args.no_cache


# ---------------------------------------------------------------- compare: secrets


class TestMaskSecrets:
    def test_masks_valid_values(self) -> None:
        # fastkit writes the key right after "=", also after "export" and spaces.
        data = f"APP=1\nSECRET_KEY={FAKE_KEY_A}\n  export SECRET_KEY ={FAKE_KEY_B}\n# SECRET_KEY=x\n".encode()
        masked, problems = compare.mask_secrets(data, "web")
        assert problems == []
        assert (
            masked
            == b"APP=1\nSECRET_KEY=<masked>\n  export SECRET_KEY =<masked>\n# SECRET_KEY=x\n"
        )

    @pytest.mark.parametrize(
        "value", ["short", FAKE_KEY_A + "x", "A" * 42 + "+", "change-me", ""]
    )
    def test_wrong_shape(self, value: str) -> None:
        _, problems = compare.mask_secrets(f"SECRET_KEY={value}\n".encode(), "CLI")
        assert problems == [
            f"CLI .env: SECRET_KEY value is not 43 base64url characters (length {len(value)})"
        ]

    def test_not_utf8(self) -> None:
        data, problems = compare.mask_secrets(b"\xff\xfe", "web")
        assert data == b"\xff\xfe" and problems == ["web .env is not UTF-8"]


# ---------------------------------------------------------------- compare: trees


class TestCompareTrees:
    def test_equal(self) -> None:
        files = {"main.py": b"x\n", "scripts/run.sh": b"#!/bin/sh\n"}
        modes = {"scripts/run.sh": 0o755}
        assert compare.compare_trees(_tree(files, modes), _tree(files, modes)) == []

    def test_env_secrets_are_masked(self) -> None:
        web = _tree({".env": f"SECRET_KEY={FAKE_KEY_A}\nDEBUG=1\n".encode()})
        cli = _tree({".env": f"SECRET_KEY={FAKE_KEY_B}\nDEBUG=1\n".encode()})
        assert compare.compare_trees(web, cli) == []

    def test_env_with_bad_secret(self) -> None:
        web = _tree({".env": b"SECRET_KEY=placeholder\n"})
        cli = _tree({".env": f"SECRET_KEY={FAKE_KEY_B}\n".encode()})
        out = compare.compare_trees(web, cli)
        assert out == [
            ".env: web .env: SECRET_KEY value is not 43 base64url characters (length 11)"
        ]

    def test_env_other_line_differs(self) -> None:
        web = _tree({".env": f"SECRET_KEY={FAKE_KEY_A}\nDEBUG=1\n".encode()})
        cli = _tree({".env": f"SECRET_KEY={FAKE_KEY_B}\nDEBUG=0\n".encode()})
        out = compare.compare_trees(web, cli)
        assert out[0] == ".env: content differs"
        assert "  -DEBUG=0" in out and "  +DEBUG=1" in out
        assert not any(FAKE_KEY_A in line or FAKE_KEY_B in line for line in out)

    @pytest.mark.parametrize("rel", [".env.example", "deploy/.env", "src/.env"])
    def test_secret_outside_root_env_is_not_masked(self, rel: str) -> None:
        web = _tree({rel: f"SECRET_KEY={FAKE_KEY_A}\n".encode()})
        cli = _tree({rel: f"SECRET_KEY={FAKE_KEY_B}\n".encode()})
        assert compare.compare_trees(web, cli)[0] == f"{rel}: content differs"

    def test_is_env_file(self) -> None:
        assert compare.is_env_file(".env")
        assert not compare.is_env_file("sub/.env")
        assert not compare.is_env_file(".env.example")

    def test_missing_and_extra_files(self) -> None:
        web = _tree({"a.py": b"", "web_only.py": b""})
        cli = _tree({"a.py": b"", "cli_only.py": b""})
        assert compare.compare_trees(web, cli) == [
            "cli_only.py: only in the CLI project",
            "web_only.py: only in the web zip",
        ]

    def test_mode_differs(self) -> None:
        files = {"scripts/run.sh": b"#!/bin/sh\n"}
        out = compare.compare_trees(
            _tree(files, {"scripts/run.sh": 0o644}),
            _tree(files, {"scripts/run.sh": 0o755}),
        )
        assert out == [
            "scripts/run.sh: mode 644 in the web zip, 755 in the CLI project"
        ]

    def test_diff_is_limited(self) -> None:
        web = _tree({"big.txt": "".join(f"web {i}\n" for i in range(100)).encode()})
        cli = _tree({"big.txt": "".join(f"cli {i}\n" for i in range(100)).encode()})
        out = compare.compare_trees(web, cli)
        assert out[0] == "big.txt: content differs"
        assert out[1] == "  --- cli/big.txt" and out[2] == "  +++ web/big.txt"
        assert len(out) == 1 + 40 + 1
        assert out[-1].startswith("  ... (") and out[-1].endswith(" more diff lines)")

    def test_binary_difference(self) -> None:
        out = compare.compare_trees(
            _tree({"x.bin": b"\xff\x00"}), _tree({"x.bin": b"\xff\x01\x02"})
        )
        assert out == [
            "x.bin: content differs",
            "  binary content differs (2 vs 3 bytes)",
        ]

    def test_line_ending_difference(self) -> None:
        out = compare.compare_trees(
            _tree({"a.txt": b"x\r\n"}), _tree({"a.txt": b"x\n"})
        )
        assert out == [
            "a.txt: content differs",
            "  line endings or final newline differ",
        ]


# ---------------------------------------------------------------- compare: zip hygiene


class TestZipProblems:
    def test_clean_zip(self) -> None:
        data = _zip(
            [("demo/README.md", b"r"), ("demo/scripts/run.sh", b"s")],
            modes={"demo/scripts/run.sh": 0o755},
        )
        assert compare.zip_problems(data, "demo") == []
        tree = compare.read_zip(data, "demo")
        assert tree.files == {"README.md": b"r", "scripts/run.sh": b"s"}
        assert tree.modes == {"README.md": 0o644, "scripts/run.sh": 0o755}
        assert compare.zip_root(data) == "demo"

    def test_utf8_names(self) -> None:
        data = _zip([("café_api/README.md", b"r")])
        assert compare.zip_problems(data, "café_api") == []
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            assert archive.namelist() == ["café_api/README.md"]

    def test_unsorted(self) -> None:
        data = _zip([("demo/b", b""), ("demo/a", b"")])
        assert compare.zip_problems(data, "demo") == ["entries are not sorted by name"]

    def test_duplicate(self) -> None:
        with pytest.warns(UserWarning):
            data = _zip([("demo/a", b"1"), ("demo/a", b"2")])
        assert compare.zip_problems(data, "demo") == ["demo/a: duplicate entry"]

    @pytest.mark.parametrize(
        "name, reason",
        [
            ("demo/../evil", "'..' segment in name"),
            ("/demo/evil", "absolute name"),
            ("demo\\evil", "backslash in name"),
            ("C:demo/evil", "drive letter in name"),
        ],
    )
    def test_unsafe_names(self, name: str, reason: str) -> None:
        data = _zip([(name, b"")])
        assert name.encode("ascii") in data  # stored exactly, on every OS
        problems = compare.zip_problems(data, "demo")
        assert problems == [f"{name!r}: {reason}"]

    def test_nul_in_stored_name(self) -> None:
        data = _zip([("demo/a\x00b", b"")])
        assert b"demo/a\x00b" in data
        assert compare.zip_problems(data, "demo") == ["'demo/a\\x00b': NUL in name"]

    @pytest.mark.parametrize(
        "name, reason",
        [("demo\\evil", "backslash in name"), ("demo/a\x00b", "NUL in name")],
    )
    def test_unsafe_names_under_windows_separators(
        self, name: str, reason: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # zipfile reads os.sep / os.altsep at call time; Windows has "\\"
        # and "/". Only zipfile's view of os changes, so pytest is unaffected.
        windows_os = _WindowsSeparators(os)
        monkeypatch.setattr(zipfile, "os", windows_os)
        assert zipfile.ZipInfo("demo\\evil").filename == "demo/evil"
        data = _zip([(name, b"")])
        assert name.encode("ascii") in data
        assert compare.zip_problems(data, "demo") == [f"{name!r}: {reason}"]

    def test_unsafe_name_reason_for_empty_and_nul(self) -> None:
        assert compare.unsafe_name_reason("") == "empty name"
        assert compare.unsafe_name_reason("demo/a\x00b") == "NUL in name"
        assert compare.unsafe_name_reason("demo/a") is None

    def test_outside_root_and_directories(self) -> None:
        data = _zip(
            [("demo/", b""), ("demo/sub/", b""), ("other/a", b"")],
            file_type=stat.S_IFDIR,
            mode=0o755,
        )
        problems = compare.zip_problems(data, "demo")
        assert "demo/: not under demo/" in problems
        assert "demo/: directory entry" in problems
        assert "demo/sub/: directory entry" in problems
        assert "other/a: not under demo/" in problems

    def test_stored_entries(self) -> None:
        data = _zip([("demo/a", b"x")], compress_type=zipfile.ZIP_STORED)
        assert compare.zip_problems(data, "demo") == ["demo/a: not deflated"]

    def test_wrong_system(self) -> None:
        data = _zip([("demo/a", b"x")], create_system=0)
        assert compare.zip_problems(data, "demo") == [
            "demo/a: create_system 0, expected 3"
        ]

    def test_symlink_entry(self) -> None:
        data = _zip([("demo/a", b"target")], file_type=stat.S_IFLNK, mode=0o777)
        assert compare.zip_problems(data, "demo") == [
            "demo/a: not a regular file (mode 120777)"
        ]

    def test_unexpected_mode(self) -> None:
        data = _zip([("demo/.env", b"x")], mode=0o600)
        assert compare.zip_problems(data, "demo") == [
            "demo/.env: mode 600, expected 755 or 644"
        ]

    def test_empty_and_broken(self) -> None:
        assert compare.zip_problems(_zip([]), "demo") == ["the zip is empty"]
        assert compare.zip_problems(b"nope", "demo")[0].startswith("not a zip file")

    def test_zip_root_ambiguous(self) -> None:
        assert compare.zip_root(_zip([("a/x", b""), ("b/x", b"")])) == ""


# ---------------------------------------------------------------- compare: directory side


class TestReadDir:
    def test_reads_files_recursively(self, tmp_path: Path) -> None:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "main.py").write_bytes(b"m")
        (tmp_path / "README.md").write_bytes(b"r")
        tree, problems = compare.read_dir(str(tmp_path))
        assert problems == []
        assert tree.files == {"README.md": b"r", "src/main.py": b"m"}

    @pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
    def test_modes_and_links(self, tmp_path: Path) -> None:
        script = tmp_path / "run.sh"
        script.write_bytes(b"#!/bin/sh\n")
        script.chmod(0o755)
        (tmp_path / "plain").write_bytes(b"")
        os.symlink("plain", tmp_path / "link")
        (tmp_path / "dir").mkdir()
        os.symlink("dir", tmp_path / "dirlink")
        tree, problems = compare.read_dir(str(tmp_path))
        assert tree.modes == {"plain": 0o644, "run.sh": 0o755}
        assert sorted(problems) == [
            "dirlink: not a regular file in the CLI project",
            "link: not a regular file in the CLI project",
        ]

    def test_compare_zip_with_dir(self, tmp_path: Path) -> None:
        project = tmp_path / "demo"
        project.mkdir()
        (project / ".env").write_bytes(f"SECRET_KEY={FAKE_KEY_B}\n".encode())
        (project / "main.py").write_bytes(b"print(1)\n")
        data = _zip(
            [
                ("demo/.env", f"SECRET_KEY={FAKE_KEY_A}\n".encode()),
                ("demo/main.py", b"print(1)\n"),
            ]
        )
        assert compare.compare_zip_with_dir(data, "demo", str(project)) == []
        (project / "main.py").write_bytes(b"print(2)\n")
        out = compare.compare_zip_with_dir(data, "demo", str(project))
        assert out[0] == "main.py: content differs"

    def test_compare_broken_zip_with_dir(self, tmp_path: Path) -> None:
        out = compare.compare_zip_with_dir(b"nope", "demo", str(tmp_path))
        assert len(out) == 1 and out[0].startswith("not a zip file")


# ---------------------------------------------------------------- compare_with_cli


FAKE_FASTKIT = """
import os, sys
args = sys.argv[1:]
if "--fail" in args:
    print("boom", file=sys.stderr)
    sys.exit(3)
name = args[args.index("--project-name") + 1]
os.makedirs(os.path.join(name, "scripts"))
with open(os.path.join(name, "main.py"), "wb") as f:
    f.write(b"print(1)\\n")
with open(os.path.join(name, ".env"), "wb") as f:
    f.write(b"SECRET_KEY=" + b"c" * 43 + b"\\n")
if "--stray" in args:
    open("stray.txt", "w").close()
assert os.environ["GIT_CONFIG_NOSYSTEM"] == "1"
assert os.path.getsize(os.environ["GIT_CONFIG_GLOBAL"]) == 0
assert "VIRTUAL_ENV" not in os.environ
"""


def _web_zip(root: str = "demo") -> bytes:
    return _zip(
        [
            (f"{root}/.env", f"SECRET_KEY={FAKE_KEY_A}\n".encode()),
            (f"{root}/main.py", b"print(1)\n"),
        ]
    )


class TestCompareWithCli:
    @pytest.fixture
    def fake(self, tmp_path: Path) -> List[str]:
        script = tmp_path / "fake_fastkit.py"
        script.write_text(FAKE_FASTKIT, encoding="utf-8")
        return [str(script)]

    def _env(self, tmp_path: Path) -> Dict[str, str]:
        base = dict(os.environ, VIRTUAL_ENV="/somewhere", GIT_DIR="/x")
        return compare_with_cli.cli_env(base, str(tmp_path / "work"))

    def test_cli_env(self, tmp_path: Path) -> None:
        env = self._env(tmp_path)
        work = str(tmp_path / "work")
        assert env["HOME"] == os.path.join(work, "home") and os.path.isdir(env["HOME"])
        assert os.path.getsize(env["GIT_CONFIG_GLOBAL"]) == 0
        assert env["GIT_CONFIG_NOSYSTEM"] == "1" and env["NO_COLOR"] == "1"
        assert env["GIT_CEILING_DIRECTORIES"] == work
        assert "VIRTUAL_ENV" not in env and "GIT_DIR" not in env

    def test_cli_env_drops_identity_and_python_paths(self, tmp_path: Path) -> None:
        dropped = {
            "PYTHONPATH": "/other/fastkit",
            "PYTHONHOME": "/py",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "user.name",
            "GIT_CONFIG_VALUE_0": "Someone",
            "GIT_CONFIG_PARAMETERS": "'user.email'='a@b.c'",
            "GIT_AUTHOR_NAME": "A",
            "GIT_AUTHOR_EMAIL": "a@b.c",
            "GIT_COMMITTER_NAME": "C",
            "GIT_COMMITTER_EMAIL": "c@b.c",
            "EMAIL": "e@b.c",
            "git_author_name": "lower-case on Windows",
        }
        base = {"PATH": os.environ.get("PATH", ""), "KEEP_ME": "1", **dropped}
        env = compare_with_cli.cli_env(base, str(tmp_path / "work"))
        assert not set(dropped) & set(env)
        assert env["KEEP_ME"] == "1" and env["PATH"] == base["PATH"]

    def test_strip_program(self) -> None:
        assert compare_with_cli.strip_program(["fastkit", "init", "-y"]) == [
            "init",
            "-y",
        ]
        assert compare_with_cli.strip_program(["init", "-y"]) == ["init", "-y"]
        with pytest.raises(
            compare_with_cli.CompareError, match="expected a `fastkit init"
        ):
            compare_with_cli.strip_program(["fastkit", "startdemo"])
        with pytest.raises(compare_with_cli.CompareError):
            compare_with_cli.strip_program([])

    def test_equal_case(self, tmp_path: Path, fake: List[str]) -> None:
        outcome = compare_with_cli.compare_case(
            "hello",
            _web_zip(),
            "demo",
            fake + ["init", "--project-name", "demo"],
            fastkit=sys.executable,
            work=str(tmp_path / "work"),
            env=self._env(tmp_path),
            planned=["main.py", ".env"],
        )
        assert outcome.ok, outcome.problems
        assert outcome.file_count == 2

    def test_cli_failure(self, tmp_path: Path, fake: List[str]) -> None:
        outcome = compare_with_cli.compare_case(
            "x",
            _web_zip(),
            "demo",
            fake + ["init", "--project-name", "demo", "--fail"],
            fastkit=sys.executable,
            work=str(tmp_path / "work"),
            env=self._env(tmp_path),
        )
        assert outcome.problems[0] == "fastkit exited with status 3"
        assert "  boom" in outcome.problems

    def test_cli_not_found(self, tmp_path: Path) -> None:
        problems = compare_with_cli.run_cli(
            str(tmp_path / "missing-fastkit"),
            ["init"],
            str(tmp_path / "cwd"),
            self._env(tmp_path),
        )
        assert problems[0].startswith("fastkit could not be started")

    def test_stray_files_in_workspace(self, tmp_path: Path, fake: List[str]) -> None:
        outcome = compare_with_cli.compare_case(
            "x",
            _web_zip(),
            "demo",
            fake + ["init", "--project-name", "demo", "--stray"],
            fastkit=sys.executable,
            work=str(tmp_path / "work"),
            env=self._env(tmp_path),
        )
        assert outcome.problems == [
            "the CLI workspace holds ['demo', 'stray.txt'], expected ['demo']"
        ]

    def test_differences_and_plan_mismatch(
        self, tmp_path: Path, fake: List[str]
    ) -> None:
        web = _zip(
            [
                ("demo/.env", f"SECRET_KEY={FAKE_KEY_A}\n".encode()),
                ("demo/main.py", b"print(2)\n"),
            ]
        )
        outcome = compare_with_cli.compare_case(
            "x",
            web,
            "demo",
            fake + ["init", "--project-name", "demo"],
            fastkit=sys.executable,
            work=str(tmp_path / "work"),
            env=self._env(tmp_path),
            planned=["main.py", "README.md"],
        )
        assert outcome.problems[0] == "main.py: content differs"
        assert outcome.problems[-1] == (
            "the page's file list differs from the zip (not listed: ['.env'], not in zip: ['README.md'])"
        )

    def test_broken_web_zip(self, tmp_path: Path, fake: List[str]) -> None:
        outcome = compare_with_cli.compare_case(
            "x",
            b"nope",
            "demo",
            fake + ["init", "--project-name", "demo"],
            fastkit=sys.executable,
            work=str(tmp_path / "work"),
            env=self._env(tmp_path),
        )
        assert len(outcome.problems) == 1 and outcome.problems[0].startswith(
            "not a zip file"
        )

    def test_report(self, capsys: pytest.CaptureFixture[str]) -> None:
        compare_with_cli.report(compare_with_cli.CaseOutcome("a", [], 3))
        compare_with_cli.report(compare_with_cli.CaseOutcome("b", ["x: differs"], 0))
        assert (
            capsys.readouterr().out == "ok    a (3 files)\nFAIL  b\n      x: differs\n"
        )

    def test_parse_args(self, capsys: pytest.CaptureFixture[str]) -> None:
        args = compare_with_cli.parse_args(["--assets", "a", "--cases", "c.json"])
        assert args.node == "node" and args.fastkit == "fastkit" and args.argv == []
        args = compare_with_cli.parse_args(
            ["--zip", "d.zip", "--", "fastkit", "init", "--project-name", "d"]
        )
        assert args.argv == ["fastkit", "init", "--project-name", "d"]
        for bad in (
            ["--assets", "a"],
            ["--zip", "d.zip"],
            ["--assets", "a", "--cases", "c", "extra"],
        ):
            with pytest.raises(SystemExit):
                compare_with_cli.parse_args(bad)

    def test_missing_node(self, tmp_path: Path) -> None:
        cases = tmp_path / "cases.json"
        cases.write_text(json.dumps([{"id": "a", "form": {}}]), encoding="utf-8")
        code = compare_with_cli.main(
            [
                "--assets",
                "a",
                "--cases",
                str(cases),
                "--node",
                str(tmp_path / "no-node"),
            ]
        )
        assert code == 1

    def test_missing_cases_file(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = compare_with_cli.main(
            ["--assets", "a", "--cases", str(tmp_path / "missing.json")]
        )
        assert code == 1
        assert "cannot read the cases file" in capsys.readouterr().err

    def test_parse_only(self) -> None:
        assert compare_with_cli.parse_only(None) is None
        assert compare_with_cli.parse_only(" 01-hello , ,02-x ") == ["01-hello", "02-x"]
        for text in ("", ",", " , "):
            with pytest.raises(compare_with_cli.CompareError, match="names no case id"):
                compare_with_cli.parse_only(text)

    def test_select_cases(self) -> None:
        cases = [{"id": "a"}, {"id": "b"}]
        assert compare_with_cli.select_cases(cases, None) == cases
        assert compare_with_cli.select_cases(cases, ["b"]) == [{"id": "b"}]
        with pytest.raises(compare_with_cli.CompareError, match="unknown case id: c"):
            compare_with_cli.select_cases(cases, ["b", "c"])

    @pytest.mark.parametrize("content", ["[]", '{"cases": []}', "{}", "not json"])
    def test_cases_file_without_cases(self, tmp_path: Path, content: str) -> None:
        cases = tmp_path / "cases.json"
        cases.write_text(content, encoding="utf-8")
        with pytest.raises(compare_with_cli.CompareError):
            compare_with_cli.load_cases(str(cases))
        assert compare_with_cli.main(["--assets", "a", "--cases", str(cases)]) == 1

    @pytest.mark.parametrize("only", [",", " ", "nope", "hello,nope"])
    def test_bad_only_fails_before_running(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, only: str
    ) -> None:
        cases = tmp_path / "cases.json"
        cases.write_text(json.dumps([{"id": "hello", "form": {}}]), encoding="utf-8")

        def no_generate(*args: Any) -> None:
            raise AssertionError("generate.mjs must not run")

        monkeypatch.setattr(compare_with_cli, "run_generate", no_generate)
        args = ["--assets", "a", "--cases", str(cases), "--only", only]
        assert compare_with_cli.main(args) == 1

    def test_generate_failure(self, tmp_path: Path) -> None:
        # Python cannot run generate.mjs, which stands in for a failing Node run.
        with pytest.raises(compare_with_cli.CompareError, match="generate.mjs failed"):
            compare_with_cli.run_generate(
                sys.executable, "a", "c.json", str(tmp_path), "x"
            )

    def test_zip_mode(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        seen: Dict[str, Any] = {}

        def fake_run_cli(
            fastkit: str, argv: List[str], cwd: str, env: Dict[str, str]
        ) -> List[str]:
            seen["argv"] = argv
            os.makedirs(os.path.join(cwd, "demo"))
            Path(cwd, "demo", "main.py").write_bytes(b"print(1)\n")
            Path(cwd, "demo", ".env").write_bytes(f"SECRET_KEY={FAKE_KEY_B}\n".encode())
            return []

        monkeypatch.setattr(compare_with_cli, "run_cli", fake_run_cli)
        zip_path = tmp_path / "demo.zip"
        zip_path.write_bytes(_web_zip())
        keep = tmp_path / "keep"
        argv = [
            "--zip",
            str(zip_path),
            "--fastkit",
            sys.executable,
            "--keep",
            str(keep),
            "--",
        ]
        code = compare_with_cli.main(
            argv + ["fastkit", "init", "--project-name", "demo"]
        )
        assert code == 0
        assert seen["argv"] == ["init", "--project-name", "demo"]
        assert (keep / "cli" / "zip" / "demo" / "main.py").exists()
        assert (
            compare_with_cli.main(argv + ["init"]) == 2
        )  # --keep is not empty any more

    def test_zip_mode_rejects_bad_zips(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.zip"
        bad.write_bytes(b"nope")
        two = tmp_path / "two.zip"
        two.write_bytes(_zip([("a/x", b""), ("b/x", b"")]))
        for path in (bad, two):
            assert (
                compare_with_cli.main(
                    ["--zip", str(path), "--fastkit", sys.executable, "--", "init"]
                )
                == 1
            )

    def test_compare_all(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        cases = tmp_path / "cases.json"
        cases.write_text(
            json.dumps([{"id": "hello", "form": {}}, {"id": "skipped", "form": {}}]),
            encoding="utf-8",
        )

        def fake_generate(
            node: str, assets: str, cases_path: str, out: str, only: Optional[str]
        ) -> None:
            assert only == "hello"
            os.makedirs(out)
            Path(out, "hello.zip").write_bytes(_web_zip())
            record = {
                "argv": ["init", "--project-name", "demo"],
                "root": "demo",
                "files": [".env", "main.py"],
            }
            Path(out, "hello.json").write_text(json.dumps(record), encoding="utf-8")

        def fake_run_cli(
            fastkit: str, argv: List[str], cwd: str, env: Dict[str, str]
        ) -> List[str]:
            os.makedirs(os.path.join(cwd, "demo"))
            Path(cwd, "demo", "main.py").write_bytes(b"print(1)\n")
            Path(cwd, "demo", ".env").write_bytes(f"SECRET_KEY={FAKE_KEY_B}\n".encode())
            return []

        monkeypatch.setattr(compare_with_cli, "run_generate", fake_generate)
        monkeypatch.setattr(compare_with_cli, "run_cli", fake_run_cli)
        args = [
            "--assets",
            "a",
            "--cases",
            str(cases),
            "--only",
            " hello ,",
            "--node",
            sys.executable,
            "--fastkit",
            sys.executable,
        ]
        assert compare_with_cli.main(args) == 0
        assert capsys.readouterr().out == "ok    hello (2 files)\n1 of 1 cases equal\n"


# ---------------------------------------------------------------- check_site


def _site(tmp_path: Path, languages: Iterable[str] = check_site.LANGUAGES) -> Path:
    site = tmp_path / "site"
    assets = site / "assets" / "fastkit-generator"
    (assets / "pyodide").mkdir(parents=True)
    wheel = b"wheel"
    (assets / "fastapi_fastkit-2.0.0-py3-none-any.whl").write_bytes(wheel)
    manifest = {
        "schema": 1,
        "fastkit_version": "2.0.0",
        "commit": "abc",
        "wheel": "fastapi_fastkit-2.0.0-py3-none-any.whl",
        "wheel_sha256": hashlib.sha256(wheel).hexdigest(),
        "pyodide_version": build_assets.load_config().version,
        "packages": ["jinja2"],
    }
    (assets / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (assets / "NOTICE.txt").write_text("notice", encoding="utf-8")
    for name in build_assets.load_config().core_files:
        (assets / "pyodide" / name).write_bytes(b"core")
    (assets / "pyodide" / "pyodide-lock.json").write_text(
        json.dumps(_lock()), encoding="utf-8"
    )
    for entry in _lock()["packages"].values():
        (assets / "pyodide" / entry["file_name"]).write_bytes(b"w")
    for lang in check_site.LANGUAGES:
        (assets / f"model-{lang}.json").write_text("{}", encoding="utf-8")
    for lang in languages:
        base = site if lang == "en" else site / lang
        page = base / "start" / "web-generator" / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text(
            '<div id="fastkit-generator" class="fkg" data-fkg-schema="1"></div>\n'
            '<script type="module" src="../../js/web-generator.mjs"></script>\n',
            encoding="utf-8",
        )
        (base / "js").mkdir(exist_ok=True)
        (base / "js" / "web-generator.mjs").write_text("// page", encoding="utf-8")
    return site


class TestCheckSite:
    def test_clean_site(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        site = _site(tmp_path)
        assert check_site.check_site(str(site)) == []
        assert check_site.main([str(site)]) == 0
        assert "ok (en, ko, ja, zh, es, fr, de)" in capsys.readouterr().out

    def test_subset_of_languages(self, tmp_path: Path) -> None:
        site = _site(tmp_path, languages=["en"])
        assert check_site.main([str(site), "--languages", "en"]) == 0
        assert check_site.main([str(site)]) == 1

    def test_not_a_directory(self, tmp_path: Path) -> None:
        assert check_site.check_site(str(tmp_path / "nope")) == [
            f"{tmp_path / 'nope'} is not a directory"
        ]

    def test_assets_copied_per_locale(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        copy = site / "ko" / "assets" / "fastkit-generator"
        copy.mkdir(parents=True)
        (copy / "manifest.json").write_text("{}", encoding="utf-8")
        problems = check_site.check_site(str(site))
        assert len(problems) == 1 and problems[0].startswith(
            "expected one asset directory"
        )

    def test_missing_assets(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        assets = site / "assets" / "fastkit-generator"
        (assets / "model-ko.json").unlink()
        (assets / "pyodide" / "pyodide.asm.wasm").unlink()
        (
            assets
            / "pyodide"
            / "markupsafe-3.0.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl"
        ).unlink()
        problems = check_site.check_site(str(site))
        assert sorted(problems) == sorted(
            [
                "missing asset: assets/fastkit-generator/model-ko.json",
                "missing asset: assets/fastkit-generator/pyodide/pyodide.asm.wasm",
                "missing asset: assets/fastkit-generator/pyodide/"
                "markupsafe-3.0.3-cp314-cp314-pyemscripten_2026_0_wasm32.whl",
            ]
        )

    def test_no_assets_at_all(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        (site / "assets" / "fastkit-generator" / "manifest.json").unlink()
        problems = check_site.check_site(str(site))
        assert problems == [
            "expected one asset directory at assets/fastkit-generator/, found manifests: none"
        ]

    def test_manifest_problems(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        assets = site / "assets" / "fastkit-generator"
        manifest = json.loads((assets / "manifest.json").read_text(encoding="utf-8"))
        manifest.update(schema=2, pyodide_version="0.1", packages=["jinja2", "rich"])
        (assets / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (assets / manifest["wheel"]).write_bytes(b"changed")
        problems = check_site.check_site(str(site))
        assert "manifest schema is 2, expected 1" in problems
        assert any(p.startswith("manifest names Pyodide 0.1") for p in problems)
        assert (
            "fastapi_fastkit-2.0.0-py3-none-any.whl does not match wheel_sha256 in the manifest"
            in problems
        )
        assert (
            "package 'rich' from the manifest is not in pyodide-lock.json" in problems
        )

    def test_missing_wheel(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        (
            site
            / "assets"
            / "fastkit-generator"
            / "fastapi_fastkit-2.0.0-py3-none-any.whl"
        ).unlink()
        problems = check_site.check_site(str(site))
        assert problems == [
            "the wheel named in the manifest is missing: 'fastapi_fastkit-2.0.0-py3-none-any.whl'"
        ]

    def test_page_problems(self, tmp_path: Path) -> None:
        site = _site(tmp_path)
        (site / "ko" / "start" / "web-generator" / "index.html").write_text(
            "<p>nothing</p>", encoding="utf-8"
        )
        (site / "ja" / "start" / "web-generator" / "index.html").write_text(
            '<div id="fastkit-generator"></div><script type="module" src="/js/web-generator.mjs"></script>',
            encoding="utf-8",
        )
        (site / "zh" / "js" / "web-generator.mjs").unlink()
        (site / "de" / "start" / "web-generator" / "index.html").unlink()
        problems = check_site.check_site(str(site))
        ko_page = os.path.join("ko", "start", "web-generator", "index.html")
        assert f'ko: {ko_page} has no id="fastkit-generator" element' in problems
        assert f"ko: {ko_page} has no module script for web-generator.mjs" in problems
        assert any(
            p.startswith("ja: ") and "expected a relative path" in p for p in problems
        )
        assert any(
            p.startswith("zh: ") and "which is not in the site" in p for p in problems
        )
        assert any(p.startswith("de: page missing") for p in problems)
        assert check_site.main([str(site)]) == 1
