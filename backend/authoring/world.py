"""Lower validated narrative data into the approved coastal action grammar."""

from typing import Any

from backend.authoring.models import EvidencePlan, StoryBible
from backend.compiler.generator import generate_world
from backend.compiler.verification import verify_world
from backend.engine.models import digest

FACTS = {
    "manifest": "fact_manifest_after_disappearance",
    "cable": "fact_recent_maintenance",
    "journal": "fact_keeper_planned_escape",
    "archive": "fact_keeper_timeline",
}
ITEMS = {
    "manifest": "item_manifest",
    "cable": "item_cable",
    "journal": "item_journal",
    "archive": "item_archive_note",
}
ACTIONS = {
    "manifest": "act_read_manifest",
    "cable": "act_inspect_cable",
    "journal": "act_read_journal",
    "archive": "act_read_archive",
}


def assemble(bible: StoryBible, plan: EvidencePlan, seed: int) -> dict[str, Any]:
    world = generate_world("keepers_return", seed)
    world.update(
        world_id="world_ai_" + digest([bible.model_dump(), plan.model_dump(), seed])[:24],
        title=bible.title,
        logline=bible.logline,
    )
    world["truth"].update(
        summary=bible.secret_truth, antagonist_or_secret=bible.secret_truth, timeline=bible.timeline
    )
    cast = bible.characters.model_dump()
    for npc, role in zip(world["characters"], ("confidant", "dockhand", "archivist"), strict=True):
        npc.update(name=cast[role]["name"], private_goal=cast[role]["motive"])
    clues = plan.model_dump()
    for role, fact_id in FACTS.items():
        clue = clues[role]
        next(f for f in world["facts"] if f["id"] == fact_id)["text"] = clue["text"]
        item = next(i for i in world["items"] if i["id"] == ITEMS[role])
        item.update(name=clue["name"], description="Evidence awaiting examination.")
        action = next(a for a in world["actions"] if a["id"] == ACTIONS[role])
        action["preconditions"] = [
            {"type": "knows_fact", "ref": FACTS[r]} for r in clue["requires"]
        ]
    next(f for f in world["facts"] if f["id"] == "fact_elena_helped")["text"] = bible.secret_truth
    entities = {e["id"]: e for e in world["items"] + world["characters"]}
    for action in world["actions"]:
        entity = entities.get(action["target_id"])
        if entity:
            prefix = {
                "read": "Read",
                "inspect": "Inspect",
                "take": "Take",
                "present": "Present evidence to",
                "finish": "Conclude with",
            }[action["verb"]]
            action["label"] = prefix + " " + entity["name"]
    world["endings"][0].update(name=bible.ending_name, summary=bible.secret_truth)
    return world


def graph_issues(bible: StoryBible, plan: EvidencePlan, seed: int) -> list[dict[str, Any]]:
    report = verify_world(assemble(bible, plan, seed))
    if report["status"] == "PASS" and report["clue_graph"]["status"] == "PASS":
        return []
    blocked = set(report.get("unreachable_actions", []))
    fields = [role for role, action in ACTIONS.items() if action in blocked]
    return [
        {
            "code": report["clue_graph"]["status"]
            if report["status"] == "PASS"
            else report["status"],
            "message": "Evidence dependencies block a required route.",
            "unreachable_endings": report.get("unreachable_endings", []),
            "fields": fields or list(FACTS),
        }
    ]


def preview(bible: StoryBible) -> dict[str, Any]:
    return {
        "title": bible.title,
        "logline": bible.logline,
        "characters": [c["name"] for c in bible.characters.model_dump().values()],
        "limitations": ["Investigation on foot; no sailing or combat."],
        "scope": "Five coastal locations, four evidence records, a key and two endings.",
    }
