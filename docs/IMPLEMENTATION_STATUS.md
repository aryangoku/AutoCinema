# Implementation status - Milestone 3

Updated 2026-11-23. Source application 0.5.0. WorldIR remains 1.0.0.

Milestone 3 adds an offline template compiler to the existing grounded coastal 3D game.
The earlier presentation pass is recorded in PRESENTATION_PASS.md. Milestones 0-2 and
their reference mystery remain available; no external AI provider is needed.

## Delivered

- AC-030: five authored mystery profiles with deterministic seeds, varied NPC names,
  coherent evidence/endings and safe clue/NPC placement permutations.
- AC-031: existing schema/reference validation plus a clue dependency graph annotated
  with action reachability. Cyclic clue requirements and inaccessible key chains fail.
- AC-032: bounded exhaustive search through the production reducer, shortest ending
  witnesses and reverse-reachability soft-lock classification. Budget exhaustion is
  UNKNOWN; intentional unresolved endings count as terminal outcomes.
- AC-033: immutable content-addressed packages with world, scene plan, report, manifest,
  approved asset mappings and integrity checks. Publication uses a complete staging
  directory. Loading repeats proof and layout checks; altered packages fail closed.
- AC-034: five generated acceptance variants at seed 1042, playable through the menu.
  Template/seed selection, dynamic objectives/furniture, world-specific save databases
  and last-world Continue support are included.

## Verification

- `python tools/dev.py check`: 161 Python tests passed, Ruff lint/format passed,
  mypy passed for 26 source files, reference validation and secrets scan passed.
- `python tools/verify_generated.py`: all five seed-1042 variants passed actual menu
  selection, Godot collision paths, camera interaction rays, authority movement checks,
  both endings and mid-route checkpoint/resume. Each logical graph had 190 states,
  two reachable endings and zero nonterminal soft locks. Final logs contain no warnings
  or errors. Results are in `generated/milestone3-acceptance.json`.
- `python tools/dev.py godot-test`: exact-version import and headless menu test passed.
- `python tools/launch_game.py --capture`: the original reference route passed in the
  rendered client, including all five rooms, both endings, settings, torch and resume.
  Menu and tavern screenshots were visually inspected.
- The visual check exposed a wrapped Seed label that stretched the picker row. Its
  width/wrapping is now explicit; the final rendered menu and size regression check pass.
- The headless runs exposed a torch check depending on mouse capture and an audio
  playback reference held during shutdown. Torch keyboard input now respects player
  enablement independently of capture; audio is stopped and released on scene exit.

Hosted CI includes the reference and generated suites; it has not been run here.

Environment: Windows, Python 3.13.1, Godot 4.7.2.stable.official.ed1daf0bf.

## Run

Double-click `Play 3D.cmd`. Choose a mystery and seed, then New mystery. Current mystery
uses the last selected world. Continue resumes that world's latest session, irrespective
of the current picker value. Original reference mystery selects the earlier authored game.

WASD moves, mouse looks, Shift walks faster, E interacts, J opens the journal, I inventory,
F toggles the torch, F5 saves and Esc pauses. Settings control sensitivity, audio and
optional camera motion. Position resets to a safe room entrance on resume.

`python tools/compile_world.py --all` builds packages without launching Godot.
`python tools/launch_game.py --template false_beacon --seed 1042` launches a variant.
`python tools/launch_game.py --package PATH` validates and opens a compiled package.

## Limits and next milestone

This is five authored mysteries with seeded variation inside the fixed coastal kit.
It does not generate new plots from arbitrary prompts, new room topology, photorealistic
characters or an open world. Logical proof covers WorldIR 1.0 state only. The Godot
suite checks representative seed-1042 physical routes, not every possible seed or
all movement trajectories. No performance benchmark or standalone export is claimed.

Milestone 4 is the AI story-to-world compiler: structured generation, validation-driven
repair, budgets/timeouts and creator previews. The current deterministic compiler and
reports provide its validation and publication gates. See ADR_002_TEMPLATE_COMPILER.md.
