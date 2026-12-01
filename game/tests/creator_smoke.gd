extends SceneTree
var creator: Control
var bridge: Node

func _initialize() -> void:
	call_deferred("run")

func check(condition: bool, message: String) -> bool:
	if not condition:
		push_error(message)
		quit(1)
	return condition

func wait_for_status(expected: String) -> bool:
	for _step in range(150):
		if creator.job.get("status") == expected:
			return true
		if creator.job.get("status") == "FAILED":
			return check(false, "Creator job failed: " + str(creator.job))
		await create_timer(0.1).timeout
	return check(false, "Timed out waiting for " + expected + ": " + str(creator.job))

func run() -> void:
	bridge = root.get_node("Bridge")
	change_scene_to_file("res://scenes/app/MainMenu.tscn")
	await process_frame
	await process_frame
	if not check(current_scene.creator_button != null, "Creator entry is missing"):
		return
	current_scene.creator_button.pressed.emit()
	await process_frame
	await process_frame
	creator = current_scene
	while bridge.busy:
		await process_frame
	if not check(creator.generate_button.disabled, "Empty premise should be disabled"):
		return
	creator.premise.text = "The harbor bell falls silent during a relief shipment."
	creator.premise.text_changed.emit()
	creator.generate_button.pressed.emit()
	if not await wait_for_status("AWAITING_REVIEW"):
		return
	if not check(creator.job.live == false, "CI must use the explicit offline fixture"):
		return
	if not check(creator.build_button.visible and not creator.play_button.visible, "Review must precede build"):
		return
	if not check(creator.preview_title.text == "The Silent Bell", "Public outline missing"):
		return
	if not check(not creator.preview_text.text.contains("diverted the relief"), "Private truth leaked into preview"):
		return
	if not check(creator.generate_button.get_global_rect().end.y < 680, "Creator controls overflow the viewport"):
		return
	var reviewed_id: String = bridge.creator_job_id
	await creator._cancel()
	if not check(creator.job.status == "CANCELLED", "Outline cancellation failed"):
		return
	await creator._retry()
	if not await wait_for_status("AWAITING_REVIEW"):
		return
	if not check(bridge.creator_job_id != reviewed_id, "Retry must create a bounded new attempt"):
		return
	# Leaving the screen preserves the outline and its job ID.
	creator._back()
	await process_frame
	await process_frame
	current_scene.creator_button.pressed.emit()
	await process_frame
	await process_frame
	creator = current_scene
	if not await wait_for_status("AWAITING_REVIEW"):
		return
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://../generated/creator-preview.png")
	creator.build_button.pressed.emit()
	if not await wait_for_status("READY"):
		return
	if not check(creator.play_button.visible and not creator.build_button.visible, "Ready state missing play control"):
		return
	creator.play_button.pressed.emit()
	for _step in range(100):
		await create_timer(0.1).timeout
		if current_scene != creator and current_scene != null and current_scene.get("loaded") == true:
			break
	if not check(current_scene != creator and bridge.view.world_title == "The Silent Bell", "Play did not load the generated world"):
		return
	current_scene.queue_free()
	await create_timer(0.2).timeout
	print("PASS: creator outline, review, cancel/retry, return, compile and play (offline fixture)")
	quit(0)
