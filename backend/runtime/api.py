"""Private, loopback-only controller. World truth never crosses the player API."""

import hmac
import json
import math
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from backend.authoring.jobs import JobManager, ProviderFactory
from backend.authoring.models import DraftRequest
from backend.authoring.provider import AuthoringError, provider_from_environment
from backend.compiler.generator import PROFILES
from backend.compiler.package import build, compile_world, load_package
from backend.dialogue.policy import context_for, topics
from backend.dialogue.service import DialogueRequest, DialogueService
from backend.engine import Command, GameEngine
from backend.engine.models import digest
from backend.engine.reducer import predicate
from backend.engine.service import SaveError
from backend.runtime.assets import asset_catalog as asset_catalog

ROOT = Path(__file__).resolve().parents[2]


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume: bool = False
    template: str | None = None
    build_id: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    seed: int = Field(default=1042, ge=0, le=2147483647, strict=True)


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x: float = Field(ge=-9, le=9)
    z: float = Field(ge=-9, le=9)
    location_id: str


class Runtime:
    def __init__(
        self,
        directory: Path,
        package: Path | None = None,
        authoring_factory: ProviderFactory = provider_from_environment,
        dialogue_factory: ProviderFactory = provider_from_environment,
    ) -> None:
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.selection = directory / "selected-world.txt"
        self.registry = asset_catalog()
        self.package_id = "reference"
        if package is not None:
            world, _, _ = load_package(package)
            package = compile_world(world, directory / "worlds")
        elif self.selection.is_file():
            selected = self.selection.read_text().strip()
            if selected != "reference":
                if len(selected) != 64 or any(c not in "0123456789abcdef" for c in selected):
                    raise ValueError("Invalid saved world selection")
                package = directory / "worlds" / selected
        self.world, self.layout = self.source(package)
        if package is not None:
            self.package_id = package.name
        self.database, self.last_session = self.save_paths(self.world, self.package_id)
        self.engine: GameEngine | None = None
        self.position = (0.0, 6.0)
        self.last_move = time.monotonic()
        self.creator = JobManager(directory / "creator", directory / "worlds", authoring_factory)
        self.dialogue = DialogueService(
            directory,
            dialogue_factory,
            enabled=os.environ.get("AUTOCINEMA_DIALOGUE", "off") == "ollama",
        )

    def source(self, package: Path | None) -> tuple[dict[str, Any], dict[str, Any]]:
        if package is not None:
            world, layout, _ = load_package(package)
        else:
            world = json.loads(
                (ROOT / "examples/blackwater_harbor.json").read_text(encoding="utf-8")
            )
            layout = json.loads((ROOT / "game/assets/layout.json").read_text())
        for entry in world["asset_manifest"]:
            if (
                entry["asset_id"] not in self.registry
                or self.registry[entry["asset_id"]]["kind"] != entry["kind"]
            ):
                raise ValueError("World asset is not in the trusted registry")
        return world, layout

    def save_paths(self, world: dict[str, Any], package_id: str) -> tuple[Path, Path]:
        directory = (
            self.directory
            if package_id == "reference"
            else self.directory / "sessions" / digest(world)
        )
        directory.mkdir(parents=True, exist_ok=True)
        return directory / "desktop.sqlite3", directory / "desktop-session.txt"

    def active(self) -> GameEngine:
        if self.engine is None:
            raise HTTPException(409, "Start or continue a mystery first")
        return self.engine

    def start(
        self,
        resume: bool,
        template: str | None = None,
        seed: int = 1042,
        build_id: str | None = None,
    ) -> dict[str, Any]:
        if (resume and (template is not None or build_id is not None)) or (
            template is not None and build_id is not None
        ):
            raise HTTPException(422, "Continue uses the last selected world")
        world, layout, package_id = self.world, self.layout, self.package_id
        if build_id is not None:
            if len(build_id) != 64 or any(c not in "0123456789abcdef" for c in build_id):
                raise HTTPException(422, "Invalid world build ID")
            world, layout = self.source(self.directory / "worlds" / build_id)
            package_id = build_id
        if template is not None:
            if template != "reference" and template not in PROFILES:
                raise HTTPException(422, "Unknown mystery template")
            package = (
                None
                if template == "reference"
                else build(template, seed, self.directory / "worlds")
            )
            world, layout = self.source(package)
            package_id = package.name if package else "reference"
        database, last_session = self.save_paths(world, package_id)
        if resume:
            if not last_session.is_file():
                raise HTTPException(404, "No saved mystery yet")
            engine = GameEngine.load(world, database, last_session.read_text().strip())
        else:
            engine = GameEngine(world, database)
        try:
            pending = last_session.with_suffix(".tmp")
            pending.write_text(engine.session_id)
            pending.replace(last_session)
            pending = self.selection.with_suffix(".tmp")
            pending.write_text(package_id)
            pending.replace(self.selection)
        except OSError:
            engine.close()
            raise
        if self.engine is not None:
            self.engine.close()
        self.world, self.layout, self.package_id = world, layout, package_id
        self.database, self.last_session = database, last_session
        self.engine = engine
        self.reset_pose()
        return self.view()

    def objective(self) -> str:
        state = self.active().state
        if state.ending_id:
            return "Investigation concluded"
        locations = {loc["id"]: loc["name"] for loc in self.world["locations"]}
        # Public action labels only: no undiscovered fact text or private character goals.
        priority = ("finish", "present", "inspect", "take", "unlock", "read")
        for verb in priority:
            for action in self.world["actions"]:
                if action["verb"] != verb or action["id"] in state.interactions_seen:
                    continue
                if all(predicate(p, state) for p in action["preconditions"]):
                    return str(action["label"] + " - " + locations[action["location_id"]])
        return "Explore the town and compare the evidence in your journal."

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
        view["furniture"] = self.layout[view["location"]["id"]].get("furniture", [])
        view["objective"] = self.objective()
        view["world_title"] = self.world["title"]
        view["world_logline"] = self.world["logline"]
        view["world_seed"] = self.world["seed"]
        view["testimony"] = self.dialogue.history(engine.session_id)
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

    def dialogue_check(self, session_id: str, version: int, npc_id: str) -> None:
        state = self.active().state
        if state.session_id != session_id or state.state_version != version:
            raise HTTPException(409, "The investigation changed. Reopen the conversation.")
        if state.ending_id or state.npc_locations.get(npc_id) != state.current_location:
            raise HTTPException(409, "This character is not available here.")
        obj = next((o for o in self.objects() if o["id"] == npc_id), None)
        if obj is None:
            raise HTTPException(404, "Character not found")
        x, _, z = obj["position"]
        if math.dist(self.position, (x, z)) > 3.4 or self.blocked(self.position, (x, z), npc_id):
            raise HTTPException(409, "Move closer with a clear view to talk.")

    def close(self) -> None:
        self.dialogue.close()
        self.creator.close()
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

    @app.exception_handler(AuthoringError)
    async def authoring_error(request: Request, exc: AuthoringError) -> JSONResponse:
        status = 409 if exc.code in {"BUSY", "REQUEST_CONFLICT", "INVALID_STAGE"} else 422
        return JSONResponse({"detail": exc.message, "code": exc.code}, status_code=status)

    def creator_job(job_id: str) -> dict[str, Any]:
        try:
            return runtime.creator.get(job_id)
        except KeyError as exc:
            raise HTTPException(404, "Creator job not found") from exc

    @app.get("/creator/jobs")
    async def creator_jobs() -> dict[str, Any]:
        return {"jobs": runtime.creator.latest()}

    @app.post("/creator/jobs", status_code=202)
    async def creator_draft(body: DraftRequest) -> dict[str, Any]:
        return runtime.creator.create(body)

    @app.get("/creator/jobs/{job_id}")
    async def creator_status(job_id: str) -> dict[str, Any]:
        return creator_job(job_id)

    @app.post("/creator/jobs/{job_id}/compile", status_code=202)
    async def creator_compile(job_id: str) -> dict[str, Any]:
        creator_job(job_id)
        return runtime.creator.compile(job_id)

    @app.post("/creator/jobs/{job_id}/cancel")
    async def creator_cancel(job_id: str) -> dict[str, Any]:
        creator_job(job_id)
        return runtime.creator.cancel(job_id)

    class Retry(BaseModel):
        model_config = ConfigDict(extra="forbid")
        request_id: str = Field(pattern="^[a-f0-9]{32}$")

    @app.post("/creator/jobs/{job_id}/retry", status_code=202)
    async def creator_retry(job_id: str, body: Retry) -> dict[str, Any]:
        creator_job(job_id)
        return runtime.creator.retry(job_id, body.request_id)

    @app.post("/dialogue/topics")
    async def conversation_topics(body: DialogueRequest) -> dict[str, Any]:
        runtime.dialogue_check(body.session_id, body.expected_state_version, body.npc_id)
        state = runtime.active().state
        npc = next(c for c in runtime.world["characters"] if c["id"] == body.npc_id)
        return {
            "speaker": npc["name"],
            "topics": topics(runtime.world, state, body.npc_id),
            "history": runtime.dialogue.history(state.session_id, body.npc_id, 6),
            "adaptation_enabled": runtime.dialogue.enabled,
        }

    @app.post("/dialogue")
    async def conversation(body: DialogueRequest) -> dict[str, Any]:
        runtime.dialogue_check(body.session_id, body.expected_state_version, body.npc_id)
        try:
            context = context_for(runtime.world, runtime.active().state, body.npc_id, body.topic)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return runtime.dialogue.submit(body, context)

    @app.get("/dialogue/turns/{turn_id}")
    async def conversation_turn(turn_id: str) -> dict[str, Any]:
        try:
            original, reply = runtime.dialogue.record(turn_id)
        except KeyError as exc:
            raise HTTPException(404, "Conversation not found") from exc
        runtime.dialogue_check(
            original.session_id, original.expected_state_version, original.npc_id
        )
        return reply

    @app.get("/status")
    async def status() -> dict[str, bool]:
        return {"ready": True, "can_resume": runtime.last_session.is_file()}

    @app.post("/start")
    async def start(body: Start) -> dict[str, Any]:
        try:
            return runtime.start(body.resume, body.template, body.seed, body.build_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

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
