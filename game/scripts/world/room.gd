extends Node3D
@export var palette := Color("243b45")

func block(at: Vector3, size: Vector3, color: Color, solid: bool = true) -> void:
	var body := StaticBody3D.new()
	body.position = at
	add_child(body)
	var visual := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	visual.mesh = mesh
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = 0.9
	visual.material_override = material
	body.add_child(visual)
	var collider := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collider.shape = shape
	collider.disabled = not solid
	body.add_child(collider)

func _ready() -> void:
	block(Vector3(0, -0.3, 0), Vector3(22, 0.6, 22), palette)
	var outdoors: bool = name in ["scene_harbor", "scene_lighthouse_ext"]
	var wall_height := 1.0 if outdoors else 3.0
	block(Vector3(-10, wall_height / 2, 0), Vector3(0.4, wall_height, 20), palette.lightened(0.1))
	block(Vector3(10, wall_height / 2, 0), Vector3(0.4, wall_height, 20), palette.lightened(0.1))
	block(Vector3(0, wall_height / 2, -10), Vector3(20, wall_height, 0.4), palette.lightened(0.1))
	block(Vector3(0, wall_height / 2, 10), Vector3(20, wall_height, 0.4), palette.lightened(0.1))
	# Decorative architecture is outside the traversable square.
	for x in [-9.5, 9.5]:
		for z in [-8, -4, 0, 4, 8]:
			block(Vector3(x, 2, z), Vector3(0.3, 4, 0.3), palette.darkened(0.3))
	for z in range(-9, 10, 2):
		block(Vector3(0, 0.005, z), Vector3(19, 0.01, 0.025), palette.lightened(0.2), false)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-55, -25, 0)
	light.light_color = Color("d2ded9")
	light.light_energy = 1.0
	light.shadow_enabled = true
	add_child(light)
	var environment := WorldEnvironment.new()
	var settings := Environment.new()
	settings.background_mode = Environment.BG_COLOR
	settings.background_color = palette.darkened(0.6)
	settings.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	settings.ambient_light_color = Color("aac1c7")
	settings.ambient_light_energy = 0.65
	environment.environment = settings
	add_child(environment)

	if outdoors:
		block(Vector3(0, -0.7, 0), Vector3(180, 0.1, 180), Color("153941"), false)
		for x in [-14, -11, 11, 14]:
			for z in [-8, 0, 8]:
				block(Vector3(x, -0.3, z), Vector3(0.45, 3.6, 0.45), Color("493f31"), false)
		# Lighthouse silhouette beyond the navigation boundary.
		cylinder(Vector3(0, 5, -17), 2.0, 11, Color("b8b7a6"))
		cylinder(Vector3(0, 11, -17), 2.5, 0.7, Color("34464b"))
		cylinder(Vector3(0, 12, -17), 1.5, 1.8, Color("f8d48c"))
		var beacon := OmniLight3D.new()
		beacon.position = Vector3(0, 12, -17)
		beacon.light_color = Color("ffd997")
		beacon.light_energy = 4
		beacon.omni_range = 30
		add_child(beacon)
	elif name == "scene_tavern":
		block(Vector3(0, 1.05, -9.2), Vector3(16, 2.1, 0.8), Color("4b3023"), false)
		for x in [-8, -5, 5, 8]:
			block(Vector3(x, 2.2, -9.1), Vector3(1.4, 1.3, 0.1), Color("b48b50"), false)
		block(Vector3(0, 3.6, 0), Vector3(20, 0.3, 20), Color("372a25"), false)
	elif name == "scene_archive":
		for x in [-8, -5, -2, 2, 5, 8]:
			block(Vector3(x, 1.5, -9.5), Vector3(2.3, 3, 0.3), Color("443a31"), false)
			for y in [0.5, 1.1, 1.7, 2.3]:
				for offset in [-0.7, -0.35, 0, 0.35, 0.7]:
					block(Vector3(x+offset, y, -9.2), Vector3(0.24, 0.5, 0.24), Color("8b7560") if offset < 0 else Color("496d70"), false)
	else:
		cylinder(Vector3(0, 4, 0), 1.7, 0.6, Color("f2c976"))
		for x in [-7, 7]:
			block(Vector3(x, 2.5, -9.6), Vector3(2, 2, 0.15), Color("7499a0"), false)
	var lamp := OmniLight3D.new()
	lamp.position = Vector3(0, 4, 0)
	lamp.light_color = Color("ffe0a3")
	lamp.light_energy = 2.0
	lamp.omni_range = 14
	add_child(lamp)

func cylinder(at: Vector3, radius: float, height: float, color: Color) -> void:
	var visual := MeshInstance3D.new()
	var mesh := CylinderMesh.new()
	mesh.top_radius = radius * 0.85
	mesh.bottom_radius = radius
	mesh.height = height
	visual.mesh = mesh
	visual.position = at
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	material.roughness = 0.85
	visual.material_override = material
	add_child(visual)
