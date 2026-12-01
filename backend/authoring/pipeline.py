"""Draft -> frozen truth -> evidence -> local repair -> verified WorldIR package."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from pydantic import ValidationError

from backend.authoring.gateway import Gateway
from backend.authoring.models import DraftRequest, EvidencePlan, StoryBible, StoryDraft
from backend.authoring.provider import AuthoringError
from backend.authoring.world import FACTS, assemble, graph_issues
from backend.compiler.package import BuildRejected, compile_world

EventSink = Callable[[str, str, dict[str, Any]], None]
DRAFT_TASK = (
    "Draft a concise StoryDraft. If the premise cannot fit the coastal kit, return "
    "status unsupported, a reason, and bible null. Otherwise status ok, reason empty, "
    "and a complete bible. Keep the premise's central mystery. The confidant must "
    "be the person responsible for, or knowingly involved in, the secret truth. "
    "Give all three characters distinct names. Connect a shipping record, fresh "
    "power cable, private journal and archival note to the truth. The key opens "
    "the lighthouse; the journal is inside. Public logline must not reveal the solution. "
    "Use 3 short timeline entries and keep every text field concise. "
    "Use real personal names, NEVER role names like Dockhand or Archivist. "
    "The secret_truth MUST name the confidant by their exact personal name, explaining "
    "what they did and why. Use these same names throughout. No off-screen suspects. "
    "The investigator finds the key OUTSIDE the locked tower; never inside the journal. "
    "Cable is fixed to lighthouse wiring on its grounds, never on a boat. "
    "Do not invent extra clue locations or a need for extra characters. "
    "limitations describes missing gameplay features only (e.g. no sailing), "
    "never plot facts or the solution. An empty limitations array is valid."
)
EVIDENCE_TASK = (
    "Design EvidencePlan using the frozen bible. Do not change its truth, timeline "
    "or people. Each clue has name, text and requires. A manifest is a shipping record; "
    "a cable is recently installed lighthouse wiring; journal is a private written "
    "record inside the locked tower; archive is a public historical record. Give "
    "concrete evidence for the same solution, not four copies of the solution. "
    "The key is already placed safely by the compiler. Prefer requires=[] for "
    "independently readable evidence. No clue may require itself or form a cycle. "
    "The manifest, cable and journal together unlock the confidant's confession; "
    "the archive is supplementary evidence. "
    "Use exact personal names from the bible. Cable evidence is physically "
    "on lighthouse grounds, journal inside the tower. Other documents are stored "
    "in public town rooms; do not say the player must go elsewhere. Each text is "
    "the actual short text/observation the player reads, never a generic summary. "
    "Include specific dates, signatures or marks that support the frozen truth."
)


def schema_issues(error: ValidationError) -> list[dict[str, Any]]:
    return [
        {"code": item["type"], "path": ".".join(map(str, item["loc"])), "message": item["msg"]}
        for item in error.errors(include_input=False, include_context=False, include_url=False)
    ]


class Pipeline:
    def __init__(self, gateway: Gateway, emit: EventSink) -> None:
        self.gateway, self.emit = gateway, emit

    def checkpoint(self) -> None:
        if self.gateway.cancel.is_set():
            raise AuthoringError("CANCELLED", "Generation cancelled.")
        if self.gateway.ledger.remaining() <= 0:
            raise AuthoringError("BUDGET_EXHAUSTED", "Generation exceeded its time budget.")

    def draft(self, request: DraftRequest) -> StoryBible:
        self.checkpoint()
        context: dict[str, Any] = {
            "premise": request.premise.strip(),
            "tone": request.tone,
            "seed": request.seed,
        }
        schema = StoryDraft.model_json_schema()
        key = self.gateway.key(DRAFT_TASK, schema, context)
        candidate = self.gateway.cached(key)
        if candidate is not None:
            try:
                result = self.validate_draft(StoryDraft.model_validate(candidate))
                self.gateway.ledger.data["cache_hits"] += 1
                self.emit("outline", "Reused a validated outline.", {"cache_hit": True})
                return result
            except (ValidationError, AuthoringError):
                pass
        for attempt in range(3):
            self.checkpoint()
            self.emit(
                "outline",
                "Drafting the mystery outline." if not attempt else "Repairing the outline.",
                {"attempt": attempt + 1},
            )
            raw = self.gateway.request(DRAFT_TASK, schema, context, request.seed)
            try:
                draft = StoryDraft.model_validate_json(raw)
                bible = self.validate_draft(draft)
            except ValidationError as exc:
                issues = schema_issues(exc)
            except AuthoringError as exc:
                if exc.code == "UNSUPPORTED_PREMISE":
                    raise
                issues = [{"code": exc.code, "message": exc.message}]
            else:
                self.gateway.save_cache(key, draft.model_dump())
                self.emit("outline_ready", "Outline ready for review.", {})
                return bible
            self.emit(
                "validation_failed", "The outline needs a structural repair.", {"issues": issues}
            )
            context = {**context, "validation_errors": issues, "previous_candidate": raw[:6000]}
        raise AuthoringError(
            "REPAIR_LIMIT", "The outline did not pass validation after two repairs."
        )

    @staticmethod
    def validate_draft(draft: StoryDraft) -> StoryBible:
        if draft.status == "unsupported":
            raise AuthoringError(
                "UNSUPPORTED_PREMISE",
                draft.reason or "Revise this premise to fit a small coastal mystery.",
            )
        if draft.bible is None:
            raise AuthoringError(
                "MISSING_BIBLE", "An accepted premise requires a complete story bible."
            )
        names = [c["name"].strip().casefold() for c in draft.bible.characters.model_dump().values()]
        if len(set(names)) != 3:
            raise AuthoringError("DUPLICATE_NAMES", "Give the three characters distinct names.")
        placeholders = {"dockhand", "archivist", "confidant", "keeper", "unknown"}
        if any(name in placeholders for name in names):
            raise AuthoringError("ROLE_NAME", "Use personal names instead of role labels.")
        if names[0] not in draft.bible.secret_truth.casefold():
            raise AuthoringError("UNNAMED_CONFIDANT", "The frozen truth must name the confidant.")
        return draft.bible

    def build(
        self, request: DraftRequest, bible: StoryBible, output: Path
    ) -> tuple[Path, EvidencePlan]:
        self.checkpoint()
        context: dict[str, Any] = {"bible": bible.model_dump(), "seed": request.seed}
        schema = EvidencePlan.model_json_schema()
        key = self.gateway.key(EVIDENCE_TASK, schema, context)
        cached = self.gateway.cached(key)
        plan: EvidencePlan | None = None
        if cached is not None:
            try:
                candidate = EvidencePlan.model_validate(cached)
                if not graph_issues(bible, candidate, request.seed):
                    plan = candidate
                    self.gateway.ledger.data["cache_hits"] += 1
                    self.emit("evidence", "Reused a validated evidence graph.", {"cache_hit": True})
            except ValidationError:
                pass
        if plan is None:
            plan = self.evidence(request, bible, schema, context)
            self.gateway.save_cache(key, plan.model_dump())
        self.checkpoint()
        self.emit("verification", "Testing every ending and checking for dead ends.", {})
        world = assemble(bible, plan, request.seed)
        try:
            package = compile_world(world, output)
        except BuildRejected as exc:
            self.emit(
                "validation_failed",
                "The compiled world failed validation.",
                {"status": exc.report["status"]},
            )
            raise AuthoringError(
                "WORLD_REJECTED", "The world did not pass the compiler's publication gates."
            ) from exc
        self.checkpoint()
        self.emit("ready", "Your mystery is ready to play.", {"build_id": package.name})
        return package, plan

    def evidence(
        self,
        request: DraftRequest,
        bible: StoryBible,
        schema: dict[str, Any],
        context: dict[str, Any],
    ) -> EvidencePlan:
        plan: EvidencePlan | None = None
        issues: list[dict[str, Any]] = []
        raw = ""
        for attempt in range(3):
            self.checkpoint()
            if plan is not None:
                self.emit(
                    "repair",
                    "Repairing blocked evidence dependencies.",
                    {"attempt": attempt, "issues": issues},
                )
                plan = self.repair_graph(request, plan, issues)
            else:
                self.emit("evidence", "Designing the evidence trail.", {"attempt": attempt + 1})
                repair = (
                    {"validation_errors": issues, "previous_candidate": raw[:6000]}
                    if attempt
                    else {}
                )
                raw = self.gateway.request(
                    EVIDENCE_TASK, schema, {**context, **repair}, request.seed
                )
                try:
                    plan = EvidencePlan.model_validate_json(raw)
                except ValidationError as exc:
                    issues = schema_issues(exc)
                    self.emit(
                        "validation_failed",
                        "The evidence output needs a schema repair.",
                        {"issues": issues},
                    )
                    continue
            issues = graph_issues(bible, plan, request.seed)
            if not issues:
                return plan
            self.emit(
                "validation_failed", "A required evidence route is blocked.", {"issues": issues}
            )
        raise AuthoringError(
            "REPAIR_LIMIT", "The evidence graph remained invalid after two repairs."
        )

    def repair_graph(
        self, request: DraftRequest, plan: EvidencePlan, issues: list[dict[str, Any]]
    ) -> EvidencePlan:
        fields = sorted({field for issue in issues for field in issue.get("fields", [])})
        patch_schema = {
            "type": "object",
            "additionalProperties": False,
            "required": fields,
            "properties": {
                field: {
                    "type": "array",
                    "maxItems": 4,
                    "uniqueItems": True,
                    "items": {"enum": list(FACTS)},
                }
                for field in fields
            },
        }
        context = {
            "diagnostics": issues,
            "existing_dependencies": {
                role: clue["requires"] for role, clue in plan.model_dump().items()
            },
            "instruction": (
                "Only return corrected dependency arrays for the listed fields. "
                "Remove circular or self dependencies. Empty arrays are allowed. "
                "Text, truth, names and IDs are frozen."
            ),
        }
        raw = self.gateway.request(
            "Repair only the failing evidence dependency arrays.",
            patch_schema,
            context,
            request.seed,
        )
        try:
            patch = json.loads(raw)
            if list(Draft202012Validator(patch_schema).iter_errors(patch)):
                raise ValueError("Invalid repair fields")
        except ValueError as exc:
            raise AuthoringError(
                "INVALID_REPAIR", "The model tried to change fields outside the allowed repair."
            ) from exc
        values = plan.model_dump()
        for field in fields:
            values[field]["requires"] = patch[field]
        return EvidencePlan.model_validate(values)
