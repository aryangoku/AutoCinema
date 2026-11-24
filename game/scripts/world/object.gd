extends Node3D
@export var object_kind := "prop"
var entity_id := ""
var display_name := ""
const Kit = preload("res://scripts/art/kit.gd")
var art: RefCounted
var rig: Node3D
var title: Label3D
var idle_time := 0.0

func _ready() -> void:
	var body := StaticBody3D.new()
	body.set_meta("entity_id",entity_id)
	add_child(body)
	var collision := CollisionShape3D.new()
	if object_kind=="npc":
		var shape := CapsuleShape3D.new()
		shape.radius=0.35
		shape.height=1.7
		collision.shape=shape
		collision.position.y=0.85
	else:
		var shape := BoxShape3D.new()
		shape.size=Vector3(0.85,0.9,0.85) if object_kind=="prop" else Vector3(1.1,2.1,0.5)
		collision.shape=shape
		collision.position.y=shape.size.y/2
	body.add_child(collision)
	rig=Node3D.new()
	add_child(rig)
	art=Kit.new(rig)
	if object_kind=="npc":
		person()
	elif object_kind=="portal":
		wayfinding()
	elif object_kind=="door":
		lock_frame()
	else:
		clue()
	title=Label3D.new()
	title.text=display_name
	title.position.y=2.1 if object_kind=="npc" else 1.45
	title.font_size=32
	title.pixel_size=0.003
	title.modulate=Color("e2cfa5")
	title.billboard=BaseMaterial3D.BILLBOARD_ENABLED
	title.visible=false
	add_child(title)

func person() -> void:
	var coat := Color("504b3c") if entity_id=="npc_marcus" else (Color("473c46") if entity_id=="npc_elena" else Color("344b4c"))
	var skin := Color("ad8063") if entity_id=="npc_marcus" else Color("c3967a")
	for x in [-0.12,0.12]:
		art.box(Vector3(x,0.09,0.06),Vector3(0.18,0.18,0.32),Color("292725"),3)
		art.cylinder(Vector3(x,0.42,0),0.095,0.62,Color("373937"),5)
	art.cylinder(Vector3(0,0.89,0),0.26,0.52,coat,5,0.21)
	art.sphere(Vector3(0,1.22,0),Vector3(0.52,0.61,0.32),coat,5)
	art.box(Vector3(0,1.22,0.17),Vector3(0.05,0.5,0.03),Color("292c29"),5)
	for y in [1.1,1.25,1.4]:
		art.sphere(Vector3(0.06,y,0.18),Vector3.ONE*0.025,Color("b0a184"),3)
	for side in [-1,1]:
		var arm: MeshInstance3D=art.cylinder(Vector3(side*0.31,1.12,0),0.085,0.59,coat,5,0.075)
		arm.rotation.z=side*0.12
		art.sphere(Vector3(side*0.34,0.79,0.03),Vector3(0.12,0.19,0.13),skin)
	art.cylinder(Vector3(0,1.52,0),0.07,0.15,skin)
	art.sphere(Vector3(0,1.7,0),Vector3(0.27,0.35,0.27),skin)
	art.sphere(Vector3(0,1.78,-0.03),Vector3(0.29,0.24,0.25),Color("36302b"),5)
	art.sphere(Vector3(0,1.69,0.136),Vector3(0.055,0.08,0.07),skin)
	for side in [-1,1]:
		art.sphere(Vector3(side*0.061,1.73,0.121),Vector3(0.025,0.018,0.018),Color("282c29"))
		art.sphere(Vector3(side*0.135,1.68,0),Vector3(0.035,0.075,0.05),skin)
	art.box(Vector3(0,1.61,0.117),Vector3(0.063,0.012,0.012),Color("795544"),5)
	if entity_id=="npc_marcus":
		art.cylinder(Vector3(0,1.9,0),0.17,0.12,Color("3b4440"),5)
		art.box(Vector3(0,1.85,0.12),Vector3(0.31,0.025,0.19),Color("3b4440"),5)
	elif entity_id=="npc_elena":
		art.box(Vector3(0,0.94,0.255),Vector3(0.35,0.58,0.025),Color("b0a48c"),5)
	else:
		for side in [-1,1]:
			art.box(Vector3(side*0.065,1.73,0.14),Vector3(0.085,0.05,0.008),Color("4b493e"),3)

func wayfinding() -> void:
	art.box(Vector3(0,0.8,0),Vector3(0.12,1.6,0.12),Color("514c3c"))
	art.box(Vector3(0,1.55,0),Vector3(1.05,0.58,0.16),Color("5a5443"))
	var wording := display_name.replace("The Salt Lantern Tavern","Salt Lantern\nTavern").replace("Lighthouse Grounds","Lighthouse\nGrounds").replace("Lighthouse Interior","Lighthouse\nInterior").replace("Leave Blackwater Harbor","Ferry departure\nLeave town")
	var sign_node: Label3D=art.sign_text(Vector3(0,1.56,0.09),wording,0.65)
	sign_node.font_size=32
	art.box(Vector3(0,0.05,0),Vector3(0.55,0.1,0.45),Color("59615b"),1)

func lock_frame() -> void:
	for x in [-0.48,0.48]:
		art.box(Vector3(x,1.05,0),Vector3(0.14,2.1,0.35),Color("6c6b5e"),1)
	art.box(Vector3(0,2.07,0),Vector3(1.1,0.16,0.35),Color("6c6b5e"),1)
	art.box(Vector3(0,1,0),Vector3(0.82,1.95,0.1),Color("3c433c"))
	for y in [0.3,1.6]:
		art.box(Vector3(0,y,0.07),Vector3(0.8,0.07,0.05),Color("343e39"),3)
	art.box(Vector3(0.25,1.0,0.12),Vector3(0.13,0.2,0.1),Color("86764c"),3)

func clue() -> void:
	for x in [-0.32,0.32]:
		for z in [-0.3,0.3]:
			art.box(Vector3(x,0.38,z),Vector3(0.07,0.76,0.07),Color("4e4030"))
	art.box(Vector3(0,0.78,0),Vector3(0.82,0.1,0.78),Color("6f593d"))
	match entity_id:
		"item_key":
			var ring := TorusMesh.new()
			ring.inner_radius=0.035
			ring.outer_radius=0.065
			art.mesh(ring,Vector3(-0.08,0.86,0),art.mat(Color("9d8150"),3))
			art.box(Vector3(0.06,0.86,0),Vector3(0.23,0.025,0.025),Color("9d8150"),3)
			art.box(Vector3(0.14,0.86,0.03),Vector3(0.05,0.025,0.075),Color("9d8150"),3)
		"item_cable":
			for i in range(3):
				var coil := TorusMesh.new()
				coil.inner_radius=0.13+i*0.025
				coil.outer_radius=0.15+i*0.025
				art.mesh(coil,Vector3(0,0.86,0),art.mat(Color("303932"),3))
			art.box(Vector3(0.28,0.9,0.1),Vector3(0.12,0.13,0.18),Color("7b6d44"),3)
		"item_journal":
			art.box(Vector3(0,0.87,0),Vector3(0.34,0.07,0.46),Color("704735"),5)
			art.box(Vector3(0.01,0.875,0),Vector3(0.32,0.035,0.42),Color("bfb291"),4)
			art.box(Vector3(0,0.91,0),Vector3(0.34,0.015,0.46),Color("704735"),5)
		_:
			for i in range(3 if entity_id=="item_archive_note" else 1):
				art.box(Vector3(i*0.02,0.841+i*0.006,0),Vector3(0.43,0.007,0.57),Color("c7bb99"),4)
			for i in range(7):
				art.box(Vector3(0,0.865,-0.18+i*0.05),Vector3(0.3,0.002,0.007),Color("67634d"),4)

func _process(delta: float) -> void:
	idle_time+=delta
	if object_kind=="npc":
		rig.scale.y=1.0+sin(idle_time*1.5)*0.002
	var camera := get_viewport().get_camera_3d()
	if camera and title:
		title.visible=object_kind!="portal" and camera.global_position.distance_to(global_position+Vector3(0,1,0))<3.7
