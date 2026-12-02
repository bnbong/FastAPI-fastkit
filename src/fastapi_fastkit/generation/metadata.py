# --------------------------------------------------------------------------
# The ``[tool.fastapi-fastkit]`` metadata of a generated project.
#
# This mapping is the contract other fastkit commands read back:
# ``runserver`` takes ``app_module`` from it, ``addroute`` locates the
# entrypoint through it, and ``preset`` / ``features`` document how the
# project was produced.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from typing import Any, Dict, List, Mapping

from fastapi_fastkit import __version__
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
    app_module_from_relpath,
)
from fastapi_fastkit.core.settings import FeatureAxis
from fastapi_fastkit.generation.spec import GenerationSpec


def template_main_relpath(template_dir: str) -> str:
    """Project-relative ``main.py`` path shipped by the template, or ``""``."""
    for root, dirs, files in os.walk(template_dir):
        # Sorted so the result does not depend on the file system's order.
        dirs.sort()
        for file_name in sorted(files):
            if file_name.removesuffix("-tpl") != "main.py":
                continue
            relative = os.path.relpath(os.path.join(root, "main.py"), template_dir)
            return relative.replace(os.sep, "/")
    return ""


def app_module_for(template_dir: str, strategist: PresetLayoutStrategist) -> str:
    """
    The uvicorn entrypoint the generated layout will expose.

    Discovered from the template's own ``main.py-tpl`` location so any
    template (not just the preset-backed ones) records a correct entrypoint;
    the preset profile is the fallback.
    """
    template_main = template_main_relpath(template_dir)
    if template_main:
        return app_module_from_relpath(template_main)
    return strategist.app_module


def feature_strings(config: Mapping[str, Any]) -> List[str]:
    """
    Flatten the selected features into ``"<category>:<choice>"`` entries.

    :param config: Canonical project config (``GenerationSpec.to_config``)
    """
    features: List[str] = []

    db_info = config.get("database", {})
    if isinstance(db_info, dict) and db_info.get("type", "None") != "None":
        features.append(f"database:{db_info['type']}")

    for category in (
        FeatureAxis.AUTHENTICATION,
        FeatureAxis.ASYNC_TASKS,
        FeatureAxis.TESTING,
        FeatureAxis.CACHING,
        FeatureAxis.MONITORING,
        FeatureAxis.MIGRATIONS,
        FeatureAxis.LOGGING,
    ):
        choice = config.get(category, "None")
        if isinstance(choice, str) and choice != "None":
            features.append(f"{category}:{choice}")

    for axis in (FeatureAxis.UTILITIES, FeatureAxis.TOOLING):
        for choice in config.get(axis, []) or []:
            if choice != "None":
                features.append(f"{axis}:{choice}")

    for target in config.get("deployment", []) or []:
        if target != "None":
            features.append(f"deployment:{target}")

    return features


def build_metadata(spec: GenerationSpec, app_module: str) -> Dict[str, Any]:
    """
    Build the ``[tool.fastapi-fastkit]`` mapping for a spec.

    :param spec: The generation spec
    :param app_module: Entrypoint from :func:`app_module_for`
    """
    features = feature_strings(spec.to_config()) if spec.features is not None else []
    metadata: Dict[str, Any] = {
        "managed": True,
        "version": __version__,
        "template": spec.template,
        "package_manager": spec.package_manager,
        "app_module": app_module,
        "features": features,
    }
    if spec.preset:
        metadata["preset"] = spec.preset
    return metadata


__all__ = [
    "app_module_for",
    "build_metadata",
    "feature_strings",
    "template_main_relpath",
]
