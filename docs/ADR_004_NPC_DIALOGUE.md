# ADR 004: Knowledge-gated NPC expression and remembered evidence

Date: 2026-11-28. Status: implemented for Milestone 5.

## Problem and decision

Earlier characters repeated one fallback line and could not remember evidence shown by
the player. Add conversations grounded in separate NPC beliefs while preserving the
Reality Engine's ownership of evidence, secrets, endings and deterministic replay.

A new dynamic `discuss:<npc-id>:<fact-id>` command requires the player to know that fact,
the target to be present and the runtime proximity/sight gate to pass. It updates only
the target NPC's belief and records `player_evidence:<session>:<event-seq>` provenance.
It does not change canonical truth, player knowledge, inventory, doors or ending flags.
Repeated presentation is rejected; exact command retries retain engine idempotency.
The belief and its provenance survive normal checkpoints and replay.

Legacy TALK and authored PRESENT_EVIDENCE semantics remain byte-for-byte equivalent
for existing histories. Presentation-layer conversations are separate from those event
results. WorldIR/save formats remain unchanged. In the ending checker, NPC beliefs join
the abstracted fields because no WorldIR 1.0 predicate reads them: evidence discussion
is a stutter with respect to story progression. A regression test checks that abstraction.

## Knowledge and speech policy

The policy projects only facts both the NPC and player know. It includes the NPC's
stance, confidence and a coarse source label, but no full bible, private motives,
undiscovered facts or other characters' memory. Named topics are server-owned.
An account before authorized disclosure stays guarded. Once an engine action reveals
the character's secret, the policy permits its acknowledgement. Chat itself never
performs that action. A false belief produces a dispute labeled as unverified testimony;
it cannot overwrite canonical facts or become journal evidence.

Allowed acts in this slice are greeting, goodbye, request, acknowledgement, dispute and
evidence confrontation. Bargaining, autonomous NPC actions, rumor propagation, schedules
and arbitrary free-form factual claims are outside this milestone.

## Optional model boundary

The first response is always an authored, policy-approved line. Optional Ollama inference
runs in one background worker. Its complete output contract is a strict `choice_id` from
the offered candidates. The server supplies the associated utterance, emotion, speech
act and referenced fact IDs. Extra output fields, unsupported IDs, generated prose,
markup and suggested state effects fail validation and leave the authored response.

This is intentionally constrained expression selection, not unrestricted generative NPC
speech. It makes the secret boundary enforceable without assuming a natural-language
classifier can detect every paraphrased leak. Current player questions are untrusted
context for that selection, never permissions or game commands. Up to three previously
approved lines from the same character are included, filtered against the current
allowed fact IDs. They are non-authoritative context only.

The worker allows one request per attempt, 128 output tokens, 16,000 reserved total tokens,
a 12-second request timeout and 15 active seconds. Each session has at most 20 model
attempts. Factory/model discovery can take up to five additional seconds, independent
of the generation timer. Busy requests return fallback immediately without queuing.
Zero-dollar spend caps retain the local-only billing assumption. The normal provider
configuration is shared with authoring, but dialogue is off unless
`AUTOCINEMA_DIALOGUE=ollama`. Cold model loading can time out; it never delays the first line.

## Runtime, UI and persistence

Authenticated loopback endpoints require the current session/version, a present NPC,
proximity and clear sight. They reject stale polling after state changes. Godot shows
topic choices, evidence/confrontation actions, the approved line and an unverified
statement label. Optional questions appear only when adaptation is enabled. UI revisions
and turn IDs discard responses after panels close or change. The journal uses a scrollable
panel and keeps testimony separate from discovered evidence.

A separate SQLite WAL store persists dialogue turns by session, NPC and unique request
ID. Exact retries return the same turn without another model call; conflicting payloads
fail. Model attempts and the 200-turn cap persist across restarts. A pending turn found
at startup becomes an authored fallback. The most recent 20 statements appear in the
journal. Accepted expressions never enter engine replay, so nondeterministic model
selection cannot change event hashes or save compatibility.

## Validation and measured limits

The tests cover evidence gating/provenance/replay, false beliefs, cross-character memory
isolation, stale requests, duplicate requests, busy workers, outages and attempt caps.
One hundred adversarial prompt/response cases inject secret disclosures into a scripted
provider response; the strict selection contract rejects all of them. These are fault
injection tests, not a claim about a live model's general safety accuracy.

Four warmed Mistral requests all selected valid lines in 0.79–0.95 seconds, with authored
responses available in 20–24 milliseconds. Explicit cold model warm-up took 68.36 seconds.
An earlier six-second cold-start experiment fell back on all four attempts. The retained
report records the successful warm run, its configuration and usage separately from the
warm-up. These four samples are not a broad performance benchmark.

Godot acceptance exercises actual approaches, conversation controls, evidence sharing,
save/resume recall, testimony in the journal and early-secret gating. The original
ending route still runs offline. Existing AI-authored prose can contain inconsistencies;
this milestone controls what a character may disclose, not the literary quality of the
underlying authored facts. Voice acting and cinematic conversation shots remain future work.
