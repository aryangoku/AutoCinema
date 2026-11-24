"""Trusted local prefab registry shared by compiler and runtime."""

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def asset_catalog(root: Path = ROOT) -> dict[str, Any]:
    registry = json.loads((root / "game/assets/registry.json").read_text())
    for asset in registry.values():
        resource = asset["resource"]
        path = (root / "game" / resource.removeprefix("res://")).resolve()
        if (
            not resource.startswith("res://scenes/prefabs/")
            or not path.is_relative_to((root / "game/scenes/prefabs").resolve())
            or not path.is_file()
        ):
            raise ValueError("Missing or invalid approved prefab")
    return dict(registry)
