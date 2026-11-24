# ADR 002: Deterministic coastal compiler baseline

Date: 2026-11-23. Application 0.5.0; compiler/generator 1.0.0; WorldIR 1.0.0.

## Decision and supported scope

Five authored mystery profiles share the coastal evidence/key/confrontation grammar.
They replace names, premise, records, evidence and resolution. Hash-ranked seed choices
permute the key, manifest and archival note among the harbor, tavern and archive;
NPC positions are permuted separately. The critical journal stays inside the locked
tower and the cable stays outside. Stable internal role IDs retain legacy names such
as `npc_elena`; all player-facing names and hints come from the selected world.

Scene compilation supports the five approved rooms, their fixed exits and lighthouse
door, at most one clue prop and one NPC per room, two approved interaction positions,
and bounded furniture variation. Generated data cannot introduce code or asset paths.
Unsupported geometry fails with `FAIL_SCENE`. This is a deliberately bounded template
compiler, not an arbitrary level generator or an AI story author.

## Proof and clue graph

Schema and semantic references are checked first. Breadth-first search calls the same
`reduce_command` function as runtime and replay for every candidate transition. It
keeps the first representative of each abstract state and stores predecessor commands
as shortest ending witnesses. The clue graph lists action requirements, their producer
actions and whether each action was reachable in the completed search.

The abstraction removes only `state_version`, `event_seq`, `sim_time_minutes` and
`interactions_seen`. No WorldIR 1.0 predicate or effect reads those fields; command
versions are regenerated for each representative. All other state, including inventory,
doors, facts, flags, NPC beliefs/locations and RNG state, remains in the search key.
Synthetic talk changes bookkeeping and dialogue only, so it adds no reachability.
Authored talk actions with effects are still explored. A future time-dependent,
interaction-dependent or stochastic rule requires revisiting this abstraction before
claiming a proof. Version support fails closed.

PASS requires exhaustive exploration, witnesses for every authored ending, and a path
from every reachable nonterminal state to an ending. Reverse traversal from all ending
states detects nonterminal soft locks, including cycles. Authored unresolved endings
are classified as terminal outcomes, not soft locks. The baseline does not require that
every intermediate state retain a path to a specifically designated good ending.

The default budget is 8,000 states and depth 100. Hitting either bound returns UNKNOWN;
no package is published. Logical proofs do not cover collision geometry, visual quality
or dialogue quality. Separate Godot witness tests exercise physical navigation and rays.

## Immutable package contract

A package contains four UTF-8 JSON files. The manifest binds canonical world content,
byte hashes for world/layout/report, approved asset mapping and prefab resource hashes,
and compiler version. Its own canonical digest is the build ID and directory name.
A complete staging directory is renamed into place. An existing package is reused only
when every expected byte matches; it is never overwritten. Build timestamps are optional
in the manifest schema and omitted from reproducible builds.

Hashes detect changes, not authorship. Loading repeats logical verification, compares
the stored report, reconstructs the permitted scene plan and checks installed assets.
A forged PASS or a consistently rehashed layout cannot bypass these checks. Report
search limits may differ if both searches complete with the same proof. The package
pins prefab scene files, not a standalone engine or every transitive rendering script.
This repository and exact Godot version are still needed to play it.

Reports are creator artifacts containing private story information. They are never sent
through the player API. The smoke harness receives a report path through a test-only
environment variable so it can replay the witness. Normal play receives only public
metadata and the established redacted player view.

## Runtime and compatibility

The menu selects a template and seed; generation and validation run locally before a
new session opens. Saves are separated by world content hash. The last selected package
is remembered, so Continue survives a launcher restart. Existing reference saves stay
at their original paths. Explicit launcher packages are validated and copied through the
compiler into local package storage. Failed selection leaves the active engine intact.

Furniture and objective text now come from the authoritative projection, preventing a
shuffled clue or renamed NPC from retaining the reference world's directions. Objectives
use public action labels, never undiscovered fact text or private character motivations.

## Acceptance

`python tools/dev.py check` covers schema, reducer/replay, package integrity, generator
repeatability, impossible key/circular-clue worlds, soft locks and bounded search.
`python tools/verify_generated.py` exercises all five seed-1042 menu selections, physical
routes, both endings and save/resume. CI includes both the reference route and this suite.
See IMPLEMENTATION_STATUS.md for the checks actually run in this environment.
