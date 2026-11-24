"""Scene plans for the bounded coastal kit. No generated resource paths or scripts."""

import json
from typing import Any

from backend.compiler.generator import ROOT
from backend.engine.models import digest


def scene_plan(world: dict[str, Any]) -> dict[str, Any]:
    base = json.loads((ROOT / "game/assets/layout.json").read_text())
    reference = json.loads((ROOT / "examples/blackwater_harbor.json").read_text(encoding="utf-8"))
    original = {loc["id"]: loc for loc in reference["locations"]}
    locations = {loc["id"]: loc for loc in world["locations"]}
    if locations.keys() != original.keys() or world["doors"] != reference["doors"]:
        raise ValueError("Scene compiler supports the five coastal rooms and their authored doors")
    result = {}
    for loc_id, location in locations.items():
        if (
            location["prefab_id"] != original[loc_id]["prefab_id"]
            or location["exits"] != original[loc_id]["exits"]
        ):
            raise ValueError("Unsupported coastal scene topology")
        items = [i for i in world["items"] if i["initial_location"] == loc_id]
        npcs = [c for c in world["characters"] if c["start_location"] == loc_id]
        if len(items) > 1 or len(npcs) > 1:
            raise ValueError("Coastal scenes support one clue prop and one NPC per room")
        variant = int(digest([world["seed"], world["world_id"], loc_id])[:8], 16) % 2
        objects = []
        for entries, x in ((items, -4), (npcs, 3)):
            for entity in entries:
                objects.append(
                    {
                        "id": entity["id"],
                        "prefab_id": entity["prefab_id"],
                        "name": entity["name"],
                        "position": [x, 0, -3 + variant],
                    }
                )
        for index, edge in enumerate(location["exits"]):
            objects.append(
                {
                    "id": edge["to_location_id"],
                    "prefab_id": "portal",
                    "name": locations[edge["to_location_id"]]["name"],
                    "position": [[-8, 0, 1], [8, 0, 1], [0, 0, -8]][index],
                    "door_id": edge["door_id"],
                }
            )
        # Reuse the approved door and departure anchors, never compiler-supplied paths.
        for obj in base[loc_id]["objects"]:
            if obj["prefab_id"] == "door" or obj["id"] == loc_id:
                objects.append(obj)
        furniture = base[loc_id].get("furniture", [])
        if variant and len(furniture) == 4:
            furniture = furniture[1:]
        result[loc_id] = {
            "prefab_id": location["prefab_id"],
            "objects": objects,
            "furniture": furniture,
        }
        targets = {o["id"] for o in objects}
        for action in world["actions"]:
            if action["location_id"] == loc_id and action["target_id"] not in targets:
                raise ValueError(f"Action {action['id']} has no physical target in its room")
    return result
