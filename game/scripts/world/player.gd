extends CharacterBody3D
var camera: Camera3D
var enabled := true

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
	camera.fov = 75
	camera.current = true
	add_child(camera)

func _unhandled_input(event: InputEvent) -> void:
	if enabled and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and event is InputEventMouseMotion:
		rotate_y(-event.relative.x * 0.0025)
		camera.rotation.x = clamp(camera.rotation.x - event.relative.y * 0.0025, -1.3, 1.3)

func _physics_process(delta: float) -> void:
	var direction := Vector3.ZERO
	if enabled and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var x := float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
		var z := float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W))
		direction = (transform.basis * Vector3(x, 0, z)).normalized()
	velocity.x = direction.x * 4.0
	velocity.z = direction.z * 4.0
	velocity.y -= 20.0 * delta
	move_and_slide()
	position.x = clamp(position.x, -9.0, 9.0)
	position.z = clamp(position.z, -9.0, 9.0)

func target() -> String:
	var query := PhysicsRayQueryParameters3D.create(camera.global_position, camera.global_position - camera.global_basis.z * 3.4)
	query.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return ""
	return str(hit.collider.get_meta("entity_id", ""))
