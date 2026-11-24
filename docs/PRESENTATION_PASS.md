# Grounded cinematic presentation pass

User direction: believable coastal environments, fog and warm interiors. Date: 2026-11-23.
Application version 0.4.0. This extends the playable reference slice; it is not the
Milestone 3 story compiler and does not change the WorldIR schema or canonical story.

## Environment and game feel

- Reusable procedural art kit and cached-per-scene materials for wood, masonry, plaster,
  metal, paper and cloth. Animated water, sky, depth fog and a rotating lighthouse beam.
- Warehouse facades, boats, mooring structures and cargo at the quay; keeper cottage
  and cliff rocks; tavern bar, shelving and tables; archive bookcases and reading desks;
  lighthouse stonework, windows and crates.
- Clothed multipart NPC figures with subtle idle breathing replace capsules. Documents,
  a rusty key, a coiled cable and a journal replace generic clue blocks. Travel markers
  are wooden signposts. Interaction names appear nearby rather than across the room.
- Smoothed walking acceleration, faster walking, footsteps, coast/interior ambience,
  toggleable torch, room-arrival fade, high-contrast HUD and evidence-driven objectives.
- Camera motion defaults off. Mouse sensitivity, motion and mute preferences persist.

## Authority and geometry

Furniture placement and radii are authored once in game/assets/layout.json. Both Godot
collision bodies and the sidecar's swept movement/line-of-sight tests use those values.
The server adds the player radius to furniture obstacles. Boundary scenery stays outside
the traversable zone. Story mutations still use the existing reducer; save/resume and the
two endings remain the acceptance boundary. Existing saves need no migration because
physical positions are reset at the location entrance on resume.

## Delivery limits

The world remains a bounded five-location mystery with portal travel, not a seamless
open-world district. Character meshes are procedural figures, not photorealistic or
fully rigged actors. There is no new AI generation, voice acting or packaged installer.
No universal frame-rate or hardware benchmark is asserted. The reference art direction
can now be refined or replaced through the existing approved asset registry.

## Checks

The Python suite covers authoritative state and furniture rejection. The Godot integration
route walks collision paths and verifies ray targets, all five locations, the two endings,
save/resume, inventory/journal, settings and torch controls. Visible runs also capture
five environment previews. The launcher imports source audio and shader assets before
starting gameplay, so fresh source checkouts do not depend on a cached .godot directory.
