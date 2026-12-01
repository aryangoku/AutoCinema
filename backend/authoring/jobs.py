"""Durable local creator jobs with one active worker and explicit outline review."""

import copy
import json
import re
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from backend.authoring.gateway import Gateway
from backend.authoring.models import Budget, DraftRequest, StoryBible
from backend.authoring.pipeline import Pipeline
from backend.authoring.provider import AuthoringError, Provider, provider_from_environment
from backend.authoring.world import preview
from backend.compiler.package import json_bytes
from backend.engine.models import digest

ACTIVE = {"QUEUED", "DRAFTING", "BUILDING", "CANCELLING"}
PUBLIC = {
    "job_id",
    "status",
    "request",
    "preview",
    "stage",
    "events",
    "usage",
    "error",
    "build_id",
    "provider",
    "model",
    "live",
    "created_at",
}
ProviderFactory = Callable[[], Provider]


class JobManager:
    def __init__(
        self,
        directory: Path,
        output: Path,
        factory: ProviderFactory = provider_from_environment,
        budget: Budget | None = None,
    ) -> None:
        self.directory, self.output, self.factory = directory, output, factory
        self.budget = budget or Budget()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.records: dict[str, dict[str, Any]] = {}
        self.lock = threading.RLock()
        self.worker: threading.Thread | None = None
        self.cancel_event = threading.Event()
        self.closed = False
        for path in sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime)[-100:]:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if record["job_id"] != path.stem or not re.fullmatch("[a-f0-9]{32}", path.stem):
                    continue
                DraftRequest.model_validate(record["request"])
                Budget.model_validate(record["budget"])
                if record["status"] not in ACTIVE | {
                    "AWAITING_REVIEW",
                    "READY",
                    "FAILED",
                    "CANCELLED",
                }:
                    continue
                if not isinstance(record["created_at"], (int, float)):
                    continue
                if not isinstance(record["events"], list):
                    continue
                if record["status"] in {"AWAITING_REVIEW", "READY"}:
                    StoryBible.model_validate(record["bible"])
                if record["status"] in ACTIVE:
                    record.update(
                        status="FAILED",
                        build_id=None,
                        error={
                            "code": "INTERRUPTED",
                            "message": (
                                "The application closed during generation. "
                                "Retry starts a fresh bounded attempt."
                            ),
                        },
                    )
                    self.write(record)
                self.records[path.stem] = record
            except (ValueError, KeyError, TypeError, OSError):
                continue

    def write(self, record: dict[str, Any]) -> None:
        path = self.directory / (record["job_id"] + ".json")
        pending = path.with_suffix(".tmp")
        pending.write_bytes(json_bytes(record))
        pending.replace(path)

    def public(self, record: dict[str, Any]) -> dict[str, Any]:
        return copy.deepcopy({key: value for key, value in record.items() if key in PUBLIC})

    def get(self, job_id: str) -> dict[str, Any]:
        with self.lock:
            if job_id not in self.records:
                raise KeyError("Unknown creator job")
            return self.public(self.records[job_id])

    def latest(self) -> list[dict[str, Any]]:
        with self.lock:
            return [
                self.public(r)
                for r in sorted(self.records.values(), key=lambda r: r["created_at"], reverse=True)[
                    :10
                ]
            ]

    def ensure_idle(self) -> None:
        if self.closed:
            raise AuthoringError("CLOSED", "The creator is shutting down.")
        if self.worker is not None and self.worker.is_alive():
            raise AuthoringError("BUSY", "Another mystery is generating. Wait or cancel it first.")

    def create(self, request: DraftRequest) -> dict[str, Any]:
        with self.lock:
            for record in self.records.values():
                if record["request"]["request_id"] == request.request_id:
                    if record["request"] != request.model_dump():
                        raise AuthoringError(
                            "REQUEST_CONFLICT",
                            "This request ID was already used for another premise.",
                        )
                    return self.public(record)
            self.ensure_idle()
            if len(self.records) >= 100:
                raise AuthoringError(
                    "HISTORY_FULL",
                    (
                        "Creator history is full. "
                        "Archive older local job files before creating another."
                    ),
                )
            job_id = uuid.uuid4().hex
            record = {
                "job_id": job_id,
                "status": "QUEUED",
                "stage": "queued",
                "request": request.model_dump(),
                "budget": self.budget.model_dump(),
                "events": [],
                "usage": None,
                "preview": None,
                "error": None,
                "build_id": None,
                "created_at": time.time(),
                "request_hash": digest(request.model_dump()),
            }
            self.write(record)
            self.records[job_id] = record
            self.launch(job_id, "draft")
            return self.public(record)

    def compile(self, job_id: str) -> dict[str, Any]:
        with self.lock:
            record = self.records[job_id]
            if record["status"] in {"BUILDING", "READY"}:
                return self.public(record)
            if record["status"] != "AWAITING_REVIEW":
                raise AuthoringError(
                    "INVALID_STAGE", "Review a valid outline before building the mystery."
                )
            self.ensure_idle()
            record.update(status="BUILDING", error=None)
            self.write(record)
            self.launch(job_id, "build")
            return self.public(record)

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self.lock:
            record = self.records[job_id]
            if record["status"] in ACTIVE:
                self.cancel_event.set()
                record["status"] = "CANCELLING"
            elif record["status"] == "AWAITING_REVIEW":
                record["status"] = "CANCELLED"
            self.write(record)
            return self.public(record)

    def retry(self, job_id: str, request_id: str) -> dict[str, Any]:
        with self.lock:
            original = self.records[job_id]
            if original["status"] not in {"FAILED", "CANCELLED"}:
                raise AuthoringError(
                    "INVALID_STAGE", "Only a failed or cancelled attempt can be retried."
                )
            request = DraftRequest.model_validate({**original["request"], "request_id": request_id})
            return self.create(request)

    def launch(self, job_id: str, phase: str) -> None:
        self.cancel_event = threading.Event()
        self.worker = threading.Thread(
            target=self.run, args=(job_id, phase, self.cancel_event), daemon=True
        )
        self.worker.start()

    def run(self, job_id: str, phase: str, cancel: threading.Event) -> None:
        gateway: Gateway | None = None
        with self.lock:
            record = self.records[job_id]
            record["status"] = "DRAFTING" if phase == "draft" else "BUILDING"
            self.write(record)
        try:
            provider = self.factory()
            with self.lock:
                record.update(provider=provider.name, model=provider.model, live=provider.live)
                record.setdefault("provider_identities", {})[phase] = provider.identity
            gateway = Gateway(
                provider,
                Budget.model_validate(record["budget"]),
                self.directory / "cache",
                cancel,
                record.get("usage"),
            )

            def emit(stage: str, message: str, details: dict[str, Any]) -> None:
                with self.lock:
                    record["stage"] = stage
                    record["events"].append(
                        {
                            "seq": len(record["events"]) + 1,
                            "stage": stage,
                            "message": message,
                            "details": details,
                        }
                    )
                    record["usage"] = gateway.ledger.snapshot()
                    self.write(record)

            pipeline = Pipeline(gateway, emit)
            request = DraftRequest.model_validate(record["request"])
            if phase == "draft":
                bible = pipeline.draft(request)
                with self.lock:
                    record.update(
                        bible=bible.model_dump(), preview=preview(bible), status="AWAITING_REVIEW"
                    )
            else:
                bible = StoryBible.model_validate(record["bible"])
                package, plan = pipeline.build(request, bible, self.output)
                with self.lock:
                    record.update(plan=plan.model_dump(), build_id=package.name, status="READY")
            if cancel.is_set():
                raise AuthoringError("CANCELLED", "Generation cancelled.")
        except AuthoringError as exc:
            with self.lock:
                record.update(
                    status="CANCELLED" if exc.code == "CANCELLED" else "FAILED",
                    error={"code": exc.code, "message": exc.message},
                    build_id=None,
                )
        except Exception:
            # Do not echo provider bodies, private truth, file paths or credentials to the UI.
            with self.lock:
                record.update(
                    status="FAILED",
                    error={
                        "code": "BUILD_ERROR",
                        "message": (
                            "The build could not finish. "
                            "Your existing games are unchanged; retry this draft."
                        ),
                    },
                    build_id=None,
                )
        finally:
            with self.lock:
                if gateway is not None:
                    record["usage"] = gateway.ledger.snapshot()
                self.write(record)

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.cancel_event.set()
            worker = self.worker
        if worker is not None:
            worker.join(timeout=2)
