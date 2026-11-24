"""Build one mystery or the five-world acceptance suite without any AI service."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.compiler.generator import PROFILES, ROOT  # noqa: E402
from backend.compiler.package import BuildRejected, build  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", choices=sorted(PROFILES), default="keepers_return")
    parser.add_argument("--seed", type=int, default=1042)
    parser.add_argument("--all", action="store_true", help="Build all five authored variants")
    parser.add_argument("--output", type=Path, default=ROOT / "generated/worlds")
    args = parser.parse_args()
    try:
        for template in PROFILES if args.all else [args.template]:
            package = build(template, args.seed, args.output)
            report = json.loads((package / "report.json").read_text(encoding="utf-8"))
            print(
                f"PASS {template} seed={args.seed} states={report['states_explored']} "
                f"endings={len(report['witnesses'])}"
            )
            print(package)
    except (BuildRejected, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        if isinstance(exc, BuildRejected):
            print(json.dumps(exc.report, indent=2), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
