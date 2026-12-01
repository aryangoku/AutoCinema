# Implementation status - Milestone 4

Updated 2026-11-28. Source application 0.6.0. WorldIR remains 1.0.0.
Milestones 0-3 remain available. Milestone 4 adds local AI authoring and Story Studio.

## Delivered

- AC-040: replaceable provider protocol, local Ollama structured output adapter,
  bounded calls/tokens/time/spend, transient retries and validated stage caches.
- AC-041: typed StoryBible and EvidencePlan, frozen truth/cast, deterministic lowering
  into the existing WorldIR coastal kit and immutable compiler publication gates.
- AC-042: real schema/reducer diagnostics drive at most two repairs per stage.
  Graph repairs can modify only failing evidence dependency arrays. Optional clues
  must also be reachable. Invalid output fails explicitly.
- AC-043: Godot Story Studio provides premise/tone/seed, outline review, stage progress,
  cancellation, retry, reopening jobs and launching completed mysteries. Durable local
  job records, idempotent requests and one active worker keep generation bounded.
- AC-044: twenty original premises evaluated with the installed local Mistral model.
  Nineteen produced verified packages; one exhausted outline repairs due to repeated
  duplicate character names. This is a 95% structural publication rate, not a narrative
  quality score. No failed case was replaced by a template.

## Verification

- `python tools/dev.py check`: 197 Python tests, Ruff lint/format, mypy (37 source files),
  reference-world validation and the tracked-file secrets scan passed.
- `python tools/dev.py godot-test`: menu import and controls passed.
- `python tools/launch_game.py --creator-smoke`: outline, review, cancellation, retry,
  return-to-menu restoration, compile and play passed using an explicitly labeled
  offline fixture. The rendered run passed and the creator screenshot was inspected.
- An unedited live output, coast-08 / The Lighthouse Repairer, passed actual Godot
  collision paths, interaction rays, both endings and mid-route save/resume. Its build
  ID is `8fa12c0d8693189a0daec5aaad4f70740a504013bc7d07db517c899c97dac17b`.
- Live evaluation used Ollama with `mistral:latest`, model digest recorded in
  [the evaluation report](evaluations/milestone4-live.json). All successful cases
  passed both ending proofs with zero nonterminal logical soft locks. Cache hits,
  usage, latency, diagnostics and failures are recorded; none were hidden.
- CI now includes the offline creator acceptance test. Hosted CI has not been run here.

Environment: Windows, Python 3.13.1, Godot 4.7.2. The live run was on 2026-11-25.
The original 161-test baseline continues to pass as part of the 197-test suite.

## Run

Launch `Play 3D.cmd`, then **Create a story**. Keep Ollama running with the configured
local model. Draft an outline, review it, build the mystery and play. This workspace
also has The Lighthouse Repairer ready in Story Studio, rebuilt from validated cached
stages. Templates and the reference mystery continue to work without Ollama.

See README.md for setup and CLI commands. See ADR_003_AI_AUTHORING.md for trust
boundaries, budgets, cache behavior, cancellation and recovery.

## Limits and next milestone

This remains a fixed five-room coastal kit, with three characters, four evidence
records, a key and two endings. AI generates narrative data and clue dependencies,
not new environments or arbitrary mechanics. The local model sometimes produces
inconsistent roles, dates, clue locations or weak premise fidelity even when its graph
passes. Human story review and model comparison remain necessary follow-up work.
No photorealism, standalone export, universal physical-route proof or literary-quality
metric is claimed. The only implemented provider is local Ollama.

Milestone 5 adds NPC knowledge projections, speech-act policy, optional constrained
model dialogue, confrontation/leakage tests and reliable offline fallbacks.
