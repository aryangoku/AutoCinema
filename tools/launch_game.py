"""Start a private loopback sidecar and supervise one Godot desktop process."""

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.compiler.generator import PROFILES  # noqa: E402
from backend.compiler.package import build  # noqa: E402
from backend.runtime.api import ROOT, Runtime, create_app  # noqa: E402


def find_godot() -> str:
    executable = os.environ.get("GODOT_BIN") or shutil.which("godot") or shutil.which("godot4")
    if not executable:
        local = ROOT.parents[1] / "work/godot/Godot_v4.7.2-stable_win64_console.exe"
        if local.is_file():
            executable = str(local)
    if not executable:
        raise SystemExit("Install Godot 4.7.2 and set GODOT_BIN to its executable.")
    version = subprocess.check_output([executable, "--version"], text=True).strip()
    if not version.startswith("4.7.2.stable."):
        raise SystemExit("This build requires Godot 4.7.2 stable")
    return executable


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument(
        "--creator-smoke",
        action="store_true",
        help="Test the creator UI with an explicit offline fixture",
    )
    parser.add_argument("--dialogue-smoke", action="store_true")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--template", choices=sorted(PROFILES))
    source.add_argument("--package", type=Path)
    parser.add_argument("--seed", type=int, default=1042)
    args = parser.parse_args()
    executable = find_godot()
    directory = ROOT / "generated" / ("smoke" if args.smoke or args.capture else "desktop")
    package = (
        build(args.template, args.seed, ROOT / "generated/worlds")
        if args.template
        else args.package
    )
    if args.creator_smoke:
        from tools.authoring_fixture import FixtureProvider

        directory = ROOT / "generated/creator-smoke" / uuid.uuid4().hex
        runtime = Runtime(directory, authoring_factory=FixtureProvider)
    elif args.dialogue_smoke:
        directory = ROOT / "generated/dialogue-smoke" / uuid.uuid4().hex
        runtime = Runtime(directory)
        runtime.dialogue.enabled = False
    else:
        runtime = Runtime(directory, package)
    # The reference smoke remains reproducible after playing generated worlds.
    if (args.smoke or args.capture) and package is None:
        runtime.start(False, "reference")
    token = secrets.token_urlsafe(32)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    config = uvicorn.Config(
        create_app(runtime, token),
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    worker.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started:
            if not worker.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("Local runtime did not start")
            time.sleep(0.05)
        env = os.environ.copy()
        env["AUTOCINEMA_PORT"] = str(port)
        env["AUTOCINEMA_TOKEN"] = token
        env["AUTOCINEMA_WORLD_TITLE"] = runtime.world["title"]
        env["AUTOCINEMA_LOGLINE"] = runtime.world["logline"]
        env["AUTOCINEMA_SMOKE_TEMPLATE"] = args.template or ""
        env["AUTOCINEMA_SMOKE_SEED"] = str(args.seed)
        env["AUTOCINEMA_MYSTERIES"] = json.dumps(
            [{"id": key, "title": value["title"]} for key, value in PROFILES.items()]
        )
        if package is not None and (args.smoke or args.capture):
            env["AUTOCINEMA_PROOF"] = str((package / "report.json").resolve())
        else:
            env.pop("AUTOCINEMA_PROOF", None)
        user_data = directory / "user-data"
        user_data.mkdir(exist_ok=True)
        if os.name == "nt":
            env["APPDATA"] = str(user_data)
        # Import source assets for fresh clones before starting the runtime scene.
        subprocess.run(
            [
                executable,
                "--headless",
                "--path",
                str(ROOT / "game"),
                "--editor",
                "--import",
                "--quit",
            ],
            env=env,
            check=True,
            timeout=60,
        )
        command = [executable, "--path", str(ROOT / "game")]
        if args.creator_smoke:
            if not args.capture:
                command += ["--headless"]
            command += ["--script", "res://tests/creator_smoke.gd"]
        elif args.dialogue_smoke:
            if not args.capture:
                command += ["--headless"]
            command += ["--script", "res://tests/dialogue_smoke.gd"]
        elif args.smoke:
            command += ["--headless", "--script", "res://tests/runtime_smoke.gd"]
        elif args.capture:
            command += ["--script", "res://tests/runtime_smoke.gd"]
        process = subprocess.Popen(command, env=env)
        try:
            return process.wait(
                timeout=180
                if args.smoke or args.capture or args.creator_smoke or args.dialogue_smoke
                else None
            )
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
    finally:
        server.should_exit = True
        worker.join(timeout=10)
        listener.close()
        if not worker.is_alive():
            runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
