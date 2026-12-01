"""Generate an original mystery locally and publish only a verified package."""

import argparse
import json
import sys
import threading
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.authoring.gateway import Gateway  # noqa: E402
from backend.authoring.models import Budget, DraftRequest  # noqa: E402
from backend.authoring.pipeline import Pipeline  # noqa: E402
from backend.authoring.provider import AuthoringError, provider_from_environment  # noqa: E402
from backend.authoring.world import preview  # noqa: E402
from backend.compiler.package import json_bytes  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--premise")
    source.add_argument("--premise-file", type=Path)
    parser.add_argument("--seed", type=int, default=1042)
    parser.add_argument(
        "--tone",
        choices=["grounded cinematic", "quiet suspense", "coastal noir"],
        default="grounded cinematic",
    )
    parser.add_argument("--outline-only", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("generated/authoring-cli"))
    args = parser.parse_args()
    premise = args.premise_file.read_text(encoding="utf-8") if args.premise_file else args.premise
    request = DraftRequest(
        request_id=uuid.uuid4().hex, premise=premise, seed=args.seed, tone=args.tone
    )
    events: list[dict[str, Any]] = []

    def emit(stage: str, message: str, details: dict[str, Any]) -> None:
        events.append({"stage": stage, "message": message, "details": details})
        print(message, flush=True)

    gateway: Gateway | None = None
    record: dict[str, Any] = {"request": request.model_dump()}
    try:
        provider = provider_from_environment()
        gateway = Gateway(provider, Budget(), args.output / "cache", threading.Event())
        record.update(
            provider=provider.name,
            model=provider.model,
            identity=provider.identity,
            live=provider.live,
        )
        pipeline = Pipeline(gateway, emit)
        bible = pipeline.draft(request)
        record["bible"] = bible.model_dump()
        print(json.dumps(preview(bible), ensure_ascii=False, indent=2), flush=True)
        if args.outline_only:
            record["status"] = "AWAITING_REVIEW"
        else:
            package, plan = pipeline.build(request, bible, args.output / "worlds")
            record.update(status="READY", build_id=package.name, plan=plan.model_dump())
            print(f'Play: python tools/launch_game.py --package "{package.resolve()}"', flush=True)
    except AuthoringError as exc:
        record.update(status="FAILED", error={"code": exc.code, "message": exc.message})
        print(f"{exc.code}: {exc.message}", file=sys.stderr)
    record.update(events=events, usage=gateway.ledger.snapshot() if gateway else None)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / (request.request_id + ".json")).write_bytes(json_bytes(record))
    return 1 if record["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
