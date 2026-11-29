class_name Terrain
extends Node3D
## Terreno del mundo: carga alturas (1 m por muestra), colisión HeightMapShape3D y
## render por clipmap de 6 niveles que sigue a la cámara activa.

@export var hm_path := "res://assets/world/height.r32"
@export var splat_path := "res://assets/world/splat.png"
@export var HM_SIZE := 2049
@export var hm_step := 1.0          # metros por muestra
@export var with_collision := true
var HALF := 1024.0
var WORLD_SIZE := 2048.0
const LEVELS := 7
const GRID_M := 64          # medio ancho de cada nivel en celdas

var heights: PackedFloat32Array
var height_tex: ImageTexture
var material: ShaderMaterial
var _levels: Array[MeshInstance3D] = []
var _spacings: Array[float] = []
var body: StaticBody3D


func _ready() -> void:
	add_to_group("terrain")
	WORLD_SIZE = (HM_SIZE - 1) * hm_step
	HALF = WORLD_SIZE * 0.5
	_load_heights()
	_build_collision()
	_build_material()
	_build_levels()
	Events.settings_changed.connect(_apply_settings)
	_apply_settings()


func _load_heights() -> void:
	var f := FileAccess.open(hm_path, FileAccess.READ)
	var bytes := f.get_buffer(HM_SIZE * HM_SIZE * 4)
	heights = bytes.to_float32_array()
	var img := Image.create_from_data(HM_SIZE, HM_SIZE, false, Image.FORMAT_RF, bytes)
	height_tex = ImageTexture.create_from_image(img)


func _build_collision() -> void:
	if not with_collision:
		return
	body = StaticBody3D.new()
	body.name = "TerrainBody"
	body.collision_layer = 1
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	var shape := HeightMapShape3D.new()
	shape.map_width = HM_SIZE
	shape.map_depth = HM_SIZE
	shape.map_data = heights
	cs.shape = shape
	body.add_child(cs)
	body.set_meta("superficie", "tierra")
	add_child(body)


func _build_material() -> void:
	material = ShaderMaterial.new()
	material.shader = load("res://src/world/terrain.gdshader")
	material.set_shader_parameter("heightmap", height_tex)
	material.set_shader_parameter("splatmap", load(splat_path))
	material.set_shader_parameter("hm_size", float(HM_SIZE))
	material.set_shader_parameter("hm_half", HALF)
	material.set_shader_parameter("hm_step", hm_step)
	material.set_shader_parameter("albedo_arr", load("res://assets/textures/terrain_albedo.png"))
	material.set_shader_parameter("normal_arr", load("res://assets/textures/terrain_normal.png"))
	var nt := NoiseTexture2D.new()
	nt.width = 512; nt.height = 512; nt.seamless = true; nt.generate_mipmaps = true
	var fn := FastNoiseLite.new(); fn.frequency = 0.008; fn.fractal_octaves = 4
	nt.noise = fn
	material.set_shader_parameter("macro_noise", nt)


func _build_levels() -> void:
	for l in LEVELS:
		var s := pow(2.0, l)
		var mi := MeshInstance3D.new()
		mi.name = "Lod%d" % l
		mi.mesh = _make_grid(s, l == 0)
		mi.material_override = material
		mi.custom_aabb = AABB(Vector3(-8192, -800, -8192), Vector3(16384, 2000, 16384))
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		mi.set_instance_shader_parameter("lod_spacing", s)
		mi.set_instance_shader_parameter("lod_extent", GRID_M * s)
		mi.set_instance_shader_parameter("lod_last", 1.0 if l == LEVELS - 1 else 0.0)
		add_child(mi)
		_levels.append(mi)
		_spacings.append(s)


## Malla de rejilla (o anillo con agujero) en espacio local, celdas de tamaño s.
func _make_grid(s: float, full: bool) -> ArrayMesh:
	var n := GRID_M * 2
	var hole := GRID_M / 2 - 1      # solape de una celda con el nivel fino
	var verts := PackedVector3Array()
	var idx := PackedInt32Array()
	var map := {}
	var vi := 0
	for z in range(-GRID_M, GRID_M + 1):
		for x in range(-GRID_M, GRID_M + 1):
			verts.append(Vector3(x * s, 0.0, z * s))
			map[Vector2i(x, z)] = vi
			vi += 1
	for z in range(-GRID_M, GRID_M):
		for x in range(-GRID_M, GRID_M):
			if not full and x >= -hole and x < hole and z >= -hole and z < hole:
				continue
			var a: int = map[Vector2i(x, z)]
			var b: int = map[Vector2i(x + 1, z)]
			var c: int = map[Vector2i(x, z + 1)]
			var d: int = map[Vector2i(x + 1, z + 1)]
			# diagonal alternada para que el morph quede simétrico
			if (x + z) & 1 == 0:
				idx.append_array([a, b, d, a, d, c])
			else:
				idx.append_array([a, b, c, b, d, c])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = verts
	var normals := PackedVector3Array()
	normals.resize(verts.size())
	normals.fill(Vector3.UP)
	arr[Mesh.ARRAY_NORMAL] = normals
	arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m


func _process(_delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var cp := cam.global_position
	for l in _levels.size():
		var snap := _spacings[l] * 2.0
		_levels[l].global_position = Vector3(floor(cp.x / snap) * snap, 0.0, floor(cp.z / snap) * snap)


func _apply_settings() -> void:
	material.set_shader_parameter("sparkle_amount", float(Settings.get_v("estilo", "destellos")))


# ---------------------------------------------------------------- consultas
func height_at(x: float, z: float) -> float:
	var gx := clampf((x + HALF) / hm_step, 0.0, HM_SIZE - 1.001)
	var gz := clampf((z + HALF) / hm_step, 0.0, HM_SIZE - 1.001)
	var ix := int(gx)
	var iz := int(gz)
	var fx := gx - ix
	var fz := gz - iz
	var i := iz * HM_SIZE + ix
	var a := heights[i]
	var b := heights[i + 1]
	var c := heights[i + HM_SIZE]
	var d := heights[i + HM_SIZE + 1]
	return lerpf(lerpf(a, b, fx), lerpf(c, d, fx), fz)


func normal_at(x: float, z: float) -> Vector3:
	var e := 1.0
	var hl := height_at(x - e, z)
	var hr := height_at(x + e, z)
	var hd := height_at(x, z - e)
	var hu := height_at(x, z + e)
	return Vector3(hl - hr, 2.0 * e, hd - hu).normalized()


func is_inside_island(x: float, z: float) -> bool:
	return height_at(x, z) > -20.0
