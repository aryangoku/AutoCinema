extends "res://tests/runtime_smoke.gd"

func run() -> void:
	bridge = root.get_node("Bridge")
	bridge.view = await bridge.call_api("/start", {"resume": false, "template": "reference"})
	game = load("res://scenes/app/Game.tscn").instantiate()
	game.testing = true
	root.add_child(game)
	current_scene = game
	await process_frame
	await physics_frame
	if not check(game.loaded, "Dialogue test world did not load"):
		return
	if not await approach("item_manifest"):
		return
	await game.perform_action({"action_id": "act_read_manifest", "target_id": "item_manifest"})
	if not await approach("npc_marcus"):
		return
	var spoken: Dictionary = await game.perform_action({"action_id": "talk:npc_marcus", "target_id": "npc_marcus"})
	if not check(spoken.ok and game.panel.visible and not game.conversation_line.text.is_empty(), "Conversation did not open"):
		return
	if not check(not game.conversation_question.visible, "Offline conversation should use topics"):
		return
	var shown: Dictionary = await game.perform_action({"action_id": "discuss:npc_marcus:fact_manifest_after_disappearance", "target_id": "npc_marcus"})
	if not check(shown.ok and game.conversation_line.text.contains("remember you showing me"), "NPC did not acknowledge shown evidence"):
		return
	var facts: Array = game.view.known_facts.duplicate(true)
	await bridge.call_api("/save", {})
	var resumed: Dictionary = await bridge.call_api("/start", {"resume": true})
	game.apply_view(resumed, true)
	await physics_frame
	if not await approach("npc_marcus"):
		return
	await game.open_conversation("npc_marcus", "fact:fact_manifest_after_disappearance")
	if not check(game.conversation_line.text.contains("remember you showing me"), "NPC forgot the evidence after resume"):
		return
	if not check(game.view.known_facts == facts and not game.view.testimony.is_empty(), "Testimony altered evidence or was not persisted"):
		return
	game.close_panel()
	var journal_key := InputEventKey.new()
	journal_key.keycode = KEY_J
	journal_key.pressed = true
	await game._unhandled_input(journal_key)
	var has_testimony := false
	for child in game.choices.get_children():
		if child is Label and child.text.contains("Witness statements"):
			has_testimony = true
	if not check(has_testimony, "Journal did not distinguish witness statements"):
		return
	game.close_panel()
	if not await approach("loc_tavern"):
		return
	await game.perform_action({"action_id": "travel:loc_tavern", "target_id": "loc_tavern"})
	await physics_frame
	if not await approach("npc_elena"):
		return
	await game.open_conversation("npc_elena", "account")
	if not check(not game.conversation_line.text.contains("Elena helped") and game.conversation_topic.item_count == 3, "A hidden topic or secret leaked"):
		return
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://../generated/dialogue-preview.png")
	if not check(game.panel.get_global_rect().end.y <= 720, "Conversation panel overflows screen"):
		return
	print("PASS: 3D conversations, evidence sharing, remembered testimony, journal separation and secret gating")
	current_scene = null
	game.queue_free()
	game = null
	await create_timer(0.2).timeout
	quit(0)
