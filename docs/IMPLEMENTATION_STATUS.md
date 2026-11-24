# Implementation status â€” Milestone 2

Updated 2026-11-23. Source application 0.4.0. WorldIR schemas remain 1.0.0.

The hand-authored Blackwater Harbor mystery is playable offline in first-person 3D,
using original procedural art and the existing authoritative Python Reality Engine.

The latest user-directed pass adds grounded coastal atmosphere, textured procedural
materials, fog/water/beacon effects, furnished tavern/archive interiors, clothed NPC
figures, identifiable clue props, ambience/footsteps, a torch, movement acceleration,
evidence-driven objectives, arrival fades and persistent comfort settings.
See PRESENTATION_PASS.md for scope and limitations.

## Delivered

- AC-020: WASD/mouse movement, capsule collision, camera interaction ray, prompts,
  inventory, evidence journal, dialogue subtitles, pause and save controls.
- AC-021: all five reference locations, with a harbor/lighthouse silhouette, warm tavern,
  lighthouse grounds/interior and archive shelves. Traversal uses labeled portals.
- AC-022: trusted registry for all 13 fixture prefab IDs, approved resource paths and
  original placeholder asset attribution. Missing resources fail startup.
- AC-023: authenticated loopback RuntimeBridge, one launcher-supervised sidecar,
  canonical command dispatch, redacted state, movement/proximity/obstacle checks.
- AC-024: three static NPCs, authored fallback dialogue and evidence-gated confrontation.
- AC-025: lighthouse door gate plus tested collision-free paths and interaction rays
  to all critical props. Both endings execute through the 3D client and real engine.

## Verification actually executed

- `python tools/dev.py check`: 121 Python tests passed; Ruff lint/format, mypy
  (18 source files), fixture validation and secrets scanning passed.
- `python tools/launch_game.py --smoke`: menu-to-game launch; movement through Godot
  collision geometry and server validation; camera target rays; all five locations;
  inventory/journal panels; both endings; checkpoint and resume passed.
- `python tools/dev.py godot-test`: headless import and menu/dialog smoke passed.
- `python tools/launch_game.py --capture`: complete rendered integration route passed,
  including new furniture collision, settings and torch checks. All five location
  screenshots were visually inspected. Final run exited without resource-leak errors.
- A static material cache initially produced shutdown resource warnings; replacing it
  with per-art-instance caches eliminated those warnings in the final rendered run.
- One visible run timed out while local networking authorization was interrupted;
  after renewed loopback permission the full visible route completed successfully.
- Environment: Windows, Python 3.13.1, Godot 4.7.2.stable.official.ed1daf0bf.
- Hosted CI is configured for the new integration smoke test but was not run here.

The first navigation run exposed colliding decorative floor seams. The seams now have
no collision; full navigation tests were rerun successfully. No performance benchmark
or cross-platform desktop export is claimed.

## Run

Double-click `Play 3D.cmd`, then New mystery or Continue. Alternatively:
`.venv/Scripts/python.exe tools/launch_game.py` from the repository root.
The launcher finds this workspace's portable Godot or uses GODOT_BIN / PATH.

WASD moves, mouse looks, Shift walks faster, E interacts, J opens journal, I inventory,
F toggles the torch, F5 saves and Esc pauses. Pause Settings includes mouse sensitivity,
audio mute and optional camera motion (off by default).
Accepted story actions autosave in `generated/desktop/`. Continue restores progress and
places the player at the current location's safe entrance. New mystery starts a new
session; old sessions remain in SQLite. Console play is still available separately.

## Limits and next step

Art is original procedural geometry. Characters remain simple multipart figures with idle breathing. No procedural
story generation, voice, cinematics, open-world streaming, historical save slots or
standalone executable packaging yet. Flat-room server movement checks are intentionally
bounded to this reference layout. Physical position resets on resume. No full generated-
world solvability guarantee is claimed from the two authored witness routes.

The user prioritized grounded game feel in this pass over the original compiler roadmap.
Next content-generation ticket remains AC-030; character rigs and richer interaction
animation are the next visual-quality expansion.
