import asyncio
import copy
import json
import time

import httpx
import pytest

from backend.engine.models import Command
from backend.runtime.api import ROOT, Move, Runtime, asset_catalog, create_app


@pytest.fixture
def runtime(tmp_path):
    value = Runtime(tmp_path)
    yield value
    value.close()


def request(runtime, path, body=None, token=True, origin=None, host="127.0.0.1"):
    async def send():
        headers = {"Authorization": "Bearer " + "t" * 32} if token else {}
        if origin:
            headers["Origin"] = origin
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(runtime, "t" * 32)),
            base_url=f"http://{host}",
        ) as client:
            return await client.request(
                "POST" if body is not None else "GET", path, json=body, headers=headers
            )

    return asyncio.run(send())


def test_auth_required(runtime):
    assert request(runtime, "/status", token=False).status_code == 401
    assert runtime.engine is None


@pytest.mark.parametrize(
    "origin,host",
    [("https://evil.example", "127.0.0.1"), (None, "evil.example"), ("null", "localhost")],
)
def test_browser_and_host_rejected(runtime, origin, host):
    assert request(runtime, "/status", origin=origin, host=host).status_code == 403


def test_token_strength(runtime):
    with pytest.raises(ValueError):
        create_app(runtime, "short")


def test_start_view_redacts_secrets(runtime):
    result = request(runtime, "/start", {"resume": False})
    assert result.status_code == 200
    view = result.json()
    assert view["location"]["id"] == "loc_harbor"
    text = json.dumps(view)
    for private in ("truth", "npc_beliefs", "private_goal", "fact_elena_helped", "keeper staged"):
        assert private not in text
    assert view["objects"] and view["commands"]


def test_remote_action_rejected(runtime):
    runtime.start(False)
    engine = runtime.active()
    before = engine.state
    cmd = Command(
        command_id="remote",
        session_id=engine.session_id,
        expected_state_version=0,
        action_id="act_read_manifest",
        target_id="item_manifest",
    )
    assert not runtime.dispatch(cmd)["ok"]
    assert engine.state == before


def test_near_action_and_retry(runtime):
    runtime.start(False)
    runtime.position = (-4, -1)  # Test fixture positions the authority, not a client claim.
    engine = runtime.active()
    cmd = Command(
        command_id="read",
        session_id=engine.session_id,
        expected_state_version=0,
        action_id="act_read_manifest",
        target_id="item_manifest",
    )
    assert runtime.dispatch(cmd)["ok"]
    assert runtime.dispatch(cmd)["ok"]
    assert len(engine.events) == 1
    assert runtime.view()["known_facts"][0]["id"] == "fact_manifest_after_disappearance"


@pytest.mark.parametrize("x,z,location", [(8, 8, "loc_harbor"), (0, 5.9, "loc_tavern")])
def test_movement_cannot_teleport(runtime, x, z, location):
    runtime.start(False)
    runtime.last_move = time.monotonic()
    assert not runtime.move(Move(x=x, z=z, location_id=location))
    assert runtime.position == (0, 6)


def test_movement_accepts_small_step(runtime):
    runtime.start(False)
    assert runtime.move(Move(x=0, z=5.8, location_id="loc_harbor"))


def test_obstacles_block_movement_and_sight(runtime):
    runtime.start(False)
    runtime.position = (-4, -1.7)
    runtime.last_move -= 1
    assert not runtime.move(Move(x=-4, z=-3, location_id="loc_harbor"))
    assert runtime.blocked((-4, 0), (-4, -5))
    assert not runtime.blocked((-4, 0), (-4, -3), "item_manifest")


def test_save_resume(runtime):
    runtime.start(False)
    runtime.position = (-4, -1)
    engine = runtime.active()
    runtime.dispatch(
        Command(
            command_id="read",
            session_id=engine.session_id,
            expected_state_version=0,
            action_id="act_read_manifest",
            target_id="item_manifest",
        )
    )
    expected = engine.state.checksum()
    assert request(runtime, "/save", {}).status_code == 200
    result = request(runtime, "/start", {"resume": True})
    assert result.status_code == 200
    assert runtime.active().state.checksum() == expected
    assert runtime.position == (0, 6)


def test_no_save_is_explicit(runtime):
    assert request(runtime, "/start", {"resume": True}).status_code == 404


def test_invalid_movement_shape(runtime):
    runtime.start(False)
    assert (
        request(runtime, "/move", {"x": 500, "z": 0, "location_id": "loc_harbor"}).status_code
        == 422
    )


def test_catalog_fails_closed(tmp_path):
    registry = asset_catalog()
    assert len(registry) == 13
    (tmp_path / "game/assets").mkdir(parents=True)
    bad = copy.deepcopy(registry)
    bad["scene_harbor"]["resource"] = "res://../outside.gd"
    (tmp_path / "game/assets/registry.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        asset_catalog(tmp_path)


def test_all_fixture_objects_have_registry_mappings(runtime):
    for layout in runtime.layout.values():
        assert layout["prefab_id"] in runtime.registry
        for obj in layout["objects"]:
            assert obj["prefab_id"] in runtime.registry or obj["prefab_id"] in ("portal", "door")
    assert (ROOT / "game/scenes/app/Game.tscn").is_file()


def test_authored_furniture_blocks_traversal_and_sight(runtime):
    runtime.start(False)
    from backend.engine.demo import issue

    assert issue(runtime.active(), "travel:loc_tavern", "loc_tavern").accepted
    assert runtime.blocked((-6, 3), (-6, 7))
    assert not runtime.blocked((0, 6), (0, 3))
    runtime.position = (-6, 4.1)
    runtime.last_move -= 1
    assert not runtime.move(Move(x=-6, z=5, location_id="loc_tavern"))


def test_generated_selection_through_player_api(runtime):
    response = request(runtime, "/start", {"template": "false_beacon", "seed": 7})
    assert response.status_code == 200
    view = response.json()
    assert view["world_seed"] == 7 and "False Beacon" in view["world_title"]
    assert "Eva Shaw tried" not in json.dumps(view)
    before = runtime.active().state
    response = request(runtime, "/start", {"resume": True, "template": "keepers_return"})
    assert response.status_code == 422 and runtime.active().state == before


@pytest.mark.parametrize("seed", [-1, 2147483648, True, 1.5])
def test_generated_seed_contract(runtime, seed):
    response = request(runtime, "/start", {"template": "false_beacon", "seed": seed})
    assert response.status_code == 422 and runtime.engine is None
