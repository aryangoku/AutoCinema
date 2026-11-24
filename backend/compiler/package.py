"""Content-addressed, atomically published packages with a verified scene plan."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from jsonschema import Draft202012Validator

from backend.compiler.generator import GENERATOR_VERSION, ROOT, generate_world
from backend.compiler.layout import scene_plan
from backend.compiler.verification import verify_world
from backend.engine.models import digest
from backend.runtime.assets import asset_catalog

COMPILER_VERSION = "1.0.0"
PAYLOAD_FILES = {"world.json", "layout.json", "report.json"}


class BuildRejected(ValueError):
    def __init__(self, report: dict[str, Any]) -> None:
        self.report = report
        super().__init__(
            f"Build rejected: {report['status']} ({report.get('reason', 'see issues')})"
        )


def json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode("utf-8")


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def assets_for(world: dict[str, Any]) -> dict[str, Any]:
    registry = asset_catalog()
    assets = {}
    for asset in world["asset_manifest"]:
        entry = registry.get(asset["asset_id"])
        if not entry or entry["kind"] != asset["kind"]:
            raise ValueError("World requires an unapproved asset")
        resource = ROOT / "game" / entry["resource"].removeprefix("res://")
        assets[asset["asset_id"]] = {**entry, "sha256": file_hash(resource.read_bytes())}
    return assets


def compile_world(
    world: dict[str, Any], output: Path, *, max_states: int = 8000, max_depth: int = 100
) -> Path:
    report = verify_world(world, max_states=max_states, max_depth=max_depth)
    if report["status"] != "PASS":
        raise BuildRejected(report)
    try:
        layout = scene_plan(world)
        assets = assets_for(world)
    except ValueError as exc:
        raise BuildRejected({"status": "FAIL_SCENE", "reason": str(exc)}) from exc
    report.update(
        compiler_version=COMPILER_VERSION,
        generator_version=GENERATOR_VERSION,
        world_hash_sha256=digest(world),
        physical_navigation="Requires Godot smoke or manual playtest",
    )
    payloads = {
        "world.json": json_bytes(world),
        "layout.json": json_bytes(layout),
        "report.json": json_bytes(report),
    }
    manifest = {
        "world_id": world["world_id"],
        "world_schema_version": world["schema_version"],
        "world_hash_sha256": digest(world),
        "compiler_version": COMPILER_VERSION,
        "asset_catalog_version": digest(assets),
        "assets": assets,
        "required_asset_ids": sorted(assets),
        "test_report_file": "report.json",
        "files": {name: file_hash(data) for name, data in payloads.items()},
    }
    manifest["build_id"] = digest(manifest)
    payloads["manifest.json"] = json_bytes(manifest)
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    destination = output / str(manifest["build_id"])
    if destination.exists():
        if any((destination / name).read_bytes() != data for name, data in payloads.items()):
            raise ValueError("Existing immutable package differs; refusing to overwrite")
        return destination
    with TemporaryDirectory(prefix=".building-", dir=output) as temporary:
        stage = Path(temporary) / "package"
        stage.mkdir()
        for name, data in payloads.items():
            (stage / name).write_bytes(data)
        # Publish only a fully populated directory. Never replace an existing package.
        stage.rename(destination)
    return destination


def build(template: str, seed: int, output: Path) -> Path:
    return compile_world(generate_world(template, seed), output)


def load_package(directory: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    directory = directory.resolve()

    def read(name: str) -> bytes:
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError(f"Missing, oversized or linked package file: {name}")
        return path.read_bytes()

    try:
        manifest = json.loads(read("manifest.json"))
        schema = json.loads((ROOT / "schemas/build_manifest.schema.json").read_text())
        errors = list(Draft202012Validator(schema).iter_errors(manifest))
        if errors:
            raise ValueError("Invalid package manifest")
        if manifest["compiler_version"] != COMPILER_VERSION:
            raise ValueError("Unsupported compiler version")
        if set(manifest["files"]) != PAYLOAD_FILES or manifest["test_report_file"] != "report.json":
            raise ValueError("Unexpected package files")
        if digest({k: v for k, v in manifest.items() if k != "build_id"}) != manifest["build_id"]:
            raise ValueError("Package build ID does not match its contents")
        payload = {}
        for name in sorted(PAYLOAD_FILES):
            raw = read(name)
            if file_hash(raw) != manifest["files"][name]:
                raise ValueError(f"Package integrity check failed: {name}")
            payload[name] = json.loads(raw)
        world = payload["world.json"]
        if (
            digest(world) != manifest["world_hash_sha256"]
            or world["world_id"] != manifest["world_id"]
            or world["schema_version"] != manifest["world_schema_version"]
        ):
            raise ValueError("World identity mismatch")
        # Reports are not signatures: recheck even a consistently rehashed edited package.
        proof = verify_world(world)
        if proof["status"] != "PASS":
            raise ValueError("Package world failed reachability verification")
        report = payload["report.json"]
        if not isinstance(report, dict) or any(
            report.get(key) != value for key, value in proof.items() if key != "limits"
        ):
            raise ValueError("Stored build report disagrees with verification")
        if (
            report.get("world_hash_sha256") != digest(world)
            or report.get("compiler_version") != COMPILER_VERSION
            or report.get("generator_version") != GENERATOR_VERSION
        ):
            raise ValueError("Stored report identity mismatch")
        assets = assets_for(world)
        if (
            assets != manifest["assets"]
            or sorted(assets) != manifest["required_asset_ids"]
            or digest(assets) != manifest["asset_catalog_version"]
        ):
            raise ValueError("Package assets differ from the installed approved registry")
        if payload["layout.json"] != scene_plan(world):
            raise ValueError("Package scene plan differs from the approved coastal layout")
        return world, payload["layout.json"], report
    except (KeyError, TypeError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Unreadable or malformed world package") from exc
