extends Node3D
# Visor de modelos: renderiza un .glb con iluminacion lunar del juego desde 4 angulos.
# Uso via preview.sh. Args de usuario: --model=<ruta res://> --dist=<m> --height=<m>
var model_path := ""
var frame := 0
var cam: Camera3D
var pivot: Node3D
var target_h := 1.0
var dist := 0.0
var focus := -1.0
const ANGLES := [0.0, 0.0, 35.0, 90.0, 180.0]

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--model="): model_path = a.substr(8)
		elif a.begins_with("--dist="): dist = float(a.substr(7))
		elif a.begins_with("--focus="): focus = float(a.substr(8))
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#1a1d4f")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#5a5fa8")
	env.ambient_light_energy = 0.9
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_bloom = 0.1
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	var moon := DirectionalLight3D.new(); moon.rotation_degrees = Vector3(-35, 35, 0)
	moon.light_color = Color("#BFD3FF"); moon.light_energy = 1.4; moon.shadow_enabled = true; add_child(moon)
	var rim := DirectionalLight3D.new(); rim.rotation_degrees = Vector3(-20, 200, 0)
	rim.light_color = Color("#9b7bff"); rim.light_energy = 1.2; add_child(rim)
	var warm := OmniLight3D.new(); warm.position = Vector3(-2, 1, 2); warm.light_color = Color("#FFC25A"); warm.light_energy = 0.6; warm.omni_range = 6; add_child(warm)
	var floor_m := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(30, 30); floor_m.mesh = pm
	var fmat := StandardMaterial3D.new(); fmat.albedo_color = Color("#2E2A5C"); floor_m.material_override = fmat; add_child(floor_m)
	pivot = Node3D.new(); add_child(pivot)
	var packed = load(model_path)
	if packed == null:
		push_error("No se pudo cargar " + model_path); get_tree().quit(1); return
	var inst: Node3D = packed.instantiate()
	pivot.add_child(inst)
	var aabb := _aabb(inst)
	target_h = aabb.position.y + aabb.size.y * 0.5
	if focus >= 0.0: target_h = focus
	var size: float = max(aabb.size.x, max(aabb.size.y, aabb.size.z))
	print("AABB ", aabb)
	if dist <= 0.0:
		dist = size * 2.2 + 0.3
	cam = Camera3D.new(); cam.fov = 40; add_child(cam)
	_place()

func _aabb(n: Node) -> AABB:
	var out := AABB(); var first := true
	for c in n.find_children("*", "VisualInstance3D", true, false):
		var vi := c as VisualInstance3D
		var b: AABB = vi.global_transform * vi.get_aabb()
		if first: out = b; first = false
		else: out = out.merge(b)
	return out

func _place() -> void:
	pivot.rotation_degrees.y = ANGLES[min(frame, 4)]
	cam.position = Vector3(0, target_h + dist * 0.15, dist)
	cam.look_at(Vector3(0, target_h, 0))

func _process(_d: float) -> void:
	frame = Engine.get_process_frames()
	_place()
