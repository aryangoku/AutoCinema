extends SceneTree
var game: Node3D
var bridge: Node
var failed := false
var captured: Dictionary = {}

func _initialize() -> void:
	call_deferred("run")

func check(condition: bool, message: String) -> bool:
	if not condition:
		push_error(message)
		failed = true
		quit(1)
	return condition

func walk_to(point: Vector2) -> bool:
	while Vector2(game.player.position.x, game.player.position.z).distance_to(point) > 0.04:
		var current := Vector2(game.player.position.x, game.player.position.z)
		var next := current.move_toward(point, 0.25)
		var collision: KinematicCollision3D = game.player.move_and_collide(Vector3(next.x-current.x, 0, next.y-current.y))
		if not check(collision == null, "Critical navigation path collided at " + str(game.player.position) + " normal=" + (str(collision.get_normal()) if collision else "none")):
			return false
		var response: Dictionary = await bridge.call_api("/move", {"x": next.x, "z": next.y, "location_id": game.view.location.id})
		if not check(response.get("ok", false), "Authority rejected movement: " + str(response)):
			return false
	return true

func approach(target: String) -> bool:
	var found: Dictionary = {}
	for object in game.view.objects:
		if object.id == target:
			found = object
	if not check(not found.is_empty(), "Missing target: " + target):
		return false
	var at := Vector2(found.position[0], found.position[2])
	var end := at + Vector2(0, 2)
	if abs(at.x) > 7:
		end = at + Vector2(2 if at.x < 0 else -2, 0)
	if not await walk_to(Vector2(0, 3)):
		return false
	if not await walk_to(Vector2(end.x, 3)):
		return false
	if not await walk_to(end):
		return false
	game.player.camera.look_at(Vector3(at.x, 1, at.y), Vector3.UP)
	await physics_frame
	return check(game.player.target() == target, "Interaction ray missed " + target)

func run() -> void:
	bridge = root.get_node("Bridge")
	var menu: Control = load("res://scenes/app/MainMenu.tscn").instantiate()
	root.add_child(menu)
	current_scene = menu
	var selected_template := OS.get_environment("AUTOCINEMA_SMOKE_TEMPLATE")
	if not selected_template.is_empty():
		var found := false
		for index in range(menu.mystery_picker.item_count):
			if menu.mystery_picker.get_item_metadata(index) == selected_template:
				menu.mystery_picker.select(index)
				found = true
		if not check(found, "Generated mystery absent from menu"):
			return
		menu.seed_input.value = int(OS.get_environment("AUTOCINEMA_SMOKE_SEED"))
	if DisplayServer.get_name() != "headless":
		await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://../generated/menu-preview.png")
	await menu._start(false)
	await process_frame
	game = current_scene
	if not check(game != null and game.name == "Game", "Menu did not launch the 3D game"):
		return
	game.testing = true
	await physics_frame
	game.player.set_physics_process(false)
	if not check(game.room.get_child_count()>30, "Environment detail did not load"):
		return
	game.show_settings()
	var motion: CheckButton = game.choices.get_child(1)
	var previous_motion: bool = game.player.camera_motion
	motion.button_pressed=not previous_motion
	if not check(game.player.camera_motion==not previous_motion, "Camera comfort toggle failed"):
		return
	motion.button_pressed=previous_motion
	game.close_panel()
	Input.mouse_mode=Input.MOUSE_MODE_CAPTURED
	var torch_key := InputEventKey.new()
	torch_key.keycode=KEY_F
	torch_key.pressed=true
	game.player._unhandled_input(torch_key)
	if not check(game.player.flashlight.visible, "Torch did not switch on"):
		return
	game.player._unhandled_input(torch_key)
	Input.mouse_mode=Input.MOUSE_MODE_VISIBLE
	await capture_location()
	var route := [
		["act_read_manifest", "item_manifest"],
		["travel:loc_archive", "loc_archive"],
		["act_read_archive", "item_archive_note"],
		["travel:loc_harbor", "loc_harbor"],
		["travel:loc_tavern", "loc_tavern"],
		["talk:npc_elena", "npc_elena"],
		["act_take_key", "item_key"],
		["travel:loc_harbor", "loc_harbor"],
		["travel:loc_lighthouse_ext", "loc_lighthouse_ext"],
		["act_inspect_cable", "item_cable"],
		["act_unlock_lighthouse", "door_lighthouse"],
		["travel:loc_lighthouse_int", "loc_lighthouse_int"],
		["act_read_journal", "item_journal"],
		["travel:loc_lighthouse_ext", "loc_lighthouse_ext"],
		["travel:loc_harbor", "loc_harbor"],
		["travel:loc_tavern", "loc_tavern"],
		["act_confront_elena", "npc_elena"],
		["act_finish_truth", "npc_elena"]
	]
	var proof_path := OS.get_environment("AUTOCINEMA_PROOF")
	if not proof_path.is_empty():
		var proof: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(proof_path))
		route.assign(proof.witnesses.ending_truth)
	for step in route:
		if not await approach(step[1]):
			return
		var result: Dictionary = await game.perform_action({"action_id": step[0], "target_id": step[1]})
		if not check(result.get("ok", false), "Command failed: " + str(result)):
			return
		await physics_frame
		print("PASS 3D action: " + step[0])
		await capture_location()
		if step[0] == "act_take_key":
			var inventory_key := InputEventKey.new()
			inventory_key.keycode = KEY_I
			inventory_key.pressed = true
			await game._unhandled_input(inventory_key)
			if not check(game.panel.visible, "Inventory did not open"):
				return
			game.close_panel()
			inventory_key.keycode = KEY_J
			await game._unhandled_input(inventory_key)
			if not check(game.panel.visible, "Journal did not open"):
				return
			game.close_panel()
		if step[0] == "act_read_journal":
			var before: Dictionary = game.view.duplicate(true)
			await bridge.call_api("/save", {})
			var resumed: Dictionary = await bridge.call_api("/start", {"resume": true})
			if not check(resumed.state_version == before.state_version and resumed.known_facts == before.known_facts and resumed.inventory == before.inventory, "Resume changed progress"):
				return
			game.apply_view(resumed, true)
			await physics_frame
	if not check(game.view.ending_id == "ending_truth" and game.panel.visible, "Truth ending missing"):
		return
	var fresh: Dictionary = await bridge.call_api("/start", {"resume": false})
	game.apply_view(fresh, true)
	await physics_frame
	if not await approach("loc_harbor"):
		return
	var ending: Dictionary = await game.perform_action({"action_id": "act_leave_town", "target_id": "loc_harbor"})
	if not check(ending.get("ok", false) and game.view.ending_id == "ending_unresolved", "Unresolved ending failed"):
		return
	print("PASS: 3D witness, physics paths, interaction rays, both endings, save/resume")
	current_scene = null
	game.queue_free()
	game = null
	await process_frame
	await create_timer(0.15).timeout
	quit(0)

func capture_location() -> void:
	if DisplayServer.get_name()=="headless" or captured.has(game.view.location.id):
		return
	captured[game.view.location.id]=true
	await process_frame
	await RenderingServer.frame_post_draw
	var path: String="res://../generated/"+game.view.location.id+"-cinematic.png"
	root.get_texture().get_image().save_png(path)
