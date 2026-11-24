# ADR-002: First playable 3D reference mystery

Date: 2026-11-23. Application version 0.3.0; WorldIR contracts remain 1.0.0.

Godot is the view/controller. A launcher binds an ephemeral loopback socket, starts
FastAPI in the same Python process, passes a random bearer token and port through
Godot's environment, and shuts the server down when Godot exits. No gameplay endpoint
is exposed on LAN. Browser Origin headers and unexpected Host values are rejected.
Token values are not written to disk or put in command-line arguments.

The trusted asset registry maps all 13 fixture prefab IDs to project-owned .tscn files.
Paths are confined to res://scenes/prefabs; missing mappings fail startup. Generic portal
and lock markers use fixed local scripts. No executable content comes from WorldIR.
Five handcrafted layouts use original procedural room, prop and NPC placeholders.
No downloaded art, fonts or audio assets were introduced.

The server owns the active engine and the last validated planar player position.
Movement messages are bounded by time/speed, room bounds and conservative static
obstacle checks. Interactions require proximity and a clear segment to the target,
then pass through the same reducer used by console play and replay. Story state never
comes from client UI. Godot independently performs capsule collisions and camera rays.
This is a simple flat-room movement model, not a general 3D physics authority.

Travel uses explicit labeled portals. The locked lighthouse exit is unavailable until
its door is unlocked through an authored command. The client never bypasses location
or ending conditions. NPC dialogue uses authored fallback text, shown as subtitles.
Inventory and the evidence journal are projections of accepted engine state.

Continue resumes the latest desktop session with all committed story progress. Physical
position is intentionally ephemeral and resets at the location entrance on resume.
Named historical save slots and freeform generated worlds are not implemented.
Console saves, smoke-test saves and desktop saves are isolated from each other.

Verification exercises real HTTP requests from headless Godot, movement through the
physics scene, camera ray targets, every reference location, both endings, inventory /
journal panels, and mid-investigation save/resume. Renderer preview is checked separately.
No hosted CI, exported executable, performance benchmark or exhaustive navigation proof
is claimed until actually run.
