extends Node3D
const PlayerScript = preload("res://scripts/world/player.gd")
const ObjectScript = preload("res://scripts/world/object.gd")
var player: CharacterBody3D
var room: Node3D
var objects_root: Node3D
var registry: Dictionary
var view: Dictionary = {}
var heading: Label
var prompt: Label
var subtitle: Label
var info: Label
var panel: PanelContainer
var choices: VBoxContainer
var sync_time := 0.0
var sequence := 0
var session_nonce := Crypto.new().generate_random_bytes(16).hex_encode()
var testing := false
var loaded := false
var objective: Label
var ambience: AudioStreamPlayer
var fade: ColorRect
var reticle: Label
var panel_revision := 0
var conversation_npc := ""
var conversation_turn := ""
var conversation_pending := false
var conversation_poll := 0.0
var conversation_line: Label
var conversation_status: Label
var conversation_topic: OptionButton
var conversation_question: LineEdit

func _ready() -> void:
	registry = JSON.parse_string(FileAccess.get_file_as_string("res://assets/registry.json"))
	build_ui()
	ambience=AudioStreamPlayer.new()
	ambience.volume_db=-22
	ambience.finished.connect(func() -> void: ambience.play())
	add_child(ambience)
	player = CharacterBody3D.new()
	player.set_script(PlayerScript)
	add_child(player)
	if Bridge.view.is_empty():
		var result: Dictionary = await Bridge.call_api("/start", {"resume": false})
		if result.has("error"):
			subtitle.text = result.error
			return
		Bridge.view = result
	apply_view(Bridge.view, true)
	loaded = true

func label(text: String, size: int = 20) -> Label:
	var node := Label.new()
	node.text = text
	node.add_theme_font_size_override("font_size", size)
	node.add_theme_color_override("font_color", Color("efe8d7"))
	return node

func build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(root)
	var top_shade := ColorRect.new()
	top_shade.color=Color(0.018,0.03,0.035,0.6)
	top_shade.size=Vector2(1280,132)
	top_shade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	root.add_child(top_shade)
	var bottom_shade := ColorRect.new()
	bottom_shade.color=Color(0.018,0.03,0.035,0.6)
	bottom_shade.position=Vector2(0,654)
	bottom_shade.size=Vector2(1280,66)
	bottom_shade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	root.add_child(bottom_shade)
	heading = label("BLACKWATER HARBOR", 28)
	heading.position = Vector2(28, 22)
	root.add_child(heading)
	info = label("WASD Move  •  Shift Walk faster  •  E Interact  •  J Journal  •  I Inventory  •  F Torch  •  Esc Pause", 16)
	info.position = Vector2(28, 64)
	root.add_child(info)
	objective=label("",18)
	objective.position=Vector2(28,96)
	objective.add_theme_color_override("font_color",Color("cfb989"))
	root.add_child(objective)
	var cross := label("·", 28)
	reticle=cross
	cross.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	root.add_child(cross)
	prompt = label("", 20)
	prompt.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	prompt.offset_left = -300
	prompt.offset_right = 300
	prompt.offset_top = -110
	prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(prompt)
	subtitle = label("Find evidence. Follow the light.", 18)
	subtitle.position = Vector2(28, 670)
	subtitle.size = Vector2(1200, 50)
	subtitle.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	root.add_child(subtitle)
	panel = PanelContainer.new()
	panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	panel.offset_left = -310
	panel.offset_right = 310
	panel.offset_top = -240
	panel.offset_bottom = 240
	root.add_child(panel)
	var margin := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 24)
	panel.add_child(margin)
	choices = VBoxContainer.new()
	choices.add_theme_constant_override("separation", 12)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	margin.add_child(scroll)
	choices.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(choices)
	var panel_style := StyleBoxFlat.new()
	panel_style.bg_color=Color(0.045,0.06,0.065,0.97)
	panel_style.border_color=Color("8a7959")
	panel_style.set_border_width_all(1)
	panel_style.set_corner_radius_all(6)
	panel.add_theme_stylebox_override("panel",panel_style)
	panel.hide()
	fade=ColorRect.new()
	fade.color=Color(0.025,0.04,0.05,0)
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	root.add_child(fade)

func approved_scene(asset_id: String) -> Node3D:
	if not registry.has(asset_id):
		push_error("Unknown asset ID: " + asset_id)
		return null
	var path: String = registry[asset_id].resource
	if not path.begins_with("res://scenes/prefabs/") or ".." in path or not ResourceLoader.exists(path):
		push_error("Missing approved resource")
		return null
	return load(path).instantiate()

func apply_view(data: Dictionary, force_room: bool = false) -> void:
	var changed: bool = view.is_empty() or data.location.id != view.location.id or force_room
	view = data
	Bridge.view = data
	if changed:
		if room:
			remove_child(room)
			room.queue_free()
		room = approved_scene(view.prefab_id)
		if room == null:
			subtitle.text = "A required scene is missing. Reinstall the project assets."
			return
		room.furniture_plan = view.get("furniture", [])
		add_child(room)
		player.position = Vector3(view.position[0], 0.05, view.position[1])
		player.rotation = Vector3.ZERO
		player.camera.rotation = Vector3.ZERO
		ambience.stream=load("res://assets/audio/coast.wav") if view.location.id in ["loc_harbor","loc_lighthouse_ext"] else load("res://assets/audio/roomtone.wav")
		ambience.play()
		if not testing:
			fade.color.a=1.0
			create_tween().tween_property(fade,"color:a",0.0,0.55)
	if objects_root:
		remove_child(objects_root)
		objects_root.queue_free()
	objects_root = Node3D.new()
	add_child(objects_root)
	for object in view.objects:
		var node: Node3D
		if object.prefab_id in ["portal", "door"]:
			node = Node3D.new()
			node.set_script(ObjectScript)
			node.object_kind = object.prefab_id
		else:
			node = approved_scene(object.prefab_id)
			if node == null:
				continue
		node.entity_id = object.id
		node.display_name = object.name
		if object.get("door_id") != null and view.doors.get(object.door_id) != "open":
			node.display_name += " [locked]"
		node.position = Vector3(object.position[0], 0, object.position[2])
		objects_root.add_child(node)
	heading.text = view.location.name.to_upper()
	update_objective()
	if view.has("ending"):
		open_panel(view.ending.name)
		var summary := label(view.ending.summary, 20)
		summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		summary.custom_minimum_size.x = 540
		choices.add_child(summary)
		button("Return to menu", return_to_menu)
	else:
		close_panel()

func _process(delta: float) -> void:
	if not loaded or testing:
		return
	conversation_poll += delta
	if conversation_pending and panel.visible and not Bridge.busy and conversation_poll > 0.6:
		conversation_poll = 0.0
		poll_conversation()
	sync_time += delta
	if not panel.visible and not Bridge.busy and sync_time > 0.18:
		sync_time = 0
		await sync_pose()
	if not panel.visible:
		var target: String = player.target()
		prompt.text = ""
		reticle.modulate=Color("cfb989") if target!="" else Color("e9e5da")
		for object in view.objects:
			if object.id == target:
				prompt.text = "[E]  " + object.name

func sync_pose() -> void:
	var response: Dictionary = await Bridge.call_api("/move", {"x": player.position.x, "z": player.position.z, "location_id": view.location.id})
	if response.has("error"):
		subtitle.text = response.error
	elif not response.ok:
		player.position.x = response.position[0]
		player.position.z = response.position[1]

func _unhandled_input(event: InputEvent) -> void:
	if not loaded or not event is InputEventKey or not event.pressed or event.echo:
		return
	if event.keycode == KEY_ESCAPE:
		if panel.visible and not view.has("ending"):
			close_panel()
		else:
			open_panel("Investigation paused")
			button("Continue", close_panel)
			button("Save progress", save_game)
			button("Settings", show_settings)
			button("Return to menu", return_to_menu)
	elif not panel.visible and event.keycode == KEY_E and not Bridge.busy:
		var target: String = player.target()
		if target != "":
			await sync_pose()
			var target_name := "Investigate"
			for object in view.objects:
				if object.id==target:
					target_name=object.name
			open_panel(target_name)
			var count := 0
			for action in view.commands:
				if action.target_id == target:
					button(action.label, perform_action.bind(action))
					count += 1
			if count == 0:
				choices.add_child(label("Nothing available yet. Look for more evidence.", 17))
			button("Back", close_panel)
	elif not panel.visible and event.keycode in [KEY_J, KEY_I]:
		if event.keycode == KEY_J and not Bridge.busy:
			var latest: Dictionary = await Bridge.call_api("/state")
			if not latest.has("error"):
				view = latest
		open_panel("Evidence journal" if event.keycode == KEY_J else "Inventory")
		if event.keycode == KEY_J:
			if view.known_facts.is_empty():
				choices.add_child(label("No evidence discovered yet.", 18))
			for fact in view.known_facts:
				var text := label("â€¢ " + fact.text, 18)
				text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
				choices.add_child(text)
			if not view.get("testimony", []).is_empty():
				choices.add_child(label("Witness statements — unverified", 20))
				for statement in view.testimony:
					var quote := label(statement.speaker + ": " + statement.utterance, 16)
					quote.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
					choices.add_child(quote)
		else:
			choices.add_child(label("Empty" if view.inventory.is_empty() else "\n".join(view.inventory), 20))
		button("Back", close_panel)
	elif event.keycode == KEY_F5 and not Bridge.busy:
		save_game()

func open_panel(title: String) -> void:
	panel_revision += 1
	conversation_pending = false
	conversation_turn = ""
	for child in choices.get_children():
		choices.remove_child(child)
		child.queue_free()
	choices.add_child(label(title, 26))
	panel.show()
	player.enabled = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func close_panel() -> void:
	panel_revision += 1
	conversation_pending = false
	conversation_turn = ""
	panel.hide()
	player.enabled = true
	if not testing:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func button(text: String, callback: Callable) -> void:
	var node := Button.new()
	node.text = text
	node.custom_minimum_size.y = 42
	node.pressed.connect(callback)
	choices.add_child(node)

func perform_action(action: Dictionary) -> Dictionary:
	if Bridge.busy:
		return {"ok": false}
	sequence += 1
	var response: Dictionary = await Bridge.call_api("/command", {"command_id": session_nonce + ":" + str(sequence), "session_id": view.session_id, "expected_state_version": int(view.state_version), "actor_id": "player", "action_id": action.action_id, "target_id": action.target_id, "args": {}})
	if response.has("error"):
		subtitle.text = response.error
		return {"ok": false}
	subtitle.text = response.message
	if response.ok:
		var readable := {"INSPECT":"Evidence recorded in your journal.","TAKE":"Item added to your inventory.","UNLOCK":"The lighthouse door is now unlocked.","TRAVEL":"", "PRESENT EVIDENCE":"The witness confirms what the evidence suggests. A new fact is in your journal."}
		subtitle.text=readable.get(response.message,response.message)
	apply_view(response.view)
	if response.ok and not view.has("ending"):
		for character in view.characters:
			if character.id == action.target_id:
				var topic := "account" if action.action_id.begins_with("act_confront") else "greeting"
				if action.action_id.begins_with("discuss:"):
					topic = "fact:" + action.action_id.get_slice(":", 2)
				await open_conversation(character.id, topic)
				break
	return response

func save_game() -> void:
	if Bridge.busy:
		return
	var response: Dictionary = await Bridge.call_api("/save", {})
	subtitle.text = response.get("message", response.get("error", "Save unavailable"))

func return_to_menu() -> void:
	if Bridge.busy:
		return
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	get_tree().change_scene_to_file("res://scenes/app/MainMenu.tscn")

func update_objective() -> void:
	objective.text = view.get("objective", "Explore the town and gather evidence.")

func show_settings() -> void:
	open_panel("Comfort & sound")
	var motion := CheckButton.new()
	motion.text="Subtle walking camera motion"
	motion.button_pressed=player.camera_motion
	motion.toggled.connect(func(value: bool) -> void: player.camera_motion=value; player.save_settings())
	choices.add_child(motion)
	var mute := CheckButton.new()
	mute.text="Mute audio"
	mute.button_pressed=AudioServer.is_bus_mute(0)
	mute.toggled.connect(func(value: bool) -> void: AudioServer.set_bus_mute(0,value); player.save_settings())
	choices.add_child(mute)
	choices.add_child(label("Mouse sensitivity",18))
	var sensitivity := HSlider.new()
	sensitivity.min_value=0.0008
	sensitivity.max_value=0.006
	sensitivity.step=0.0001
	sensitivity.value=player.sensitivity
	sensitivity.value_changed.connect(func(value: float) -> void: player.sensitivity=value; player.save_settings())
	choices.add_child(sensitivity)
	button("Back to investigation",close_panel)

func _exit_tree() -> void:
	if is_instance_valid(ambience):
		ambience.stop()
		ambience.stream = null
	if is_instance_valid(player) and is_instance_valid(player.footstep):
		player.footstep.stop()
		player.footstep.stream = null


func dialogue_request(topic: String = "greeting") -> Dictionary:
	return {"turn_id": Crypto.new().generate_random_bytes(16).hex_encode(),
		"session_id": view.session_id, "expected_state_version": int(view.state_version),
		"npc_id": conversation_npc, "topic": topic}

func open_conversation(npc_id: String, topic: String = "greeting") -> void:
	if Bridge.busy:
		return
	conversation_npc = npc_id
	var opening_revision := panel_revision
	var response: Dictionary = await Bridge.call_api("/dialogue/topics", dialogue_request())
	if panel_revision != opening_revision:
		return
	if response.has("error"):
		subtitle.text = response.error
		return
	open_panel(response.speaker)
	conversation_status = label("Witness statement — unverified", 15)
	conversation_status.add_theme_color_override("font_color", Color("cfb989"))
	choices.add_child(conversation_status)
	conversation_line = label("Listening...", 20)
	conversation_line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	choices.add_child(conversation_line)
	conversation_topic = OptionButton.new()
	conversation_topic.custom_minimum_size.y = 40
	conversation_topic.clip_text = true
	for entry in response.topics:
		conversation_topic.add_item(entry.label)
		conversation_topic.set_item_metadata(conversation_topic.item_count - 1, entry.id)
		if entry.id == topic:
			conversation_topic.select(conversation_topic.item_count - 1)
	choices.add_child(conversation_topic)
	conversation_question = LineEdit.new()
	conversation_question.placeholder_text = "Your question about this topic (optional)"
	conversation_question.max_length = 500
	conversation_question.visible = response.get("adaptation_enabled", false)
	conversation_question.custom_minimum_size.y = 40
	conversation_question.text_submitted.connect(func(_text: String) -> void: ask_character())
	choices.add_child(conversation_question)
	button("Ask", ask_character)
	for action in view.commands:
		if action.target_id == npc_id and not action.action_id.begins_with("talk:"):
			button(action.label, perform_action.bind(action))
	if not response.history.is_empty():
		var last: Dictionary = response.history[-1]
		var previous := label("Previously: " + last.utterance, 15)
		previous.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		choices.add_child(previous)
	button("Back to investigation", close_panel)
	await ask_character()

func ask_character() -> void:
	if Bridge.busy or not is_instance_valid(conversation_topic) or not panel.visible:
		return
	var topic: String = conversation_topic.get_item_metadata(conversation_topic.selected)
	var body := dialogue_request(topic)
	body["question"] = conversation_question.text
	conversation_pending = false
	var active_revision := panel_revision
	var response: Dictionary = await Bridge.call_api("/dialogue", body)
	if panel_revision != active_revision or not panel.visible or not is_instance_valid(conversation_line):
		return
	if response.has("error"):
		conversation_line.text = response.error
		return
	apply_conversation(response)

func apply_conversation(response: Dictionary) -> void:
	conversation_turn = response.turn_id
	conversation_pending = response.adaptation == "pending"
	conversation_line.text = response.utterance
	conversation_status.text = response.emotion.capitalize() + " · Witness statement — unverified"

func poll_conversation() -> void:
	var turn_id := conversation_turn
	var response: Dictionary = await Bridge.call_api("/dialogue/turns/" + turn_id)
	if not panel.visible or conversation_turn != turn_id or not is_instance_valid(conversation_line):
		return
	if response.has("error"):
		conversation_pending = false
		return
	apply_conversation(response)
