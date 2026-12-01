"""Evaluate original premises against a real provider; record failures without substitution."""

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
from backend.compiler.package import json_bytes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cases", type=Path, default=ROOT / "examples/authoring_eval_premises.json"
    )
    parser.add_argument("--output", type=Path, default=ROOT / "generated/authoring-evaluation")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    provider = provider_from_environment()
    if not provider.live:
        raise SystemExit("Acceptance evaluation requires a live provider, not test recordings.")
    args.output.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for case in cases:
        request = DraftRequest(
            request_id=uuid.uuid4().hex, premise=case["premise"], seed=case["seed"]
        )
        gateway = Gateway(provider, Budget(), args.output / "cache", threading.Event())
        events: list[dict[str, Any]] = []

        def emit(
            stage: str, message: str, details: dict[str, Any], events: list[dict[str, Any]] = events
        ) -> None:
            events.append({"stage": stage, "message": message, "details": details})

        pipeline = Pipeline(gateway, emit)
        record: dict[str, Any] = {
            **case,
            "provider": provider.name,
            "model": provider.model,
            "identity": provider.identity,
            "live": provider.live,
        }
        try:
            bible = pipeline.draft(request)
            record["bible"] = bible.model_dump()
            package, plan = pipeline.build(request, bible, args.output / "worlds")
            report = json.loads((package / "report.json").read_text(encoding="utf-8"))
            record.update(
                status="READY",
                build_id=package.name,
                plan=plan.model_dump(),
                proof_status=report["status"],
                states=report["states_explored"],
                softlocks=report["dead_ends"]["softlock_states"],
                endings=sorted(report["witnesses"]),
            )
        except AuthoringError as exc:
            record.update(status="FAILED", error={"code": exc.code, "message": exc.message})
        record.update(usage=gateway.ledger.snapshot(), events=events)
        (args.output / (case["id"] + ".json")).write_bytes(json_bytes(record))
        records.append(record)
        summary = {
            "live": True,
            "provider": provider.name,
            "model": provider.model,
            "identity": provider.identity,
            "attempted": len(records),
            "planned": len(cases),
            "passed": sum(r["status"] == "READY" for r in records),
            "scope": (
                "Schema, logical reachability and package gates; "
                "not narrative quality or physical play."
            ),
            "results": [
                {k: v for k, v in r.items() if k not in {"bible", "plan", "events"}}
                for r in records
            ],
        }
        (args.output / "summary.json").write_bytes(json_bytes(summary))
        print(
            f"{case['id']}: {record['status']} / {record.get('bible', {}).get('title', '')} / "
            f"{record['usage']['calls']} calls / {record['usage']['elapsed_seconds']:.1f}s",
            flush=True,
        )
    return 0 if all(r["status"] == "READY" for r in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
