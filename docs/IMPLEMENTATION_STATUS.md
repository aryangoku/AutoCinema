# Implementation status - Milestone 5

Updated 2026-11-28. Source application 0.7.0. WorldIR/save formats remain 1.0.0/1.
Milestones 0-4 remain available. Milestone 5 adds NPC conversations and remembered evidence.

## Delivered

- AC-050: separate NPC belief projections, knowledge-gated topics, approved speech acts,
  role-specific greetings and evidence acknowledgements. Showing a discovered clue is
  a deterministic engine command that updates only that NPC's belief, with event provenance.
  Save/load and replay preserve the memory. Conversation cannot unlock undiscovered facts.
- AC-051: optional Ollama selection of policy-approved expressions. The model receives
  permitted beliefs and filtered same-character memory, and returns only a validated
  choice ID. Text, referenced facts, emotion and permissions remain server-owned.
- AC-052: confrontation gates, 100 adversarial prompt/response cases, false-belief handling,
  cross-character memory isolation, proximity/authentication, stale requests, idempotency,
  busy workers, outages and budget limits are tested.
- AC-053: every conversation displays an authored line immediately. Unavailable models,
  invalid output or exhausted budgets retain that line. Both endings remain fully offline.

The Godot conversation panel provides topics, evidence/confrontation actions and an
unverified statement label. The journal separates collected evidence from witness
statements. A separate SQLite store persists dialogue history without affecting game
state replay. Existing TALK/PRESENT_EVIDENCE event semantics remain compatible.

## Verification

- `python tools/dev.py check`: 313 tests passed, including the 197-test Milestone 4
  baseline; Ruff lint/format, mypy (41 source files), reference validation and the
  tracked-file secrets scan passed.
- `python tools/launch_game.py --smoke`: the original 3D route passed physics, interaction
  rays, both endings and save/resume with the new conversation UI.
- `python tools/launch_game.py --dialogue-smoke --capture`: actual approaches, conversation
  controls, evidence sharing, memory after resume, testimony/evidence separation and
  early-secret gating passed. The rendered conversation panel was visually inspected.
- `python tools/verify_dialogue.py --warm-up`: four live Mistral requests selected approved
  responses in 0.79-0.95 seconds; immediate authored lines took 20-24 milliseconds. Explicit
  model warm-up took 68.36 seconds. Earlier cold requests with a six-second limit all
  fell back correctly. These are four measured samples, not a general latency guarantee.
- Live model identity, usage, limits and individual cases are recorded in
  [the dialogue report](evaluations/milestone5-dialogue-live.json). The 100 adversarial
  cases use a scripted hostile provider; they are not live-model accuracy measurements.
- CI now includes the offline dialogue smoke test. Hosted CI has not been run here.

All five template variants passed `tools/verify_generated.py`: menu selection,
physics paths, interaction rays, both endings and save/resume. The existing desktop
save replayed successfully, and the existing Milestone 4 AI package loaded with a
fresh passing proof. The final offline conversation and creator UI checks also pass.

## Run

Launch `Play 3D.cmd`. Approach a character, press E and choose Talk. Ask about a topic
or show a discovered clue. The complete evidence set still enables the separate
confrontation action; ending the case is also explicit. J opens the evidence journal
and its separate witness statement section.

Conversation works without a model. Set `AUTOCINEMA_DIALOGUE=ollama` before launch to
allow optional expression selection. Cold model starts can exceed its bounded request
timeout; the initial authored line remains available immediately. Story Studio and
all earlier template play continue to work. This workspace also retains the AI-generated
The Lighthouse Repairer as a ready Story Studio job.

## Limits and next milestone

AI dialogue selects from approved lines rather than writing unrestricted prose. It
cannot invent facts or request state effects. This slice supports greetings, requests,
acknowledgements, disputes, goodbye and authorized evidence confrontation. Voice acting,
rumor propagation, NPC schedules and autonomous actions are future work. The underlying
AI-authored stories can still contain narrative inconsistencies; no literary-quality
or photorealism claim is made.

Milestone 4 is checkpointed in commit 7723d42. Its live evaluation produced 19/20
structurally verified packages; details remain in evaluations/milestone4-live.json and
ADR_003_AI_AUTHORING.md. See ADR_004_NPC_DIALOGUE.md for this milestone's boundaries.

Milestone 6 is the cinematic director and polish: location introductions, clue inserts,
ending sequences, skippable camera shots, sound and comfort controls.
