extends Node3D
@export var object_kind := "prop"
var entity_id := ""
var display_name := ""

func _ready() -> void:
	var body := StaticBody3D.new()
	body.set_meta("entity_id", entity_id)
	add_child(body)
	var mesh := MeshInstance3D.new()
	var collision := CollisionShape3D.new()
	var material := StandardMaterial3D.new()
	material.albedo_color = Color("ba9a61")
	if object_kind == "npc":
		var shape := CapsuleMesh.new()
		shape.radius = 0.35
		shape.height = 1.7
		mesh.mesh = shape
		mesh.position.y = 0.85
		var capsule := CapsuleShape3D.new()
		capsule.radius = 0.35
		capsule.height = 1.7
		collision.shape = capsule
		collision.position.y = 0.85
		material.albedo_color = Color("587f87")
	else:
		var shape := BoxMesh.new()
		shape.size = Vector3(0.85, 0.9, 0.85)
		if object_kind in ["portal", "door"]:
			shape.size = Vector3(1.1, 2.1, 0.5)
			material.albedo_color = Color("426466") if object_kind == "portal" else Color("9e773e")
		mesh.mesh = shape
		mesh.position.y = shape.size.y / 2
		var box := BoxShape3D.new()
		box.size = shape.size
		collision.shape = box
		collision.position = mesh.position
	mesh.material_override = material
	body.add_child(mesh)
	body.add_child(collision)
	var label := Label3D.new()
	label.text = display_name
	label.position.y = 2.6
	label.font_size = 40
	label.pixel_size = 0.008
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = false
	add_child(label)
