class_name Atmosphere
extends Node3D
## Noche eterna: WorldEnvironment (cielo, niebla, glow), luz de luna con sombras,
## la Luna Risueña siguiendo a la cámara y transiciones suaves de color por región.

const MOON_DIR := Vector3(-0.42, 0.42, 0.80)   # hacia dónde está la luna (desde el mundo)
const MOON_DISTANCE := 1800.0

var env: Environment
var world_env: WorldEnvironment
var sky_mat: ShaderMaterial
var moon_light: DirectionalLight3D
var moon: Node3D
var moon_scale := 180.0
var _fog_target := Color("#6E5BB5")
var _fog_density_target := 0.0016
var eyes_open := 0.0


func _ready() -> void:
	add_to_group("atmosphere")
	_build_env()
	_build_light()
	_build_moon()
	Events.settings_changed.connect(_apply_settings)
	_apply_settings()


func _build_env() -> void:
	sky_mat = ShaderMaterial.new()
	sky_mat.shader = load("res://src/world/sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.process_mode = Sky.PROCESS_MODE_REALTIME
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#3b3f8f")
	env.ambient_light_energy = 0.75
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.05
	env.tonemap_white = 6.0
	# Glow: el "resplandor exterior" de los renders noventeros.
	env.glow_enabled = true
	env.glow_normalized = true
	env.set_glow_level(0, 0.0)
	env.set_glow_level(1, 0.6)
	env.set_glow_level(2, 0.8)
	env.set_glow_level(3, 1.0)
	env.set_glow_level(4, 0.8)
	env.set_glow_level(5, 0.5)
	env.set_glow_level(6, 0.3)
	env.glow_intensity = 0.85
	env.glow_strength = 1.05
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 0.9
	env.glow_hdr_scale = 2.0
	env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	# Niebla de distancia + niebla de valle
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_light_color = _fog_target
	env.fog_light_energy = 0.55
	env.fog_density = _fog_density_target
	env.fog_sky_affect = 0.25
	env.fog_sun_scatter = 0.15
	env.fog_height = 18.0
	env.fog_height_density = 0.012
	env.fog_aerial_perspective = 0.35
	# Niebla volumetrica: rayos de luna y bruma lavanda
	env.volumetric_fog_density = 0.0085
	env.volumetric_fog_albedo = Color("#8F7FD1")
	env.volumetric_fog_emission = Color("#1a1440")
	env.volumetric_fog_emission_energy = 0.4
	env.volumetric_fog_anisotropy = 0.45
	env.volumetric_fog_length = 90.0
	env.volumetric_fog_detail_spread = 2.0
	env.volumetric_fog_ambient_inject = 0.25
	env.volumetric_fog_sky_affect = 0.0
	env.volumetric_fog_temporal_reprojection_enabled = true
	# SSAO
	env.ssao_radius = 1.6
	env.ssao_intensity = 1.8
	env.ssao_power = 1.4
	env.adjustment_enabled = true
	world_env = WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)


func _build_light() -> void:
	moon_light = DirectionalLight3D.new()
	moon_light.name = "MoonLight"
	moon_light.light_color = Color("#BFD3FF")
	moon_light.light_energy = 1.15
	moon_light.light_indirect_energy = 0.6
	moon_light.light_volumetric_fog_energy = 1.4
	moon_light.light_angular_distance = 1.2
	moon_light.shadow_enabled = true
	moon_light.shadow_bias = 0.04
	moon_light.shadow_normal_bias = 1.5
	moon_light.shadow_blur = 1.4
	moon_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	moon_light.directional_shadow_max_distance = 220.0
	moon_light.directional_shadow_blend_splits = true
	add_child(moon_light)
	moon_light.look_at_from_position(Vector3.ZERO, -MOON_DIR, Vector3.UP)


func _build_moon() -> void:
	var path := "res://assets/models/landmarks/luna_risuena.glb"
	if ResourceLoader.exists(path):
		moon = load(path).instantiate()
		moon_scale = 16.0
	else:
		# provisional hasta que llegue el modelo: disco creciente emisivo
		moon = MeshInstance3D.new()
		var sm := SphereMesh.new(); sm.radius = 1.0; sm.height = 2.0
		(moon as MeshInstance3D).mesh = sm
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color("#EEF3FF")
		m.emission_enabled = true
		m.emission = Color("#d8deff")
		m.emission_energy_multiplier = 2.5
		m.disable_fog = true
		(moon as MeshInstance3D).material_override = m
		moon_scale = 70.0
	moon.name = "LunaRisuena"
	add_child(moon)
	for gi in moon.find_children("*", "GeometryInstance3D", true, false):
		(gi as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		(gi as GeometryInstance3D).extra_cull_margin = 4000.0
	_moon_materials(moon)
	moon.scale = Vector3.ONE * moon_scale


## La luna no recibe niebla ni sombras y brilla como un render de los 90.
func _moon_materials(n: Node) -> void:
	for mi in n.find_children("*", "MeshInstance3D", true, false):
		var m3 := mi as MeshInstance3D
		for s in m3.mesh.get_surface_count():
			var src := m3.mesh.surface_get_material(s)
			if src is StandardMaterial3D:
				var m := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
				m.disable_fog = true
				m.disable_receive_shadows = true
				m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
				var base := m.albedo_color
				m.emission_enabled = true
				if m.emission == Color.BLACK:
					m.emission = base * 0.6
				m.emission_energy_multiplier = maxf(m.emission_energy_multiplier, 1.2)
				m3.set_surface_override_material(s, m)


func _process(delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam and moon:
		moon.global_position = cam.global_position + MOON_DIR.normalized() * MOON_DISTANCE
		# la luna "mira" al jugador (le sigue con la cara)
		moon.look_at(cam.global_position, Vector3.UP, true)
	env.fog_light_color = env.fog_light_color.lerp(_fog_target, clampf(delta * 0.4, 0.0, 1.0))
	env.fog_density = lerpf(env.fog_density, _fog_density_target, clampf(delta * 0.4, 0.0, 1.0))


## Cada región tiñe la bruma con su color dominante.
func set_region_mood(fog_color: Color, density_mult := 1.0) -> void:
	_fog_target = fog_color
	_fog_density_target = 0.0016 * density_mult
	env.volumetric_fog_albedo = fog_color.lightened(0.25)


func set_eyes_open(v: float) -> void:
	eyes_open = v
	sky_mat.set_shader_parameter("eyes_open", v)


func _apply_settings() -> void:
	var g := func(k: String) -> Variant: return Settings.get_v("graficos", k)
	env.volumetric_fog_enabled = g.call("niebla_volumetrica")
	env.glow_enabled = g.call("resplandor")
	env.ssao_enabled = g.call("oclusion")
	env.sdfgi_enabled = g.call("iluminacion_global")
	env.ssr_enabled = g.call("reflejos")
	env.adjustment_brightness = g.call("brillo")
	env.adjustment_contrast = g.call("contraste")
	env.adjustment_saturation = g.call("saturacion")
	var sh: int = g.call("sombras")
	moon_light.shadow_enabled = sh > 0
	moon_light.directional_shadow_max_distance = [60.0, 120.0, 220.0, 380.0][clampi(sh, 0, 3)]
	moon_light.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if sh <= 1 else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sky_mat.set_shader_parameter("star_amount", float(Settings.get_v("estilo", "destellos")) * 0.5 + 0.5)
