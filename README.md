# AutoCinema

An original story-to-playable 3D mystery project. **Milestone 5 adds NPC evidence conversations and memory.**
Story Studio from Milestone 4 lets you
write a premise, review an AI-generated outline, build a verified mystery and play it.
Generation uses a local Ollama model. The five deterministic templates and original
Blackwater Harbor reference mystery still work without a model.

Version 0.7.0 keeps the grounded cinematic style: fog, water, warm furnished interiors,
weathered procedural materials, recognizable props and synthesized ambience. Each
mystery uses five coastal locations, three NPCs, four clues, two endings and save/resume.
Characters and environments use original procedural art. Generated prose can still
contain inconsistencies; logical verification proves game routes, not literary quality.

## Play in 3D (Windows)

Double-click **Play 3D.cmd** in this folder. Select a mystery and seed, then choose
**New mystery**. **Current mystery** uses the last selected world. **Continue** resumes
that world's most recent session, ignoring the picker. **Original reference mystery**
starts the original Blackwater Harbor story.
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

## Talk to witnesses

Walk up to a character and press **E**, then **Talk**. Choose a topic, ask for their
account, or show a discovered clue. Showing evidence is an authoritative game action:
that character learns it and remembers the exchange after save/resume. It cannot
invent player evidence or unlock a confession early. The existing confrontation action
still requires the complete evidence set; concluding the mystery remains a separate choice.

Conversations are available offline. Different character roles have distinct greetings,
and known evidence produces an acknowledgement or, for a conflicting belief, an explicitly
unverified dispute. The journal separates **Witness statements — unverified** from
collected evidence. Statements never promote themselves into canonical facts.

Optional local-model expression can be enabled before launch:

```powershell
$env:AUTOCINEMA_DIALOGUE = "ollama"
.venv/Scripts/python.exe tools/launch_game.py
```

This mode lets the model select between policy-approved lines. It does **not** generate
unrestricted dialogue or choose permissions, evidence or effects. Hidden truth/private
goals are excluded from its context. An authored line appears immediately; an approved
selection may replace it while the conversation remains open. Invalid output, cold-model
timeouts, outages and budget exhaustion retain the authored line. No model is needed
for any ending. A model already loaded by Story Studio can be reused; otherwise a cold
start may exceed the 12-second dialogue request limit and fall back.

One optional model request runs at a time, with at most 20 attempts per investigation,
128 output tokens per attempt and a zero-dollar API-spend cap. Testimony is stored in
`generated/desktop/testimony.sqlite3`, keyed to the saved game session. Conversation
history is capped at 200 turns per session; the journal displays the latest 20.

```powershell
.venv/Scripts/python.exe tools/launch_game.py --dialogue-smoke
.venv/Scripts/python.exe tools/verify_dialogue.py --warm-up
```

The first command is an offline 3D acceptance test. The second explicitly warms the
local model, then records four live dialogue attempts and fallback latency separately.
See [the dialogue design](docs/ADR_004_NPC_DIALOGUE.md) for the knowledge and replay boundary.

## Create an AI mystery

Install [Ollama](https://ollama.com/) and a local model. The default is `mistral:latest`.
From a terminal, install it once with `ollama pull mistral:latest`, then keep Ollama
running (`ollama serve` if its desktop service is not running). Model downloads require
internet access; subsequent generation stays on loopback. No API key is required.

Launch the game, choose **Create a story**, enter a premise, then **Draft an outline**.
Review the title, logline and witnesses. **Build this mystery** generates evidence,
checks every ending and publishes the package only if the gates pass. **Play mystery**
opens it in the existing 3D game. Cancel, retry and return-to-menu controls are available.
Reopening Story Studio restores the latest job. Closing the application interrupts an
active build; the next launch reports it as interrupted and offers an explicit retry.

For example: "The repair invoice for a dead lighthouse is signed by someone who denied
visiting it." The supported kit has a harbor, tavern, archive and lighthouse. It does
not generate additional geometry, vehicles, combat or arbitrary game mechanics.

Set process environment variables to change the provider configuration:

```powershell
$env:AUTOCINEMA_PROVIDER = "ollama"
$env:AUTOCINEMA_MODEL = "mistral:latest"
$env:AUTOCINEMA_OLLAMA_URL = "http://127.0.0.1:11434"
.venv/Scripts/python.exe tools/launch_game.py
```

`.env.example` is documentation; the launcher reads process environment variables,
not a `.env` file. Ollama is the implemented adapter; the provider protocol is replaceable.
Each attempt allows at most six calls, 32,000 reserved/reported tokens, 1,800 output
tokens per call, 120 seconds per request and 360 active seconds across outline/build.
Local model API cost is zero; hardware time and electricity are not measured. A lost
response retains its conservative usage reservation. Outline review time is excluded.

Validated outputs are cached by model digest, schema, prompt and seed. A retry starts
a new bounded attempt and may reuse validated stages. Cancellation is checked between
streamed chunks and stages; a stalled request waits for its configured timeout.
Private story bibles and usage reports stay in `generated/desktop/creator/`. The creator
API exposes a public outline and progress, not the raw bible or evidence plan. These
are local development files, not encrypted secret storage.

The same compiler is available from the command line:

```powershell
.venv/Scripts/python.exe tools/create_story.py --premise "The repair invoice for a dead lighthouse is signed by someone who denied visiting it."
.venv/Scripts/python.exe tools/evaluate_authoring.py
.venv/Scripts/python.exe tools/launch_game.py --creator-smoke
```

The CLI builds immediately; use `--outline-only` to stop after the preview. Evaluation
uses 20 original premises with a live provider and records failures, repairs, usage and
cache hits in `generated/authoring-evaluation/`. `--creator-smoke` uses an explicitly
labeled authored fixture so CI needs no model or credentials. See
[implementation status](docs/IMPLEMENTATION_STATUS.md) and
[the authoring design](docs/ADR_003_AI_AUTHORING.md) for measured results and limits.

## Generate and verify mysteries

The templates are `keepers_return`, `missing_cargo`, `false_beacon`,
`borrowed_identity` and `storm_letters`. The same template and seed reproduce the
same world, scene plan, report and package ID. Seeds range from 0 to 2147483647.

```powershell
.venv/Scripts/python.exe tools/compile_world.py --all --seed 1042
.venv/Scripts/python.exe tools/launch_game.py --template false_beacon --seed 1042
.venv/Scripts/python.exe tools/verify_generated.py
```

Build output goes to `generated/worlds/<build-id>/`: `world.json`, `layout.json`,
`report.json` and `manifest.json`. To launch an existing package, pass
`--package generated/worlds/<build-id>` to `tools/launch_game.py`.

A package is published only after schema/reference checks, exhaustive reducer search
for every authored ending, soft-lock detection and scene/asset validation pass.
Search exhaustion is `UNKNOWN`, never a passing or unsolvable result. Package loading
checks hashes, approved assets and the scene plan, then repeats the logical proof.
The original static validator's `PASS` remains a narrower result.

`tools/verify_generated.py` builds all five and follows each computed witness in Godot,
using real collisions, interaction rays, server movement checks and a mid-route resume.
It also reaches the unresolved ending, and writes per-world logs plus
`generated/milestone3-acceptance.json`. Logical verification alone does not prove
physical navigation; the Godot test is a separate gate. Use `--seed NUMBER` to test
another seed. The scene compiler currently supports the five coastal rooms only.

Generated desktop worlds are stored under `generated/desktop/worlds/`; saves are
isolated by world content hash in `generated/desktop/sessions/`. The reference world's
existing save location remains compatible. New mystery creates a new session.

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
health only. The launcher creates a separate, authenticated loopback API for gameplay
and template selection; hidden truth and build reports stay in the Python process.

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
is also checked against the installed approved asset registry by the compiler and runtime.

## Repository

- `backend/compiler/`: authored templates, seeded generator, reducer search, scene plans and packages.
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

Next: Milestone 4, a structured AI story compiler built on these validation and packaging gates.
The current compiler scope and proof limits are in `docs/ADR_002_TEMPLATE_COMPILER.md`.
Runtime choices and limits are documented in `docs/ADR_001_REALITY_ENGINE.md`.

## Troubleshooting restricted environments

If your runner cannot write its default temporary directory, set `TEMP` and `TMP`
to an existing writable scratch directory before installing or testing. For Godot
in a restricted environment, use its self-contained mode: place an empty `._sc_`
file next to the executable in a writable tools directory. Do not commit editor
settings, virtual environments, credentials, or generated game data. If the runtime
cannot write user data, set `APPDATA` to a writable scratch directory for the test
process only; do not change your system-wide user profile settings.
