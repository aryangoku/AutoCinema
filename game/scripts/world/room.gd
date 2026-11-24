extends Node3D
@export var palette := Color("243b45")
const Kit = preload("res://scripts/art/kit.gd")
var art: RefCounted
var beacon: Node3D
var outside := false

func _ready() -> void:
	art = Kit.new(self)
	outside = name in ["scene_harbor", "scene_lighthouse_ext"]
	lighting()
	art.box(Vector3(0,-0.3,0),Vector3(22,0.6,22),Color("626766") if outside else Color("624a33"),1 if outside else 0,true)
	if outside:
		for x in [-10.0,10.0]:
			art.box(Vector3(x,0.45,0),Vector3(0.35,0.9,20),Color("535c59"),1,true)
		art.box(Vector3(0,0.45,-10),Vector3(20,0.9,0.35),Color("535c59"),1,true)
		art.box(Vector3(0,1.8,10),Vector3(20,3.6,0.4),Color("665f50"),1,true)
		var water := PlaneMesh.new()
		water.size=Vector2(300,300)
		water.subdivide_width=40
		water.subdivide_depth=40
		var water_material := ShaderMaterial.new()
		water_material.shader=preload("res://assets/shaders/water.gdshader")
		art.mesh(water,Vector3(0,-1.3,-55),water_material)
		lighthouse(Vector3(0,-0.2,-30 if name=="scene_harbor" else -18))
		if name=="scene_harbor":
			harbor()
		else:
			grounds()
	else:
		interior()
	furniture()

func lighting() -> void:
	var world := WorldEnvironment.new()
	var environment := Environment.new()
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color=Color("263b4c")
	sky_material.sky_horizon_color=Color("4e646e")
	sky_material.ground_bottom_color=Color("18292f")
	sky_material.ground_horizon_color=Color("4b626b")
	var sky := Sky.new()
	sky.sky_material=sky_material
	environment.sky=sky
	environment.background_mode=Environment.BG_SKY
	environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color=Color("9baebd") if outside else Color("b9ab94")
	environment.ambient_light_energy=0.35 if outside else 0.35
	environment.tonemap_mode=Environment.TONE_MAPPER_FILMIC
	environment.fog_enabled=true
	environment.fog_sky_affect=0.35
	environment.fog_light_color=Color("4b626b") if outside else Color("504636")
	environment.fog_density=0.008 if outside else 0.002
	world.environment=environment
	add_child(world)
	var moon := DirectionalLight3D.new()
	moon.rotation_degrees=Vector3(-28,-32,0)
	moon.light_color=Color("bbceda")
	moon.light_energy=0.55 if outside else 0.2
	moon.shadow_enabled=true
	add_child(moon)

func harbor() -> void:
	house(Vector3(-15,0,-3),8,16,5.5,Color("867e6b"),"SALT LANTERN")
	house(Vector3(15,0,-4),8,13,6,Color("657170"),"HARBOR OFFICE")
	house(Vector3(0,0,14),22,7,5,Color("7b7060"),"BLACKWATER")
	# Quayside cargo and mooring structures outside the gameplay lanes.
	for x in [-9.4,9.4]:
		for z in [-8,-4,5,8]:
			art.cylinder(Vector3(x,0.35,z),0.12,0.7,Color("3d4240"),3)
		for z in [-8,8]:
			art.box(Vector3(x,2.2,z),Vector3(0.13,4.4,0.13),Color("3b413c"),3)
			art.lantern(Vector3(x,3.9,z),1.4)
	for i in range(4):
		art.crate(Vector3(-8.8+i*1.05,0,9),0.8)
	art.barrel(Vector3(8.8,0,8.8))
	art.barrel(Vector3(7.7,0,8.8))
	boat(Vector3(7,-0.7,-17))
	boat(Vector3(-9,-0.8,-23))
	for x in [-7,7]:
		art.box(Vector3(x,-0.5,-14),Vector3(2.4,0.25,8),Color("5c5446"))
		for z in [-12,-15,-18]:
			art.cylinder(Vector3(x-1,-0.4,z),0.14,2.0,Color("494b3f"))

func grounds() -> void:
	for i in range(18):
		var angle := i*TAU/18.0
		var radius := 13.0 + sin(i*2.0)*1.0
		art.sphere(Vector3(cos(angle)*radius,-0.7,sin(angle)*radius),Vector3(3.8,2.6,3.2),Color("555e58"),1)
	house(Vector3(-14,0,0),6,8,3.7,Color("7b8072"),"KEEPER'S COTTAGE")
	for x in [-9.4,9.4]:
		for z in [-8,-4,0,4,8]:
			art.box(Vector3(x,0.85,z),Vector3(0.13,1.7,0.13),Color("393e38"),3)
		art.box(Vector3(x,1.3,0),Vector3(0.08,0.08,18),Color("393e38"),3)
	art.lantern(Vector3(5.5,2.7,-8.7),1.5)
	art.crate(Vector3(-8.8,0,8.6))

func interior() -> void:
	var stone: bool = name=="scene_lighthouse_int"
	var wall_color := Color("888075") if stone else Color("85785e")
	for x in [-10,10]:
		art.box(Vector3(x,2.25,0),Vector3(0.4,4.5,20),wall_color,1 if stone else 2,true)
	for z in [-10,10]:
		art.box(Vector3(0,2.25,z),Vector3(20,4.5,0.4),wall_color,1 if stone else 2,true)
	art.box(Vector3(0,4.6,0),Vector3(20,0.3,20),Color("3d342b"))
	for z in [-8,-4,0,4,8]:
		art.box(Vector3(0,4.2,z),Vector3(20,0.3,0.25),Color("3c3026"))
	for x in [-9.7,9.7]:
		art.box(Vector3(x,0.65,0),Vector3(0.15,1.3,19.5),Color("413a2e"))
		for z in [-7,5]:
			art.lantern(Vector3(x,2.6,z),1.7)
	for x in [-6,0,6]:
		art.lantern(Vector3(x,3.7,0),1.6)
	if name=="scene_tavern":
		art.box(Vector3(0,0.65,-9.3),Vector3(17,1.3,0.9),Color("503725"))
		art.box(Vector3(0,1.32,-9.3),Vector3(17.3,0.12,1.1),Color("735236"))
		art.sign_text(Vector3(0,3.2,-9.7),"THE SALT LANTERN",2.0)
		for x in [-7,-5,-3,3,5,7]:
			art.box(Vector3(x,2.3,-9.6),Vector3(1.5,0.08,0.5),Color("4c3928"))
			for offset in [-0.4,0,0.4]:
				art.cylinder(Vector3(x+offset,2.55,-9.6),0.08,0.4,Color("334d34"),3,0.04)
		for x in [-8.8,8.8]:
			art.barrel(Vector3(x,0,8.6))
	elif name=="scene_archive":
		for x in [-8,-5,-2,2,5,8]:
			bookshelf(Vector3(x,0,-9.4))
		art.sign_text(Vector3(0,3.8,-9.6),"CIVIC RECORDS  â€¢  1891",1.5)
	else:
		for x in [-7,7]:
			art.box(Vector3(x,2.7,-9.7),Vector3(1.6,2,0.15),Color("263d47"),3)
			art.box(Vector3(x,2.7,-9.5),Vector3(0.08,2.1,0.16),Color("3e3931"))
			art.box(Vector3(x,2.7,-9.5),Vector3(1.7,0.08,0.16),Color("3e3931"))
		art.cylinder(Vector3(0,3.7,-7),1.1,0.45,Color("826e45"),3)
		art.lantern(Vector3(0,3.2,-7),2.2)
		art.sign_text(Vector3(0,2.7,-9.5),"KEEPER'S QUARTERS",1.3)

func bookshelf(at: Vector3) -> void:
	art.box(at+Vector3(0,1.5,0),Vector3(2.3,3,0.3),Color("382b22"))
	for y in [0.2,0.9,1.6,2.3,3.0]:
		art.box(at+Vector3(0,y,0.3),Vector3(2.4,0.09,0.65),Color("5c4531"))
		if y>2.9:
			continue
		for i in range(9):
			var color := Color("74654a") if i%3==0 else (Color("385452") if i%3==1 else Color("644039"))
			art.box(at+Vector3(-0.95+i*0.23,y+0.32,0.3),Vector3(0.16,0.53+sin(i)*0.05,0.35),color,5)

func house(at: Vector3, width: float, depth: float, height: float, color: Color, title: String) -> void:
	art.box(at+Vector3(0,height/2,0),Vector3(width,height,depth),color,2)
	art.box(at+Vector3(0,0.4,0),Vector3(width+0.2,0.8,depth+0.2),Color("4e5653"),1)
	for side in [-1,1]:
		var roof: MeshInstance3D = art.box(at+Vector3(side*width/4,height+0.7,0),Vector3(width*0.57,0.18,depth+0.8),Color("384447"),1)
		roof.rotation.z=-side*0.4
		for z in [-depth*0.3,depth*0.1,depth*0.35]:
			art.box(at+Vector3(side*(width/2+0.02),2.4,z),Vector3(0.08,1.7,1.2),Color("172d32"),3)
			art.box(at+Vector3(side*(width/2+0.07),2.4,z),Vector3(0.12,0.07,1.3),Color("655c49"))
			art.box(at+Vector3(side*(width/2+0.07),2.4,z),Vector3(0.12,1.8,0.07),Color("655c49"))
	art.box(at+Vector3(width*0.25,height+1.3,depth*0.2),Vector3(0.7,2.2,0.7),Color("665f56"),1)
	var sign_node: Label3D = art.sign_text(at+Vector3(0,height*0.6,depth/2+0.03),title,1.4)
	sign_node.modulate=Color("c6b68d")

func lighthouse(at: Vector3) -> void:
	art.cylinder(at+Vector3(0,0.8,0),3.3,1.6,Color("596360"),1)
	art.cylinder(at+Vector3(0,7,0),2.5,12.5,Color("a2a294"),1,1.7)
	for y in [3,6,9]:
		art.box(at+Vector3(0,y,2.3-y*0.04),Vector3(0.6,1.2,0.16),Color("26373c"),3)
	art.cylinder(at+Vector3(0,13.4,0),2.5,0.35,Color("313d3f"),3)
	art.cylinder(at+Vector3(0,14.2,0),1.65,1.4,Color("b8aa75"),3)
	art.cylinder(at+Vector3(0,15.3,0),2.2,0.8,Color("354247"),3,0.1)
	for i in range(16):
		var a := i*TAU/16.0
		art.cylinder(at+Vector3(cos(a)*2.3,13.9,sin(a)*2.3),0.035,0.9,Color("323b3a"),3)
	beacon=Node3D.new()
	beacon.position=at+Vector3(0,14.2,0)
	add_child(beacon)
	var beam := SpotLight3D.new()
	beam.light_color=Color("ffe2a2")
	beam.light_energy=6.0
	beam.spot_range=65
	beam.spot_angle=13
	beam.rotation.x=-0.1
	beacon.add_child(beam)
	art.lantern(at+Vector3(0,14.1,1.7),3.0)

func boat(at: Vector3) -> void:
	art.sphere(at,Vector3(2.7,1.1,6.3),Color("3e4c4a"),0)
	art.box(at+Vector3(0,0.45,0),Vector3(2.2,0.12,5),Color("746249"))
	art.box(at+Vector3(0,1.0,0.5),Vector3(1.6,1.2,1.8),Color("a09b7c"),2)
	art.box(at+Vector3(0,1.1,1.42),Vector3(1.1,0.5,0.05),Color("243c43"),3)
	art.cylinder(at+Vector3(0,2.8,-0.4),0.055,4.5,Color("6a5740"))

func _process(delta: float) -> void:
	if beacon:
		beacon.rotate_y(delta*0.18)

func furniture() -> void:
	var layouts: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://assets/layout.json"))
	var location: String=String(name).replace("scene_","loc_")
	for entry in layouts[location].get("furniture",[]):
		var at := Vector3(entry.position[0],0,entry.position[2])
		var body := StaticBody3D.new()
		body.position=at+Vector3(0,0.5,0)
		var collider := CollisionShape3D.new()
		var cylinder_shape := CylinderShape3D.new()
		cylinder_shape.radius=entry.radius
		cylinder_shape.height=1.0
		collider.shape=cylinder_shape
		body.add_child(collider)
		add_child(body)
		if entry.kind=="cargo":
			art.crate(at,0.95)
			art.crate(at+Vector3(0.05,0.95,0),0.7)
		else:
			art.cylinder(at+Vector3(0,0.85,0),0.85,0.13,Color("6d4e31"))
			art.cylinder(at+Vector3(0,0.42,0),0.12,0.8,Color("423323"))
			for side in [-1,1]:
				art.cylinder(at+Vector3(side*1.1,0.48,0),0.24,0.12,Color("59422c"))
				art.cylinder(at+Vector3(side*1.1,0.22,0),0.07,0.44,Color("47392a"))
			if entry.kind=="reading_table":
				art.box(at+Vector3(0.25,0.95,0),Vector3(0.35,0.06,0.45),Color("624733"),5)
				art.lantern(at+Vector3(-0.2,1.17,-0.2),0.7)
			else:
				for x in [-0.3,0.3]:
					art.cylinder(at+Vector3(x,0.99,0),0.06,0.18,Color("a29b83"),3)
