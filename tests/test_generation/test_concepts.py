# --------------------------------------------------------------------------
# Test cases for generation/concepts.py: reading order and the concept
# comment de-duplication pass.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Dict

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.generation.concepts import (
    concept_urls,
    dedupe_concept_comments,
    reading_order,
)

CATALOG = load_catalog()
MIDDLEWARE = CATALOG.concept("middleware").url
TESTING = CATALOG.concept("testing").url
DOCKER = CATALOG.concept("deployment-docker").url


def _write(root: Path, files: Dict[str, str]) -> None:
    for relpath, content in files.items():
        path = root.joinpath(*relpath.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))


def _read(root: Path, relpath: str) -> str:
    return root.joinpath(*relpath.split("/")).read_bytes().decode("utf-8")


def test_concept_urls_are_the_catalog_urls() -> None:
    urls = concept_urls(CATALOG)

    assert urls == {concept.url for concept in CATALOG.concepts}
    assert MIDDLEWARE in urls


class TestReadingOrder:
    def test_package_layout(self) -> None:
        files = [
            "tests/test_items.py",
            "Dockerfile",
            "alembic/versions/0001_initial.py",
            "conftest.py",
            "src/app/domains/items/router.py",
            "src/app/core/config.py",
            "src/__init__.py",
            "tests/conftest.py",
            "src/app/main.py",
            "src/app/logging_config.py",
            "alembic/env.py",
        ]

        assert reading_order(files, "src.app.main:app") == [
            "src/app/main.py",
            "src/app/logging_config.py",
            "src/app/core/config.py",
            "src/app/domains/items/router.py",
            "conftest.py",
            "alembic/env.py",
            "src/__init__.py",
            "alembic/versions/0001_initial.py",
            "tests/conftest.py",
            "tests/test_items.py",
            "Dockerfile",
        ]

    def test_root_module(self) -> None:
        files = ["tests/test_main.py", "helpers/util.py", "main.py", "conftest.py"]

        assert reading_order(files, "main:app") == [
            "main.py",
            "conftest.py",
            "helpers/util.py",
            "tests/test_main.py",
        ]


def _block(text: str, url: str, indent: str = "") -> str:
    return f"{indent}# {text}\n{indent}# {url}\n"


class TestDedupe:
    def test_keeps_the_first_block_per_url_in_reading_order(
        self, tmp_path: Path
    ) -> None:
        _write(
            tmp_path,
            {
                "src/main.py": "import x\n\n"
                + _block("Logs.", MIDDLEWARE)
                + "app = 1\n",
                "src/logging_config.py": "a = 1\n"
                + _block("Request ids.", MIDDLEWARE)
                + "class Middleware:\n    "
                + "pass\n",
                "src/rate_limiting.py": "def f():\n"
                + _block("Limits.", MIDDLEWARE, "    ")
                + "    return 1\n",
                "tests/conftest.py": _block("Client.", TESTING) + "client = 1\n",
                "tests/test_x.py": _block("Again.", TESTING) + "def test(): ...\n",
                "Dockerfile": _block("Image.", DOCKER) + "FROM python\n",
            },
        )
        files = [
            "src/logging_config.py",
            "src/main.py",
            "src/rate_limiting.py",
            "tests/conftest.py",
            "tests/test_x.py",
            "Dockerfile",
        ]

        changed = dedupe_concept_comments(str(tmp_path), files, "src.main:app")

        assert changed == [
            "src/logging_config.py",
            "src/rate_limiting.py",
            "tests/test_x.py",
        ]
        assert MIDDLEWARE in _read(tmp_path, "src/main.py")
        assert _read(tmp_path, "src/logging_config.py") == (
            "a = 1\nclass Middleware:\n    pass\n"
        )
        assert _read(tmp_path, "src/rate_limiting.py") == "def f():\n    return 1\n"
        assert _read(tmp_path, "tests/test_x.py") == "def test(): ...\n"
        assert DOCKER in _read(tmp_path, "Dockerfile")

    def test_leaves_comments_that_are_not_exact_blocks(self, tmp_path: Path) -> None:
        content = (
            # The first, exact block.
            _block("First.", MIDDLEWARE)
            + "a = 1\n"
            # Part of a longer comment.
            + "# Intro line.\n"
            + _block("Second.", MIDDLEWARE)
            + "b = 2\n"
            # Followed by a blank line.
            + _block("Third.", MIDDLEWARE)
            + "\nc = 3\n"
            # Followed by another comment.
            + _block("Fourth.", MIDDLEWARE)
            + "# more\nd = 4\n"
            # Indentation differs between the lines.
            + "# Fifth.\n    # "
            + MIDDLEWARE
            + "\ne = 5\n"
            # Not a catalog URL.
            + _block("Sixth.", "https://fastapi.tiangolo.com/tutorial/unknown/")
            + "f = 6\n"
            # Two URL lines.
            + f"# {TESTING}\n# {MIDDLEWARE}\ng = 7\n"
            # At the end of the file.
            + _block("Last.", MIDDLEWARE)
        )
        _write(tmp_path, {"main.py": content})

        assert dedupe_concept_comments(str(tmp_path), ["main.py"], "main:app") == []
        assert _read(tmp_path, "main.py") == content

    def test_only_this_runs_python_files_and_dockerfile(self, tmp_path: Path) -> None:
        duplicate = _block("Again.", MIDDLEWARE) + "x = 1\n"
        _write(
            tmp_path,
            {
                "main.py": _block("First.", MIDDLEWARE) + "app = 1\n",
                "user.py": duplicate,
                "README.md": duplicate,
                "docker/Dockerfile": _block("Image.", MIDDLEWARE) + "FROM python\n",
            },
        )

        changed = dedupe_concept_comments(
            str(tmp_path),
            ["main.py", "README.md", "docker/Dockerfile", "missing.py"],
            "main:app",
        )

        assert changed == ["docker/Dockerfile"]
        assert _read(tmp_path, "user.py") == duplicate
        assert _read(tmp_path, "README.md") == duplicate
        assert _read(tmp_path, "docker/Dockerfile") == "FROM python\n"

    def test_crlf_files_keep_their_line_endings(self, tmp_path: Path) -> None:
        first = (_block("First.", MIDDLEWARE) + "app = 1\n").replace("\n", "\r\n")
        second = ("import y\n" + _block("Again.", MIDDLEWARE) + "y = 2\n").replace(
            "\n", "\r\n"
        )
        _write(tmp_path, {"src/main.py": first, "src/other.py": second})

        changed = dedupe_concept_comments(
            str(tmp_path), ["src/main.py", "src/other.py"], "src.main:app"
        )

        assert changed == ["src/other.py"]
        assert _read(tmp_path, "src/other.py") == "import y\r\ny = 2\r\n"

    def test_a_given_catalog_is_used(self, tmp_path: Path) -> None:
        _write(
            tmp_path,
            {
                "main.py": _block("A.", MIDDLEWARE)
                + "a = 1\n"
                + _block("B.", MIDDLEWARE)
                + "b = 2\n"
            },
        )

        changed = dedupe_concept_comments(
            str(tmp_path), ["main.py"], "main:app", catalog=CATALOG
        )

        assert changed == ["main.py"]
        assert _read(tmp_path, "main.py").count(MIDDLEWARE) == 1
