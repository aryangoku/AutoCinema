# AutoCinema

An original story-to-playable 3D mystery project. **Milestone 2 is implemented:**
a first-person, offline Blackwater Harbor prototype with five locations, three NPCs,
clues, inventory, journal, authored dialogue, two endings, and SQLite save/resume.
The current 0.4.0 presentation pass uses a grounded cinematic direction: weathered
materials, fog and animated water, a rotating lighthouse light, furnished warm interiors,
recognizable clue props, clothed procedural characters, and synthesized ambience.
This is original procedural art, not scanned assets or photorealistic character animation.
AI story generation is a later milestone.

## Play in 3D (Windows)

Double-click **Play 3D.cmd** in this folder. Choose **New mystery** or **Continue**.
The launcher starts a private Python sidecar, launches Godot, and stops the sidecar
when the game exits. Both must run together. This source build requires the installed
Python environment and Godot 4.7.2; it is not a standalone packaged executable.

Or, from the repository root:

```powershell
.venv/Scripts/python.exe tools/launch_game.py
```

Set `GODOT_BIN` to the Godot executable if it is not on PATH. This workspace also
recognizes its existing portable engine under `../../work/godot/`.

- WASD: walk; mouse: look; E: choose an action on the object under the crosshair.
- J: evidence journal; I: inventory; F5: save; Esc: pause or close a panel.
- F: torch; Shift: walk faster. Pause → Settings controls mouse sensitivity, sound,
  and optional subtle camera motion (off by default). Preferences persist locally.
- Walk up to the labeled destination markers and interact to travel.
- The lighthouse interior stays locked until you find and use the key.
- All accepted story actions autosave. Continue resumes the last desktop session.
  Position resets to a safe entrance; collected evidence and story progress persist.
- Desktop saves live in `generated/desktop/`, separate from console and test saves.

No internet or model account is needed to play. The local socket connection is required;
restricted runners must allow loopback sockets.

## Play the console mystery

On Windows, double-click `Play AutoCinema.cmd` after installing dependencies.
Or run from the repository root:

```powershell
.venv/Scripts/python.exe tools/dev.py play
```

Choose numbered actions to explore, inspect clues, take the key, talk to characters,
and resolve the mystery. Type `s` to checkpoint or `q` to save and quit. Every accepted
action is automatically committed to SQLite. The console prints your session ID.
To resume, use the same database and session:

```powershell
.venv/Scripts/python.exe tools/play_console.py --session YOUR_SESSION_ID
```

Saves default to `generated/blackwater.sqlite3` (gitignored). Use `--database PATH`
for a different save database. Resume restores the latest committed action; named
historical save slots are not implemented.

Run both verified ending routes, including a real mid-route save/reopen and replay:

```powershell
.venv/Scripts/python.exe tools/dev.py demo
```

## Quick start (Windows PowerShell)

Use Python 3.12+ (tested locally with 3.13.1) and Godot **4.7.2 stable**.
From the repository root:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.lock
.venv/Scripts/python.exe tools/dev.py check
.venv/Scripts/python.exe tools/dev.py validate
$env:GODOT_BIN = 'C:\path\to\Godot_v4.7.2-stable_win64_console.exe'
.venv/Scripts/python.exe tools/dev.py godot-test
.venv/Scripts/python.exe tools/dev.py game
```

Opening `game/project.godot` directly runs the menu. To play, use the launcher so
Godot receives its per-launch local authentication token and port.

On Linux/macOS use `.venv/bin/python` and `export GODOT_BIN=/path/to/godot`.
The lock contains exact direct and transitive dependency versions; platform wheels
are selected by pip. Only Windows/Python 3.13.1 has been executed locally.

```powershell
.venv/Scripts/python.exe tools/dev.py api
```

Development health endpoint: `http://127.0.0.1:8000/health`. This server exposes
health only; no generation, session commands, or world secrets. Gameplay endpoints
will require per-session authentication when introduced.

## Working commands

- `python tools/dev.py check`: Ruff lint/format, mypy, pytest, reference validation, secrets scan.
- `python tools/dev.py test`: Python tests.
- `python tools/dev.py format`: automatic Python formatting and import cleanup.
- `python tools/launch_game.py --capture`: run the visible integration route and save five scene previews in generated/.
- `python tools/generate_audio.py`: regenerate original procedural sound assets.
- `python tools/launch_game.py --smoke`: 3D traversal, raycast, two-ending and save/resume integration test.
- `python tools/dev.py godot-test`: exact-version check, headless import, menu interaction smoke test.
- `python tools/validate_world.py examples/blackwater_harbor.json`: JSON validation report.

Validator exits 0 for PASS and 2 for invalid input/schema/semantics. Errors contain
stable codes and JSON paths. PASS means schema and static references passed, **not**
solvability, navigation, asset availability, or a completed game. Prefab validation
checks declarations and kind in the world's manifest; a trusted on-disk registry
and licensed meshes are later work.

## Repository

- `backend/validator/`: JSON Schema adapter and semantic checks.
- `backend/app/`: FastAPI health endpoint, Pydantic response contract.
- `backend/engine/`: pure reducer, typed state/commands/events, SQLite persistence and replay.
- `backend/runtime/`: authenticated local API, asset registry checks, movement and proximity validation.
- `game/scripts/world/`: first-person controller, procedural locations, interactions and UI.
- `tools/play_console.py`: interactive mystery and verified ending demonstrations.
- `schemas/`: original six interchange schemas from the supplied specification.
- `examples/`: canonical Blackwater Harbor world, preserved without story changes.
- `game/`: Godot menu and headless test.
- `tests/`, `tools/`, `.github/workflows/`: checks and developer tooling.
- `docs/`, `prompts/`: supplied design documents and implementation decisions.

The supplied docs/prompts are **design references**, not instructions automatically
executed by the application. Future milestones and performance targets in them
are not implemented claims. Implementation status is in `docs/IMPLEMENTATION_STATUS.md`.

## Architecture

Godot is the view/controller. The Python Reality Engine owns authoritative
state; every inventory, fact, door and ending change must pass a typed command.
Generated JSON is data, never executable code. The game receives only a player projection, never the hidden world truth.
The WorldIR schema is authoritative; the Python adapter uses it directly instead
of maintaining a second hand-written copy of the model rules.

The latest user-directed pass prioritized atmosphere and game feel over story generation.
Next: deterministic world compilation and solvability checking, or a further art/animation
pass once this reference mystery is reviewed.
Runtime choices and limits are documented in `docs/ADR_001_REALITY_ENGINE.md`.

## Troubleshooting restricted environments

If your runner cannot write its default temporary directory, set `TEMP` and `TMP`
to an existing writable scratch directory before installing or testing. For Godot
in a restricted environment, use its self-contained mode: place an empty `._sc_`
file next to the executable in a writable tools directory. Do not commit editor
settings, virtual environments, credentials, or generated game data. If the runtime
cannot write user data, set `APPDATA` to a writable scratch directory for the test
process only; do not change your system-wide user profile settings.
