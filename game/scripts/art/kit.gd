extends RefCounted
const SURFACE = preload("res://assets/shaders/surface.gdshader")
var materials: Dictionary = {}
var host: Node3D

func _init(parent: Node3D) -> void:
	host = parent

func mat(color: Color, kind: int = 0) -> ShaderMaterial:
	var key := str(color) + ":" + str(kind)
	if not materials.has(key):
		var material := ShaderMaterial.new()
		material.shader = SURFACE
		material.set_shader_parameter("base_color", color)
		material.set_shader_parameter("surface_kind", kind)
		materials[key] = material
	return materials[key]

func mesh(shape: Mesh, at: Vector3, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = shape
	node.position = at
	node.material_override = material
	host.add_child(node)
	return node

func box(at: Vector3, size: Vector3, color: Color, kind: int = 0, solid: bool = false) -> MeshInstance3D:
	var shape := BoxMesh.new()
	shape.size = size
	var visual := mesh(shape, at, mat(color, kind))
	if solid:
		var body := StaticBody3D.new()
		var collision := CollisionShape3D.new()
		var geometry := BoxShape3D.new()
		geometry.size = size
		collision.shape = geometry
		body.add_child(collision)
		visual.add_child(body)
	return visual

func cylinder(at: Vector3, radius: float, height: float, color: Color, kind: int = 0, top: float = -1.0) -> MeshInstance3D:
	var shape := CylinderMesh.new()
	shape.top_radius = radius if top < 0.0 else top
	shape.bottom_radius = radius
	shape.height = height
	shape.radial_segments = 20
	return mesh(shape, at, mat(color, kind))

func sphere(at: Vector3, scale_value: Vector3, color: Color, kind: int = 2) -> MeshInstance3D:
	var shape := SphereMesh.new()
	shape.radius = 0.5
	shape.height = 1.0
	shape.radial_segments = 16
	shape.rings = 8
	var node := mesh(shape, at, mat(color, kind))
	node.scale = scale_value
	return node

func sign_text(at: Vector3, text: String, width: float = 1.0) -> Label3D:
	var label := Label3D.new()
	label.text = text
	label.position = at
	label.font_size = 48
	label.pixel_size = 0.003 * width
	label.modulate = Color("d8c69c")
	label.outline_size = 2
	host.add_child(label)
	return label

func lantern(at: Vector3, energy: float = 1.2) -> void:
	box(at, Vector3(0.25,0.42,0.25), Color("29312e"), 3)
	var material := StandardMaterial3D.new()
	material.albedo_color = Color("ffbf65")
	material.emission_enabled = true
	material.emission = Color("ffb658")
	material.emission_energy_multiplier = 1.7
	var shape := BoxMesh.new()
	shape.size = Vector3(0.2,0.28,0.26)
	mesh(shape, at, material)
	var light := OmniLight3D.new()
	light.position = at + Vector3(0,0.1,0.2)
	light.light_color = Color("ffc47a")
	light.light_energy = energy
	light.omni_range = 7
	host.add_child(light)

func barrel(at: Vector3) -> void:
	cylinder(at+Vector3(0,0.55,0),0.45,1.1,Color("58412b"),0,0.4)
	for y in [0.16,0.87]:
		cylinder(at+Vector3(0,y,0),0.455,0.07,Color("303332"),3)
	cylinder(at+Vector3(0,1.11,0),0.39,0.04,Color("483727"))

func crate(at: Vector3, size: float = 0.9) -> void:
	box(at+Vector3(0,size/2,0),Vector3.ONE*size,Color("665039"))
	for x in [-0.42,0.42]:
		box(at+Vector3(x*size,size/2,size*0.51),Vector3(0.09,size,0.05),Color("8b7150"))
	box(at+Vector3(0,size/2,size*0.54),Vector3(size*1.1,0.09,0.05),Color("8b7150")).rotation.z=0.65
