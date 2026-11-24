extends SceneTree

func _initialize() -> void:
	call_deferred("run")

func run() -> void:
	var bridge := root.get_node("Bridge")
	bridge.view = await bridge.call_api("/start", {"resume": false})
	if bridge.view.has("error"):
		quit(1)
		return
	var game: Node3D = load("res://scenes/app/Game.tscn").instantiate()
	game.testing = true
	root.add_child(game)
	await process_frame
	await physics_frame
	game.player.set_physics_process(false)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://../generated/harbor-preview.png")
	print("Rendered harbor preview")
	quit(0)
