"""Private, loopback-only controller. World truth never crosses the player API."""

import hmac
import json
import math
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from backend.engine import Command, GameEngine
from backend.engine.service import SaveError

ROOT = Path(__file__).resolve().parents[2]


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume: bool = False


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x: float = Field(ge=-9, le=9)
    z: float = Field(ge=-9, le=9)
    location_id: str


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


class Runtime:
    def __init__(self, directory: Path) -> None:
        self.world = json.loads(
            (ROOT / "examples/blackwater_harbor.json").read_text(encoding="utf-8")
        )
        self.registry = asset_catalog()
        for entry in self.world["asset_manifest"]:
            if (
                entry["asset_id"] not in self.registry
                or self.registry[entry["asset_id"]]["kind"] != entry["kind"]
            ):
                raise ValueError("World asset is not in the trusted registry")
        self.layout = json.loads((ROOT / "game/assets/layout.json").read_text())
        directory.mkdir(parents=True, exist_ok=True)
        self.database = directory / "desktop.sqlite3"
        self.last_session = directory / "desktop-session.txt"
        self.engine: GameEngine | None = None
        self.position = (0.0, 6.0)
        self.last_move = time.monotonic()

    def active(self) -> GameEngine:
        if self.engine is None:
            raise HTTPException(409, "Start or continue a mystery first")
        return self.engine

    def start(self, resume: bool) -> dict[str, Any]:
        if resume:
            if not self.last_session.is_file():
                raise HTTPException(404, "No saved mystery yet")
            engine = GameEngine.load(
                self.world, self.database, self.last_session.read_text().strip()
            )
        else:
            engine = GameEngine(self.world, self.database)
        if self.engine is not None:
            self.engine.close()
        self.engine = engine
        pending = self.last_session.with_suffix(".tmp")
        pending.write_text(engine.session_id)
        pending.replace(self.last_session)
        self.reset_pose()
        return self.view()

    def reset_pose(self) -> None:
        self.position = (0.0, 6.0)
        self.last_move = time.monotonic()

    def objects(self) -> list[dict[str, Any]]:
        state = self.active().state
        return [
            o
            for o in self.layout[state.current_location]["objects"]
            if o["id"] not in state.player_inventory
        ]

    def view(self) -> dict[str, Any]:
        engine = self.active()
        view = engine.player_view()
        view["commands"] = engine.available_commands()
        view["objects"] = self.objects()
        view["prefab_id"] = self.layout[view["location"]["id"]]["prefab_id"]
        view["position"] = list(self.position)
        view["inventory"] = [i["name"] for i in self.world["items"] if i["id"] in view["inventory"]]
        view["doors"] = engine.state.doors
        if view["ending_id"]:
            ending = next(e for e in self.world["endings"] if e["id"] == view["ending_id"])
            view["ending"] = {key: ending[key] for key in ("name", "summary")}
        return view

    def move(self, move: Move) -> bool:
        state = self.active().state
        now = time.monotonic()
        if state.ending_id or move.location_id != state.current_location:
            return False
        # A bounded movement budget and static geometry check run on the authority.
        budget = min(1.8, (now - self.last_move) * 5.5 + 0.3)
        candidate = (move.x, move.z)
        if math.dist(self.position, candidate) > budget or self.blocked(self.position, candidate):
            return False
        self.position = candidate
        self.last_move = now
        return True

    def blocked(
        self, start: tuple[float, float], end: tuple[float, float], target: str = ""
    ) -> bool:
        dx, dz = end[0] - start[0], end[1] - start[1]
        length = dx * dx + dz * dz
        for obj in self.objects():
            if obj["id"] == target:
                continue
            x, _, z = obj["position"]
            t = (
                max(0.0, min(1.0, ((x - start[0]) * dx + (z - start[1]) * dz) / length))
                if length
                else 0.0
            )
            if math.hypot(start[0] + t * dx - x, start[1] + t * dz - z) < 0.85:
                return True
        location = self.active().state.current_location
        for furniture in self.layout[location].get("furniture", []):
            x, _, z = furniture["position"]
            t = (
                max(0.0, min(1.0, ((x - start[0]) * dx + (z - start[1]) * dz) / length))
                if length
                else 0.0
            )
            if math.hypot(start[0] + t * dx - x, start[1] + t * dz - z) < furniture["radius"] + 0.3:
                return True
        return False

    def dispatch(self, command: Command) -> dict[str, Any]:
        engine = self.active()
        # Exact retries may return their committed result after travel or item removal.
        prior = next(
            (event for event in engine.events if event.command_id == command.command_id), None
        )
        if prior is None:
            obj = next((o for o in self.objects() if o["id"] == command.target_id), None)
            if obj is None:
                return {"ok": False, "message": "Target is not here", "view": self.view()}
            x, _, z = obj["position"]
            if math.dist(self.position, (x, z)) > 3.4 or self.blocked(
                self.position, (x, z), obj["id"]
            ):
                return {
                    "ok": False,
                    "message": "Move closer with a clear view",
                    "view": self.view(),
                }
        before = engine.state.current_location
        result = engine.dispatch(command)
        if engine.state.current_location != before:
            self.reset_pose()
        return {
            "ok": result.accepted,
            "message": result.dialogue or result.code.replace("_", " "),
            "view": self.view(),
        }

    def close(self) -> None:
        if self.engine:
            self.engine.close()
            self.engine = None


def create_app(runtime: Runtime, token: str) -> FastAPI:
    if len(token) < 32:
        raise ValueError("A strong launcher token is required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def authorize(request: Request, call_next: Any) -> Any:
        origin = request.headers.get("origin")
        if origin or request.url.hostname not in ("127.0.0.1", "localhost"):
            return JSONResponse({"detail": "Origin or host rejected"}, status_code=403)
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied, "Bearer " + token):
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        try:
            return await call_next(request)
        except (SaveError, sqlite3.Error, OSError):
            return JSONResponse({"detail": "Could not read or update this save"}, status_code=503)

    @app.get("/status")
    async def status() -> dict[str, bool]:
        return {"ready": True, "can_resume": runtime.last_session.is_file()}

    @app.post("/start")
    async def start(body: Start) -> dict[str, Any]:
        return runtime.start(body.resume)

    @app.get("/state")
    async def state() -> dict[str, Any]:
        return runtime.view()

    @app.post("/move")
    async def move(body: Move) -> dict[str, Any]:
        return {"ok": runtime.move(body), "position": list(runtime.position)}

    @app.post("/command")
    async def command(body: Command) -> dict[str, Any]:
        return runtime.dispatch(body)

    @app.post("/save")
    async def save() -> dict[str, str]:
        runtime.active().save()
        return {"message": "Progress saved"}

    return app
