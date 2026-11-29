extends Node3D
## Escena de desarrollo: recorre vistas del mundo para capturas (Movie Maker).
## Args: --views=<n por vista> ; las vistas se definen abajo.
var terrain: Terrain
var cam: Camera3D
var frames_per_view := 4
var views := [
	# [posición, mirar a]
	[Vector3(86, 0, 420), Vector3(40, 0, 250), 2.0],      # claro hacia la aldea
	[Vector3(-20, 0, 120), Vector3(0, 60, -560), 3.0],    # aldea hacia el monte
	[Vector3(-380, 0, 60), Vector3(-700, 0, 150), 2.5],   # entrada a la ciénaga
	[Vector3(300, 0, 380), Vector3(500, 0, 560), 4.0],    # hacia el lago
	[Vector3(-300, 0, -330), Vector3(-640, 40, -600), 4.0], # hacia la mano
	[Vector3(200, 160, 300), Vector3(0, 0, -200), 0.0],   # vista aérea
]

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--fpv="): frames_per_view = int(a.substr(6))
	terrain = Terrain.new(); add_child(terrain)
	add_child(Atmosphere.new())
	cam = Camera3D.new(); cam.fov = 70; cam.far = 4000; add_child(cam)
	_set_view(0)

func _set_view(i: int) -> void:
	var v: Array = views[i % views.size()]
	var p: Vector3 = v[0]
	if v[2] > 0.0:
		p.y = terrain.height_at(p.x, p.z) + v[2]
	var t: Vector3 = v[1]
	t.y += terrain.height_at(t.x, t.z)
	cam.global_position = p
	cam.look_at(t)

func _process(_d: float) -> void:
	var f := Engine.get_process_frames()
	_set_view(int(f / frames_per_view))
