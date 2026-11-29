extends Node3D
## Inspección del mundo de 8 km a ras de suelo (Movie Maker): una vista cada N fotogramas.
var terrain: Terrain
var cam: Camera3D
var fpv := 4
# [posición xz + altura sobre el suelo, punto al que mirar (xz + altura extra), nombre]
var views := [
	[Vector3(60, 3, 160), Vector3(0, 250, -2400), "aldea_hacia_monte"],
	[Vector3(-700, 6, 1100), Vector3(-1150, 40, 750), "gigantes"],
	[Vector3(2700, 3, -400), Vector3(3200, 10, -900), "dunas"],
	[Vector3(120, 4, -1650), Vector3(0, 200, -2300), "ladera_monte"],
	[Vector3(-2050, 4, -2250), Vector3(-2400, -60, -2700), "abismo_mano"],
	[Vector3(-2600, 5, -1000), Vector3(-3000, 80, -1350), "terrazas"],
	[Vector3(1650, 4, 2700), Vector3(1700, 0, 2000), "lago"],
	[Vector3(-1800, 3, 300), Vector3(-2400, 0, 100), "cienaga"],
	[Vector3(0, 700, 3600), Vector3(0, 0, 0), "aerea_sur"],
	[Vector3(3600, 500, -3600), Vector3(0, 0, 0), "aerea_noreste"],
]

func _ready() -> void:
	terrain = Terrain.new()
	terrain.hm_path = "res://assets/world8k_check/height.r32"
	terrain.splat_path = "res://assets/world8k_check/splat.png"
	terrain.HM_SIZE = 4097
	terrain.hm_step = 8128.0 / 4096.0
	terrain.with_collision = false
	add_child(terrain)
	add_child(Atmosphere.new())
	cam = Camera3D.new(); cam.fov = 70; cam.far = 9000; add_child(cam)
	_set_view(0)

func _set_view(i: int) -> void:
	var v: Array = views[clampi(i, 0, views.size() - 1)]
	var p: Vector3 = v[0]
	p.y += terrain.height_at(p.x, p.z)
	var t: Vector3 = v[1]
	t.y += terrain.height_at(t.x, t.z)
	cam.global_position = p
	cam.look_at(t)

var _n := 0
func _process(_d: float) -> void:
	_set_view(int(_n / fpv))
	_n += 1
