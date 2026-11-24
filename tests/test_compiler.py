import json
import shutil

import pytest

from backend.compiler.generator import PROFILES, generate_world
from backend.compiler.layout import scene_plan
from backend.compiler.package import (
    BuildRejected,
    build,
    compile_world,
    file_hash,
    json_bytes,
    load_package,
)
from backend.compiler.verification import state_key, verify_world
from backend.engine import Command, GameEngine
from backend.engine.models import digest
from backend.engine.reducer import initial_state, reduce_command
from backend.runtime.api import Runtime
from backend.validator.world import validate_world


@pytest.fixture(scope="module")
def packages(tmp_path_factory):
    root = tmp_path_factory.mktemp("compiled")
    return {name: build(name, 1042, root) for name in PROFILES}


def issue(engine, step):
    return engine.dispatch(
        Command(
            command_id=f"witness:{engine.state.state_version}",
            session_id=engine.session_id,
            expected_state_version=engine.state.state_version,
            action_id=step[0],
            target_id=step[1],
        )
    )


@pytest.mark.parametrize("template", PROFILES)
def test_seed_determinism_and_variation(template, tmp_path, packages):
    first = generate_world(template, 1042)
    assert first == generate_world(template, 1042)
    assert first != generate_world(template, 7)
    second = build(template, 1042, tmp_path)
    assert second.name == packages[template].name
    assert {p.name: p.read_bytes() for p in second.iterdir()} == {
        p.name: p.read_bytes() for p in packages[template].iterdir()
    }
    for seed in (0, 7, 19, 2147483647):
        variant = generate_world(template, seed)
        assert validate_world(variant).status == "PASS"
        assert len(scene_plan(variant)) == 5
    assert verify_world(generate_world(template, 7))["status"] == "PASS"


def test_five_distinct_stories_and_clue_layouts(packages):
    worlds = [load_package(path)[0] for path in packages.values()]
    assert len({world["title"] for world in worlds}) == 5
    assert len({world["truth"]["summary"] for world in worlds}) == 5
    assert len({tuple(i["initial_location"] for i in w["items"]) for w in worlds}) >= 3
    assert len({digest(scene_plan(w)) for w in worlds}) == 5


@pytest.mark.parametrize("template", PROFILES)
def test_both_witnesses_replay_through_persistent_engine(template, tmp_path, packages):
    world, layout, report = load_package(packages[template])
    assert report["status"] == "PASS" and report["exhaustive"]
    assert report["dead_ends"]["softlock_states"] == 0
    assert set(report["witnesses"]) == {"ending_truth", "ending_unresolved"}
    for ending, route in report["witnesses"].items():
        db = tmp_path / (ending + ".sqlite3")
        engine = GameEngine(world, db)
        for index, step in enumerate(route):
            assert any(o["id"] == step[1] for o in layout[engine.state.current_location]["objects"])
            assert issue(engine, step).accepted
            if index == len(route) // 2:
                engine.save()
                expected, session = engine.state.checksum(), engine.session_id
                engine.close()
                engine = GameEngine.load(world, db, session)
                assert engine.state.checksum() == expected
        assert engine.state.ending_id == ending
        assert engine.replay().checksum() == engine.state.checksum()
        engine.close()


@pytest.mark.parametrize("bad_seed", [-1, 2147483648, True, 1.5, "7"])
def test_invalid_seed_rejected(bad_seed):
    with pytest.raises(ValueError, match="Seed"):
        generate_world("keepers_return", bad_seed)


def test_unknown_template_rejected():
    with pytest.raises(ValueError, match="Unknown"):
        generate_world("invented", 0)


def test_locked_key_and_clue_cycle_rejected_without_package(tmp_path):
    for sabotage in ("key", "cycle"):
        world = generate_world("keepers_return", 1042)
        if sabotage == "key":
            next(i for i in world["items"] if i["id"] == "item_key")["initial_location"] = (
                "loc_lighthouse_int"
            )
            next(a for a in world["actions"] if a["id"] == "act_take_key")["location_id"] = (
                "loc_lighthouse_int"
            )
        else:
            for action in world["actions"]:
                if action["id"] == "act_read_manifest":
                    action["preconditions"] = [
                        {"type": "knows_fact", "ref": "fact_keeper_planned_escape"}
                    ]
                if action["id"] == "act_read_journal":
                    action["preconditions"] = [
                        {"type": "knows_fact", "ref": "fact_manifest_after_disappearance"}
                    ]
        assert validate_world(world).status == "PASS"
        with pytest.raises(BuildRejected) as caught:
            compile_world(world, tmp_path / sabotage)
        assert caught.value.report["status"] == "FAIL_REACHABILITY"
        assert "ending_truth" in caught.value.report["unreachable_endings"]
        assert "ending_unresolved" in caught.value.report["witnesses"]
        assert not (tmp_path / sabotage).exists()


def test_nonterminal_softlock_is_rejected():
    world = generate_world("keepers_return", 1042)
    # The archive becomes a one-way trap while both endings remain reachable elsewhere.
    archive = next(loc for loc in world["locations"] if loc["id"] == "loc_archive")
    archive["exits"] = []
    report = verify_world(world)
    assert report["status"] == "FAIL_REACHABILITY"
    assert report["dead_ends"]["softlock_states"] > 0
    assert report["dead_ends"]["sample_route"] is not None


@pytest.mark.parametrize("limits", [{"max_states": 1}, {"max_depth": 0}])
def test_exhausted_search_never_claims_pass_or_unsolvable(limits, tmp_path):
    world = generate_world("false_beacon", 4)
    report = verify_world(world, **limits)
    assert report["status"] == "UNKNOWN" and not report["exhaustive"]
    assert report["dead_ends"]["softlock_states"] is None
    assert report["unreachable_endings"] == []
    with pytest.raises(BuildRejected):
        compile_world(world, tmp_path / "packages", **limits)
    assert not (tmp_path / "packages").exists()


def test_static_validation_precedes_graph_search():
    world = generate_world("keepers_return", 1)
    world["actions"][0]["target_id"] = "missing"
    assert verify_world(world)["status"] == "FAIL_SEMANTIC"
    assert verify_world({})["status"] == "FAIL_SCHEMA"


def test_abstraction_preserves_future_semantics_after_dialogue():
    world = generate_world("keepers_return", 1042)
    before = initial_state(world, "projection")
    npc = next(c for c in world["characters"] if c["start_location"] == before.current_location)
    after, result = reduce_command(
        world,
        before,
        Command(
            command_id="talk",
            session_id="projection",
            expected_state_version=0,
            action_id="talk:" + npc["id"],
            target_id=npc["id"],
        ),
    )
    assert result.accepted and after != before and state_key(after) == state_key(before)
    for original in (before, after):
        end, result = reduce_command(
            world,
            original,
            Command(
                command_id="leave",
                session_id="projection",
                expected_state_version=original.state_version,
                action_id="act_leave_town",
                target_id="loc_harbor",
            ),
        )
        assert result.accepted and end.ending_id == "ending_unresolved"


def rehash_package(path, filename, value):
    raw = json_bytes(value)
    (path / filename).write_bytes(raw)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"][filename] = file_hash(raw)
    if filename == "world.json":
        manifest["world_hash_sha256"] = digest(value)
    manifest["build_id"] = digest({k: v for k, v in manifest.items() if k != "build_id"})
    (path / "manifest.json").write_bytes(json_bytes(manifest))


@pytest.mark.parametrize("filename", ["world.json", "layout.json", "report.json"])
def test_package_tampering_rejected(filename, tmp_path, packages):
    path = tmp_path / "package"
    shutil.copytree(packages["keepers_return"], path)
    (path / filename).write_text("{}")
    with pytest.raises(ValueError, match="integrity"):
        load_package(path)


@pytest.mark.parametrize("filename", ["layout.json", "report.json"])
def test_rehashed_layout_or_forged_proof_rejected(filename, tmp_path, packages):
    path = tmp_path / "package"
    shutil.copytree(packages["keepers_return"], path)
    data = json.loads((path / filename).read_text(encoding="utf-8"))
    if filename == "report.json":
        data["witnesses"]["ending_truth"] = []
    else:
        data["loc_harbor"]["objects"][0]["position"] = [9, 0, 9]
    rehash_package(path, filename, data)
    with pytest.raises(ValueError, match="disagrees|scene plan"):
        load_package(path)


def test_package_path_traversal_and_incomplete_publication_rejected(tmp_path, packages):
    path = tmp_path / "package"
    shutil.copytree(packages["keepers_return"], path)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["../outside.json"] = "0" * 64
    (path / "manifest.json").write_bytes(json_bytes(manifest))
    with pytest.raises(ValueError, match="Unexpected"):
        load_package(path)
    (path / "manifest.json").unlink()
    with pytest.raises(ValueError, match="Missing"):
        load_package(path)


def test_existing_package_never_overwritten(tmp_path):
    path = build("missing_cargo", 7, tmp_path)
    (path / "report.json").write_text("edited")
    with pytest.raises(ValueError, match="refusing to overwrite"):
        build("missing_cargo", 7, tmp_path)
    assert (path / "report.json").read_text() == "edited"


def test_package_asset_path_cannot_override_trusted_registry(tmp_path, packages):
    path = tmp_path / "package"
    shutil.copytree(packages["keepers_return"], path)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    manifest["assets"]["scene_harbor"]["resource"] = "res://../evil.gd"
    manifest["asset_catalog_version"] = digest(manifest["assets"])
    manifest["build_id"] = digest({k: v for k, v in manifest.items() if k != "build_id"})
    (path / "manifest.json").write_bytes(json_bytes(manifest))
    with pytest.raises(ValueError, match="approved registry"):
        load_package(path)


def test_runtime_generated_selection_resume_and_reference_compatibility(tmp_path):
    runtime = Runtime(tmp_path)
    reference = runtime.start(False)
    reference_db = runtime.database
    generated = runtime.start(False, "storm_letters", 1042)
    expected = runtime.active().state.checksum()
    assert generated["world_title"] == PROFILES["storm_letters"]["title"]
    assert runtime.database != reference_db
    assert "Elena" not in generated["objective"]
    assert "truth" not in generated and "clue_graph" not in generated
    selected_path = runtime.database
    runtime.close()
    resumed = Runtime(tmp_path)
    resumed.start(True)
    assert resumed.database == selected_path
    assert resumed.active().state.checksum() == expected
    resumed.start(False, "reference")
    assert resumed.database == reference_db
    assert resumed.world["title"] == reference["world_title"]
    resumed.close()


def test_bad_runtime_selection_keeps_existing_world(tmp_path):
    from fastapi import HTTPException

    runtime = Runtime(tmp_path)
    runtime.start(False)
    before = runtime.active().state
    with pytest.raises(HTTPException):
        runtime.start(False, "unknown")
    assert runtime.active().state == before
    runtime.close()
    (tmp_path / "selected-world.txt").write_text("../../outside")
    with pytest.raises(ValueError, match="selection"):
        Runtime(tmp_path)


def test_incomplete_package_is_never_published(monkeypatch, tmp_path):
    from pathlib import Path

    write = Path.write_bytes

    def failing_write(path, data):
        if path.name == "layout.json":
            raise OSError("simulated full disk")
        return write(path, data)

    monkeypatch.setattr(Path, "write_bytes", failing_write)
    with pytest.raises(OSError, match="full disk"):
        build("false_beacon", 3, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_complete_proof_with_smaller_budget_loads(tmp_path):
    world = generate_world("false_beacon", 7)
    path = compile_world(world, tmp_path, max_states=500, max_depth=40)
    assert load_package(path)[0] == world
