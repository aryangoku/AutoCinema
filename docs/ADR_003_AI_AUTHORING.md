# ADR 003: Bounded local AI authoring

Date: 2026-11-25. Status: implemented for Milestone 4.

## Problem and decision

The template compiler could vary authored stories but could not accept an original
premise. Add a model-facing authoring layer without allowing model output to execute
code, choose filesystem paths, invent assets or mutate a running game.

A strict StoryDraft produces a StoryBible. The user reviews its public outline. The
bible's truth, timeline and cast then freeze. A separate EvidencePlan produces four
clues and their fact dependencies. Deterministic lowering fills the existing WorldIR
coastal grammar; the production reducer proves reachability before package publication.
The model does not author arbitrary geometry or runtime action code. All three NPCs,
key placement, door rules, confrontation rules and endings use existing engine behavior.

Use a small provider Protocol with explicit structured schema, usage, completion and
pricing fields. Ollama's local HTTP adapter is the implemented provider. Native
[structured outputs](https://docs.ollama.com/capabilities/structured-outputs) constrain
JSON; the [generate API](https://docs.ollama.com/api/generate) streams completion and
usage. Schema conformance is independently checked with Pydantic. The adapter accepts
loopback HTTP only, ignores proxy environment variables and rejects redirects. No
cloud adapter, hosted-model billing integration or automatic model download is included.

## Validation, repair and budgets

Outline validation checks required fields, lengths, distinct personal names and the
confidant's presence in the frozen truth. A rejected schema is sent back with actual
validation paths and messages. Once accepted, the bible is never rewritten by evidence
repair. Evidence schema failures get structural feedback; graph failures get real
reducer diagnostics. A repair may change only the failing clue dependency arrays.
Every patch is validated and the graph is searched again, including optional clues.
Each stage has at most two repairs. No invalid model output is silently replaced by a
template and reported as a successful AI generation.

One attempt spans outline and build: six provider calls, 32,000 total tokens, 1,800
maximum output tokens per call, 120-second requests and 360 active seconds. The gateway
reserves a conservative UTF-8-byte input bound plus output cap before each call. Lost
responses retain the reservation; successful responses settle to reported usage. A
transient transport failure retries once within that same budget. Model output reaching
its token limit fails explicitly. Paid adapters must supply finite, nonnegative pricing;
the default zero-dollar cap rejects paid requests. Only the zero-cost local adapter has
been live-tested. Review time is excluded; explicit user retry is a fresh attempt.

Validated stage caches include provider endpoint, model digest, prompt, schema, seed
and generation limits. Reads recheck hashes, schema and evidence proof. Publication
remains atomic and content-addressed. Cached prose is not a guarantee that a live model
will reproduce identical output on another machine or runtime version.

## Creator lifecycle and trust boundaries

The authenticated loopback runtime owns one background creator worker. Draft creation,
review approval, cancellation and retry use short HTTP requests; status polling never
holds a long inference request in Godot. Draft request IDs make repeat submissions
idempotent, and compile is idempotent after it starts or completes. An active worker
rejects overlapping generations. Every stage saves a local job record atomically.
A restart preserves review/ready jobs and marks interrupted generation as failed.

The public creator projection explicitly selects fields. It excludes the raw bible,
private motives and evidence plan. Model errors are sanitized; validation feedback
omits raw input. Outline text itself is generated prose, so semantic spoiler-free writing
is not mathematically guaranteed. The UI shows compiler-defined gameplay scope notes.
Text uses plain Godot labels, never generated scripts or rich-text commands. Gameplay
continues to expose only the production engine's redacted view.

Cancellation is cooperative at stream chunks and stage boundaries. A stalled transport
can wait for its request timeout. Shutdown cancels and briefly joins the worker; the
next launch diagnoses unfinished work. A valid package published immediately before
cancellation may remain unreferenced on disk, but the cancelled job cannot expose it as
ready. Existing play sessions and completed packages are unaffected by failed creation.

## Evidence and limits

Unit and API tests use scripted providers for failure injection. Godot's creator test
uses an explicitly named authored fixture and is separate from live model evaluation.
The evaluation runner records 20 original prompts, model identity, repairs, exact usage,
latency, cache hits, failures and proof results. See IMPLEMENTATION_STATUS.md and the
versioned evaluation report for observed results. One selected unedited live output
also follows both ending routes through real Godot movement, collisions, interaction
rays and save/resume.

The proof establishes schema/reference integrity, reachable endings and no nonterminal
logical soft locks. It does not establish factual consistency of prose, premise fidelity,
meaningful deductions, a spoiler-free outline, or physical navigation for every generated
world. Human reading found role, timeline and clue-location inconsistencies in some
mechanically valid outputs from the installed model. Better narrative evaluation and
model comparisons remain explicit follow-up work; a passing package is not a quality score.
