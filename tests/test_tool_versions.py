# --------------------------------------------------------------------------
# Testcases of tool version consistency between pre-commit hooks and lock files.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import tomllib
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PRE_COMMIT_CONFIG = PROJECT_ROOT / ".pre-commit-config.yaml"
PDM_LOCK = PROJECT_ROOT / "pdm.lock"
UV_LOCK = PROJECT_ROOT / "uv.lock"

# Tools that the pre-commit hooks must pin and that must be locked.
REQUIRED_PINS = {
    "black",
    "isort",
    "mypy",
    "rich",
    "click",
    "pyyaml",
    "jinja2",
    "types-pyyaml",
}

# Matches a hook dependency pinned with "==", e.g. ``- mypy==2.3.1`` or
# ``['black==26.10.1']``.
HOOK_PIN_PATTERN = re.compile(
    r"""(?:^\s*-\s+|[\[,]\s*)['"]?(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)==(?P<version>[^'"\s,\]]+)"""
)


def _normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _hook_pins() -> dict[str, set[str]]:
    pins: dict[str, set[str]] = defaultdict(set)
    for line in PRE_COMMIT_CONFIG.read_text(encoding="utf-8").splitlines():
        for match in HOOK_PIN_PATTERN.finditer(line):
            pins[_normalize(match.group("name"))].add(match.group("version"))
    return dict(pins)


def _lock_versions(path: Path) -> dict[str, set[str]]:
    with path.open("rb") as f:
        data = tomllib.load(f)
    versions: dict[str, set[str]] = defaultdict(set)
    for package in data["package"]:
        # The project itself (editable/virtual source) has no version in uv.lock.
        if "version" in package:
            versions[_normalize(package["name"])].add(package["version"])
    return dict(versions)


class TestToolVersions:
    def test_hooks_pin_all_required_tools(self) -> None:
        pins = _hook_pins()
        missing = sorted(REQUIRED_PINS - pins.keys())
        assert not missing, (
            f"{PRE_COMMIT_CONFIG.name} does not pin these tools with '==': "
            f"{missing}"
        )

    def test_hook_pins_are_unique_per_package(self) -> None:
        conflicts = {
            name: sorted(versions)
            for name, versions in _hook_pins().items()
            if len(versions) > 1
        }
        assert not conflicts, (
            f"{PRE_COMMIT_CONFIG.name} pins different versions of the same "
            f"package in different hooks: {conflicts}"
        )

    def test_hooks_and_lock_files_agree(self) -> None:
        pdm_versions = _lock_versions(PDM_LOCK)
        uv_versions = _lock_versions(UV_LOCK)
        mismatches = []
        for name, hook_versions in sorted(_hook_pins().items()):
            hook = ", ".join(sorted(hook_versions))
            pdm = ", ".join(sorted(pdm_versions.get(name, {"<missing>"})))
            uv = ", ".join(sorted(uv_versions.get(name, {"<missing>"})))
            if not (hook == pdm == uv):
                mismatches.append(
                    f"{name}: pre-commit=={hook}, pdm.lock=={pdm}, uv.lock=={uv}"
                )
        assert not mismatches, (
            "Tool versions differ between .pre-commit-config.yaml, pdm.lock "
            "and uv.lock:\n  " + "\n  ".join(mismatches)
        )
