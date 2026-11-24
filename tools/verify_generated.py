"""Replay every generated acceptance mystery in Godot, with physical movement and rays."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.compiler.generator import PROFILES, ROOT  # noqa: E402
from backend.compiler.package import build  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1042)
    args = parser.parse_args()
    results = []
    directory = ROOT / "generated"
    for template in PROFILES:
        package = build(template, args.seed, directory / "worlds")
        report = json.loads((package / "report.json").read_text(encoding="utf-8"))
        print(f"Checking 3D witness: {template} seed={args.seed}", flush=True)
        run = subprocess.run(
            [
                sys.executable,
                "tools/launch_game.py",
                "--smoke",
                "--template",
                template,
                "--seed",
                str(args.seed),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
        log = run.stdout + run.stderr
        (directory / f"{template}-smoke.log").write_text(log, encoding="utf-8")
        passed = run.returncode == 0 and "PASS: 3D witness" in log and "ERROR:" not in log
        results.append(
            {
                "template": template,
                "seed": args.seed,
                "package": package.name,
                "states_explored": report["states_explored"],
                "ending_routes": {key: len(route) for key, route in report["witnesses"].items()},
                "logical_status": report["status"],
                "godot_physics_and_rays": "PASS" if passed else "FAIL",
            }
        )
        (directory / "milestone3-acceptance.json").write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf-8"
        )
        if not passed:
            print(log)
            return 1
        print(
            f"PASS {template}: menu selection, physics, rays, both endings, save/resume", flush=True
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
