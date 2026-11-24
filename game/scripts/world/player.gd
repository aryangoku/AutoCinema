extends CharacterBody3D
var camera: Camera3D
var enabled := true
var camera_motion := false
var sensitivity := 0.0025
var footstep: AudioStreamPlayer
var flashlight: SpotLight3D
var step_clock := 0.0
var bob_time := 0.0

func _ready() -> void:
	var collider := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.3
	capsule.height = 1.8
	collider.shape = capsule
	collider.position.y = 0.9
	add_child(collider)
	camera = Camera3D.new()
	camera.position.y = 1.6
	camera.fov = 72
	camera.current = true
	add_child(camera)
	flashlight=SpotLight3D.new()
	flashlight.position=Vector3(0.18,-0.16,0)
	flashlight.light_color=Color("f4e4c6")
	flashlight.light_energy=2.0
	flashlight.spot_range=14
	flashlight.spot_angle=25
	flashlight.shadow_enabled=true
	flashlight.visible=false
	camera.add_child(flashlight)
	footstep=AudioStreamPlayer.new()
	footstep.stream=preload("res://assets/audio/footstep.wav")
	footstep.volume_db=-17
	add_child(footstep)
	var config := ConfigFile.new()
	if config.load("user://settings.cfg")==OK:
		camera_motion=config.get_value("comfort","camera_motion",false)
		sensitivity=clamp(float(config.get_value("controls","sensitivity",0.0025)),0.0008,0.006)
		AudioServer.set_bus_mute(0,config.get_value("audio","muted",false))

func save_settings() -> void:
	var config := ConfigFile.new()
	config.set_value("comfort","camera_motion",camera_motion)
	config.set_value("controls","sensitivity",sensitivity)
	config.set_value("audio","muted",AudioServer.is_bus_mute(0))
	config.save("user://settings.cfg")

func _unhandled_input(event: InputEvent) -> void:
	if not enabled:
		return
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F:
		flashlight.visible = not flashlight.visible
	elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		rotate_y(-event.relative.x * sensitivity)
		camera.rotation.x = clamp(camera.rotation.x - event.relative.y * sensitivity, -1.3, 1.3)

func _physics_process(delta: float) -> void:
	var direction := Vector3.ZERO
	var walking := enabled and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	if walking:
		var x := float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
		var z := float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W))
		direction = (transform.basis * Vector3(x, 0, z)).normalized()
	var speed := 4.7 if Input.is_physical_key_pressed(KEY_SHIFT) else 3.2
	velocity.x=move_toward(velocity.x,direction.x*speed,delta*18.0) if walking else 0.0
	velocity.z=move_toward(velocity.z,direction.z*speed,delta*18.0) if walking else 0.0
	velocity.y -= 20.0 * delta
	move_and_slide()
	position.x = clamp(position.x, -9.0, 9.0)
	position.z = clamp(position.z, -9.0, 9.0)
	var moving := Vector2(velocity.x,velocity.z).length()>0.5 and is_on_floor()
	if moving:
		bob_time+=delta*speed*2.5
		step_clock+=delta
		if step_clock>(0.36 if speed>4 else 0.53):
			step_clock=0.0
			footstep.pitch_scale=1.0+sin(bob_time)*0.07
			footstep.play()
	camera.position.y=lerp(camera.position.y,1.6+(sin(bob_time)*0.016 if camera_motion and moving else 0.0),min(1.0,delta*10))

func target() -> String:
	var query := PhysicsRayQueryParameters3D.create(camera.global_position, camera.global_position - camera.global_basis.z * 3.4)
	query.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return ""
	return str(hit.collider.get_meta("entity_id", ""))
