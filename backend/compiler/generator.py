"""Five authored mysteries using the coastal evidence/key/confrontation grammar."""

import json
from pathlib import Path
from typing import Any

from backend.engine.models import digest

ROOT = Path(__file__).resolve().parents[2]
GENERATOR_VERSION = "1.0.0"

# IDs retain their original mechanical roles; only authored, public text is displayed.
PROFILES: dict[str, dict[str, Any]] = {
    "keepers_return": {
        "title": "Blackwater Harbor: The Keeper's Return",
        "logline": "A light burns in the abandoned tower. Someone has returned for a ledger.",
        "names": ["Mara Vale", "Jonas Reed", "Iris Bell"],
        "facts": [
            "The manifest records a passenger leaving three days after the keeper vanished.",
            "The tower's cable was replaced this week, despite its abandoned status.",
            (
                "The keeper's journal describes his escape and a return to retrieve a "
                "smuggling ledger."
            ),
            "Mara Vale sheltered the keeper and helped him return for the ledger.",
            "The official missing-person notice predates the passenger departure by three days.",
        ],
        "ending": "A Safe Passage",
        "truth": (
            "The keeper escaped smugglers with Mara Vale's help and returned for their ledger."
        ),
        "items": [
            "Passenger Manifest",
            "Tower Key",
            "Replacement Cable",
            "Keeper's Journal",
            "Missing-Person Notice",
        ],
    },
    "missing_cargo": {
        "title": "Blackwater Harbor: The Missing Relief",
        "logline": "Winter supplies vanished from a sealed quay. The lighthouse still has power.",
        "names": ["Nora Finch", "Silas Ward", "Alice Moss"],
        "facts": [
            "The manifest lists a relief shipment unloaded after the quay was officially sealed.",
            "A fresh cable powered the tower's cargo hoist during the blackout.",
            "The journal records supplies hidden in the tower to evade a corrupt customs seizure.",
            "Nora Finch diverted the supplies to keep the isolated fishing families fed.",
            "The archive records a customs seizure ordered before the relief ship arrived.",
        ],
        "ending": "The Winter Stores",
        "truth": (
            "Nora Finch hid relief supplies in the tower rather than surrender "
            "them to corrupt customs officers."
        ),
        "items": [
            "Relief Manifest",
            "Hoist-Room Key",
            "Hoist Power Cable",
            "Cargo Journal",
            "Customs Order",
        ],
    },
    "false_beacon": {
        "title": "Blackwater Harbor: The False Beacon",
        "logline": "A fishing boat ran aground beneath a light that flashed the wrong signal.",
        "names": ["Eva Shaw", "Theo Marsh", "Ruth Cole"],
        "facts": [
            (
                "The arrival record puts the fishing boat offshore while the beacon "
                "was officially dark."
            ),
            "A new cable links a separate signal switch to the beacon lamp.",
            (
                "The journal describes an improvised warning signal with a dangerously "
                "incorrect interval."
            ),
            (
                "Eva Shaw operated the warning light, unintentionally directing the "
                "boat toward the shoal."
            ),
            (
                "A navigation bulletin records the correct warning interval and the "
                "closed shipping lane."
            ),
        ],
        "ending": "The Wrong Interval",
        "truth": (
            "Eva Shaw tried to warn a boat away from a closed lane but used the "
            "wrong beacon interval."
        ),
        "items": [
            "Arrival Record",
            "Signal-Room Key",
            "Signal Switch Cable",
            "Signal Journal",
            "Navigation Bulletin",
        ],
    },
    "borrowed_identity": {
        "title": "Blackwater Harbor: A Borrowed Name",
        "logline": (
            "A dead sailor's name appears on a new manifest. The tower holds his last letters."
        ),
        "names": ["Clara Wynn", "Owen Pike", "June Hale"],
        "facts": [
            "A recent manifest carries the name of a sailor recorded lost at sea.",
            "New wiring powers a radio inside the supposedly vacant lighthouse.",
            (
                "The journal records a shipwreck survivor using the lost sailor's name "
                "to escape a pursuer."
            ),
            "Clara Wynn arranged the survivor's identity and used the tower radio to book passage.",
            "The casualty list records the sailor's death but leaves one survivor unnamed.",
        ],
        "ending": "The Unnamed Survivor",
        "truth": (
            "Clara Wynn gave a threatened survivor a lost sailor's identity and "
            "arranged safe passage."
        ),
        "items": [
            "Passenger Register",
            "Radio-Room Key",
            "Radio Power Cable",
            "Survivor's Journal",
            "Casualty List",
        ],
    },
    "storm_letters": {
        "title": "Blackwater Harbor: Letters Before the Storm",
        "logline": "A storm warning never reached the fleet. Someone has reopened the signal room.",
        "names": ["Lena Frost", "Eli North", "Rose Quinn"],
        "facts": [
            "The dispatch ledger lists a storm warning collected before the fishing fleet sailed.",
            "The tower's repaired cable carries power to a transmitter abandoned after the storm.",
            (
                "The journal records a delayed warning and a plan to restore the "
                "transmitter as restitution."
            ),
            (
                "Lena Frost withheld the warning to protect a sailing contract and is "
                "now restoring the tower."
            ),
            "The weather bulletin timestamps the warning two hours before the fleet's departure.",
        ],
        "ending": "The Warning Withheld",
        "truth": (
            "Lena Frost withheld a timely storm warning to preserve a contract, "
            "then secretly repaired the transmitter."
        ),
        "items": [
            "Dispatch Ledger",
            "Transmitter Key",
            "Transmitter Cable",
            "Operator's Journal",
            "Weather Bulletin",
        ],
    },
}


def ordered(values: list[str], seed: int, salt: str) -> list[str]:
    """Hash ranking avoids depending on Python's evolving random/shuffle implementation."""
    return sorted(values, key=lambda value: digest([GENERATOR_VERSION, seed, salt, value]))


def generate_world(template: str, seed: int) -> dict[str, Any]:
    if template not in PROFILES:
        raise ValueError(f"Unknown mystery template: {template}")
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("Seed must be an integer from 0 to 2147483647")
    profile = PROFILES[template]
    world = json.loads((ROOT / "examples/blackwater_harbor.json").read_text(encoding="utf-8"))
    world.update(
        world_id=f"world_{template}_{seed}",
        seed=seed,
        title=profile["title"],
        logline=profile["logline"],
    )
    world["truth"].update(
        summary=profile["truth"],
        antagonist_or_secret=profile["truth"],
        timeline=[
            profile["facts"][4],
            profile["facts"][0],
            profile["facts"][2],
            profile["facts"][1],
        ],
    )
    safe = ["loc_harbor", "loc_tavern", "loc_archive"]
    item_locations = dict(
        zip(
            ["item_manifest", "item_key", "item_archive_note"],
            ordered(safe, seed, template + ":clues"),
            strict=True,
        )
    )
    npc_locations = ordered(safe, seed, template + ":people")
    for item, name in zip(world["items"], profile["items"], strict=True):
        item["name"] = name
        item["description"] = (
            "A record awaiting examination."
            if not item["portable"]
            else "A key to the lighthouse door."
        )
        item["initial_location"] = item_locations.get(item["id"], item["initial_location"])
    for fact, content in zip(world["facts"], profile["facts"], strict=True):
        fact["text"] = content
    for index, npc in enumerate(world["characters"]):
        npc.update(
            name=profile["names"][index],
            start_location=npc_locations[index],
            public_role=["Local resident", "Harbor worker", "Records researcher"][index],
            private_goal=profile["truth"] if index == 0 else "Keep the town's records accurate.",
            dialogue_fallback=[
                "Bring me evidence, and we can talk about what happened.",
                "Check the public records. Someone left a paper trail.",
                "Compare the dates. They rarely tell the same story.",
            ][index],
        )
    entities = {e["id"]: e for e in world["items"] + world["characters"]}
    for action in world["actions"]:
        entity = entities.get(action["target_id"])
        if entity:
            action["location_id"] = entity.get("initial_location", entity.get("start_location"))
            action["label"] = (
                {
                    "read": "Read",
                    "inspect": "Inspect",
                    "take": "Take",
                    "present": "Present evidence to",
                    "finish": "Conclude the investigation with",
                }[action["verb"]]
                + " "
                + entity["name"]
            )
    world["endings"][0].update(name=profile["ending"], summary=profile["truth"])
    return dict(world)
