"""Pure speech policy; hidden knowledge never enters model-facing context."""

from typing import Any

from backend.engine.models import GameState


def beliefs_for(world: dict[str, Any], state: GameState, npc_id: str) -> list[dict[str, Any]]:
    facts = {f["id"]: f for f in world["facts"]}
    return [
        {
            "fact_id": b.fact_id,
            "text": facts[b.fact_id]["text"],
            "believed_truth": b.believed_truth,
            "confidence": b.confidence,
            "source": "shown_by_player"
            if b.source.startswith("player_evidence:")
            else "prior_knowledge",
        }
        for b in state.npc_beliefs[npc_id]
        if b.fact_id in state.player_known_facts
    ]


def topics(world: dict[str, Any], state: GameState, npc_id: str) -> list[dict[str, str]]:
    clues = {
        effect["ref"]: next(
            (i["name"] for i in world["items"] if i["id"] == action["target_id"]),
            "the investigation",
        )
        for action in world["actions"]
        for effect in action["effects"]
        if effect["type"] == "learn_fact"
    }
    return [
        {"id": "greeting", "label": "Introduce yourself"},
        {"id": "account", "label": "Ask for their account"},
        *[
            {
                "id": "fact:" + b["fact_id"],
                "label": "Ask about " + clues.get(b["fact_id"], "the evidence"),
            }
            for b in beliefs_for(world, state, npc_id)
        ],
        {"id": "goodbye", "label": "Say goodbye"},
    ]


def context_for(world: dict[str, Any], state: GameState, npc_id: str, topic: str) -> dict[str, Any]:
    npc = next(c for c in world["characters"] if c["id"] == npc_id)
    allowed = beliefs_for(world, state, npc_id)
    fact_ids: list[str] = []
    act, emotion = "GREETING", "neutral"
    if topic == "greeting":
        lines = [
            "You have my attention. What would you like to ask?",
            "Take your time. Tell me what you have found.",
        ]
        greetings = {
            "npc_dockhand": [
                "I can spare a moment. Show me what you have found.",
                "Take a breath. Start with the record in front of you.",
            ],
            "npc_archivist": [
                "Let us be precise. Which record would you like to discuss?",
                "Dates, signatures, sources. Tell me where you want to begin.",
            ],
            "npc_innkeeper": [
                "You have questions. I will listen, but bring evidence.",
                "All right. What have you found since we last spoke?",
            ],
        }
        lines = greetings.get(npc["prefab_id"], lines)
    elif topic == "goodbye":
        act = "GOODBYE"
        lines = ["I will be here if you need to speak again.", "Good luck with the investigation."]
    elif topic == "account":
        disclosed = [b for b in allowed if b["fact_id"] in npc["secret_fact_ids"]]
        if disclosed:
            act, emotion = "EVIDENCE_CONFRONTATION", "reflective"
            fact_ids = [b["fact_id"] for b in disclosed]
            record = " ".join(b["text"] for b in disclosed)
            lines = [
                "You have the evidence now. " + record,
                "There is no reason to avoid the record any longer. " + record,
            ]
        else:
            act, emotion = "REQUEST", "guarded"
            lines = [
                "Bring me the evidence you have found. We can discuss it one piece at a time.",
                "I will not give you a conclusion on speculation. Show me the records.",
            ]
    elif topic.startswith("fact:"):
        belief = next((b for b in allowed if b["fact_id"] == topic[5:]), None)
        if belief is None:
            raise ValueError("This topic is not available to this character.")
        fact_ids = [belief["fact_id"]]
        act = "ACKNOWLEDGE" if belief["believed_truth"] else "DISPUTE"
        emotion = "reflective"
        if not belief["believed_truth"]:
            lead = "I disagree with that account, but that is my view, not proof. The record says: "
        elif belief["confidence"] < 0.75:
            lead = "I cannot verify it firsthand. The record says: "
        elif belief["source"] == "shown_by_player":
            lead = "I remember you showing me this. The evidence says: "
        else:
            lead = "That is consistent with what I know. The evidence says: "
        lines = [lead + belief["text"], "Let us stay with the record. " + lead + belief["text"]]
    else:
        raise ValueError("Unknown conversation topic.")
    # The provider chooses an approved expression; it never writes arbitrary factual prose.
    candidates = [
        {
            "choice_id": str(i),
            "utterance": line,
            "speech_act": act,
            "emotion": emotion,
            "referenced_fact_ids": fact_ids,
        }
        for i, line in enumerate(lines)
    ]
    return {
        "persona": {k: npc[k] for k in ("id", "name", "public_role")},
        "topic": topic,
        "beliefs": allowed,
        "candidates": candidates,
        "claim_status": "unverified_testimony",
    }
