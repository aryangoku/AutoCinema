"""Bounded exhaustive search through the production reducer, not a second rules engine."""

from collections import deque
from typing import Any

from backend.engine.models import Command, GameState, digest
from backend.engine.reducer import initial_state, reduce_command
from backend.validator.world import validate_world

# WorldIR 1.0 predicates never inspect these fields. All other state is retained.
# NPC evidence discussion changes beliefs only, so it is a stutter in this abstraction.
BOOKKEEPING = {"state_version", "event_seq", "sim_time_minutes", "interactions_seen", "npc_beliefs"}


def state_key(state: GameState) -> str:
    return digest(state.model_dump(mode="json", exclude=BOOKKEEPING))


def clue_graph(world: dict[str, Any]) -> dict[str, Any]:
    producers: dict[str, list[str]] = {}
    for action in world["actions"]:
        for effect in action["effects"]:
            producers.setdefault(effect["ref"], []).append(action["id"])
    nodes = []
    for action in world["actions"]:
        nodes.append(
            {
                "action_id": action["id"],
                "location_id": action["location_id"],
                "requires": [
                    {**rule, "producer_actions": producers.get(rule["ref"], [])}
                    for rule in action["preconditions"]
                ],
                "effects": action["effects"],
            }
        )
    return {
        "nodes": nodes,
        "scope": "Dependency inventory; reducer search checks cycles and spatial gates.",
    }


def verify_world(
    world: dict[str, Any], *, max_states: int = 8000, max_depth: int = 100
) -> dict[str, Any]:
    if max_states < 1 or max_depth < 0:
        raise ValueError("Search limits must be positive (depth may be zero)")
    static = validate_world(world)
    if static.status != "PASS":
        return {"status": static.status, "issues": [i.model_dump() for i in static.issues]}
    if world["schema_version"] != "1.0.0":
        return {"status": "UNKNOWN", "reason": "Unsupported abstraction version"}
    first = initial_state(world, "compiler-proof")
    states = [first]
    indices = {state_key(first): 0}
    parents: list[tuple[int, list[str]] | None] = [None]
    depths = [0]
    reverse: list[set[int]] = [set()]
    queue = deque([0])
    endings: dict[str, int] = {}
    terminal: set[int] = set()
    accepted_actions: set[str] = set()
    locations = {loc["id"]: loc for loc in world["locations"]}
    reason = ""

    def witness(index: int) -> list[list[str]]:
        route = []
        while (parent := parents[index]) is not None:
            index, step = parent
            route.append(step)
        return list(reversed(route))

    while queue and not reason:
        index = queue.popleft()
        state = states[index]
        if state.ending_id:
            terminal.add(index)
            endings.setdefault(state.ending_id, index)
            continue
        choices = [
            (a["id"], a["target_id"])
            for a in world["actions"]
            if a["location_id"] == state.current_location
        ]
        choices += [
            ("travel:" + e["to_location_id"], e["to_location_id"])
            for e in locations[state.current_location]["exits"]
        ]
        for action, target in sorted(choices):
            command = Command(
                command_id=f"search:{index}:{action}",
                session_id=state.session_id,
                expected_state_version=state.state_version,
                action_id=action,
                target_id=target,
            )
            after, result = reduce_command(world, state, command)
            if not result.accepted:
                continue
            accepted_actions.add(action)
            key = state_key(after)
            if key not in indices:
                if len(states) >= max_states or depths[index] >= max_depth:
                    reason = "state_limit" if len(states) >= max_states else "depth_limit"
                    break
                indices[key] = len(states)
                states.append(after)
                parents.append((index, [action, target]))
                depths.append(depths[index] + 1)
                reverse.append(set())
                queue.append(indices[key])
            reverse[indices[key]].add(index)

    reachable = set(terminal)
    back = deque(sorted(terminal))
    while back:
        for parent in sorted(reverse[back.popleft()] - reachable):
            reachable.add(parent)
            back.append(parent)
    stranded = sorted(set(range(len(states))) - reachable) if not reason else []
    missing = sorted({e["id"] for e in world["endings"]} - endings.keys())
    # An intentional authored ending is terminal, never classified as a soft lock.
    status = "UNKNOWN" if reason else "FAIL_REACHABILITY" if missing or stranded else "PASS"
    graph = clue_graph(world)
    for node in graph["nodes"]:
        node["reachable"] = None if reason else node["action_id"] in accepted_actions
    graph["status"] = (
        "UNKNOWN"
        if reason
        else (
            "BLOCKED_ACTIONS" if any(not node["reachable"] for node in graph["nodes"]) else "PASS"
        )
    )
    return {
        "status": status,
        "reason": reason
        or ("unreachable_endings_or_softlocks" if status != "PASS" else "complete"),
        "exhaustive": not bool(reason),
        "states_explored": len(states),
        "limits": {"max_states": max_states, "max_depth": max_depth},
        "witnesses": {ending: witness(index) for ending, index in sorted(endings.items())},
        "unreachable_endings": missing if not reason else [],
        "unreachable_actions": sorted({a["id"] for a in world["actions"]} - accepted_actions)
        if not reason
        else [],
        "dead_ends": {
            "terminal_states": len(terminal),
            "softlock_states": len(stranded) if not reason else None,
            "sample_route": witness(stranded[0]) if stranded else None,
        },
        "clue_graph": graph,
        "scope": (
            "All authored endings and absence of nonterminal soft locks in WorldIR "
            "1.0 logical state. Physical navigation is checked separately."
        ),
    }
