extends Node
## Ajustes persistentes del jugador (user://ajustes.cfg) y su aplicación al motor.
## Cada sistema escucha Events.settings_changed y lee Settings.get_v(seccion, clave).

const PATH := "user://ajustes.cfg"

const DEFAULTS := {
	"camara": {
		"vista": "tercera",          # "tercera" | "primera"
		"fov": 72.0,
		"sens_raton": 0.22,
		"sens_mando": 1.0,
		"invertir_y": false,
		"balanceo": true,
		"distancia": 4.2,
		"temblor": 1.0,
	},
	"graficos": {
		"preset": "alto",            # bajo | medio | alto | ultra | personalizado
		"modo_ventana": "completa",  # completa | ventana | sin_bordes
		"resolucion": "",            # vacío = nativa
		"escala_render": 1.0,
		"escalado": "fsr",           # bilineal | fsr
		"vsync": true,
		"fps_max": 0,
		"antialias": "msaa2",        # no | fxaa | msaa2 | msaa4 | taa
		"sombras": 2,                # 0 no | 1 bajas | 2 medias | 3 altas
		"niebla_volumetrica": true,
		"resplandor": true,
		"oclusion": true,
		"iluminacion_global": false,
		"reflejos": false,
		"densidad_hierba": 1.0,
		"particulas": 1.0,
		"distancia_dibujado": 1.0,
		"brillo": 1.0,
		"contraste": 1.0,
		"saturacion": 1.0,
	},
	"estilo": {
		"animacion": "stopmotion",   # stopmotion | fluida
		"destellos": 1.0,
		"grano": 0.25,
		"vineta": true,
		"filtro_crt": false,
	},
	"audio": {
		"general": 0.85,
		"musica": 0.7,
		"ambiente": 0.8,
		"efectos": 0.9,
		"voces": 0.85,
		"interfaz": 0.7,
		"modo_musica": "banda",      # banda | playlist | mezcla
	},
	"controles": {
		"vibracion": true,
		"correr_alternar": false,
		"apuntar_alternar": false,
		"fijado": "suave",           # suave | duro
		"bindings": {},              # accion -> Array[String] (eventos serializados)
	},
	"juego": {
		"dificultad": "leyenda",     # cuento | leyenda | pesadilla
		"hud": "auto",               # auto | siempre | minimo
		"brujula": false,
		"encuentros": 1.0,           # multiplicador de encuentros aleatorios
		"idioma": "es",
		"tam_texto": 1.0,
		"vel_texto": 1.0,
		"subtitulos": true,
	},
}

const PRESETS := {
	"bajo": {"escala_render": 0.75, "sombras": 1, "niebla_volumetrica": false, "resplandor": true, "oclusion": false, "iluminacion_global": false, "reflejos": false, "densidad_hierba": 0.4, "particulas": 0.5, "distancia_dibujado": 0.6, "antialias": "fxaa"},
	"medio": {"escala_render": 1.0, "sombras": 2, "niebla_volumetrica": true, "resplandor": true, "oclusion": false, "iluminacion_global": false, "reflejos": false, "densidad_hierba": 0.7, "particulas": 0.8, "distancia_dibujado": 0.8, "antialias": "fxaa"},
	"alto": {"escala_render": 1.0, "sombras": 2, "niebla_volumetrica": true, "resplandor": true, "oclusion": true, "iluminacion_global": false, "reflejos": false, "densidad_hierba": 1.0, "particulas": 1.0, "distancia_dibujado": 1.0, "antialias": "msaa2"},
	"ultra": {"escala_render": 1.0, "sombras": 3, "niebla_volumetrica": true, "resplandor": true, "oclusion": true, "iluminacion_global": true, "reflejos": true, "densidad_hierba": 1.4, "particulas": 1.2, "distancia_dibujado": 1.4, "antialias": "msaa4"},
}

var data: Dictionary = {}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	data = DEFAULTS.duplicate(true)
	load_settings()
	# Se aplica en el siguiente frame para que el resto de autoloads exista.
	apply.call_deferred()


func get_v(section: String, key: String) -> Variant:
	if data.has(section) and data[section].has(key):
		return data[section][key]
	return DEFAULTS.get(section, {}).get(key)


func set_v(section: String, key: String, value: Variant, apply_now := true) -> void:
	if not data.has(section):
		data[section] = {}
	data[section][key] = value
	if section == "graficos" and key in PRESETS.get("alto", {}):
		data["graficos"]["preset"] = "personalizado"
	if apply_now:
		apply()


func apply_preset(preset: String) -> void:
	if not PRESETS.has(preset):
		return
	for k in PRESETS[preset]:
		data["graficos"][k] = PRESETS[preset][k]
	data["graficos"]["preset"] = preset
	apply()


func reset_section(section: String) -> void:
	data[section] = DEFAULTS[section].duplicate(true)
	apply()


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		return
	for section in DEFAULTS:
		for key in DEFAULTS[section]:
			if cfg.has_section_key(section, key):
				data[section][key] = cfg.get_value(section, key)


func save_settings() -> void:
	var cfg := ConfigFile.new()
	for section in data:
		for key in data[section]:
			cfg.set_value(section, key, data[section][key])
	cfg.save(PATH)


## Aplica todo al motor y avisa a los sistemas.
func apply() -> void:
	_apply_display()
	_apply_viewport()
	_apply_audio()
	_apply_language()
	save_settings()
	Events.settings_changed.emit()


func _apply_display() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var mode: String = get_v("graficos", "modo_ventana")
	match mode:
		"completa":
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN)
		"sin_bordes":
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		_:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			var res: String = get_v("graficos", "resolucion")
			if res != "" and "x" in res:
				var p := res.split("x")
				DisplayServer.window_set_size(Vector2i(int(p[0]), int(p[1])))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if get_v("graficos", "vsync") else DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = int(get_v("graficos", "fps_max"))


func _apply_viewport() -> void:
	var vp := get_viewport()
	var scale: float = get_v("graficos", "escala_render")
	vp.scaling_3d_scale = clampf(scale, 0.5, 1.0)
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if (get_v("graficos", "escalado") == "fsr" and scale < 1.0) else Viewport.SCALING_3D_MODE_BILINEAR
	var aa: String = get_v("graficos", "antialias")
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	vp.use_taa = false
	match aa:
		"fxaa": vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		"msaa2": vp.msaa_3d = Viewport.MSAA_2X
		"msaa4": vp.msaa_3d = Viewport.MSAA_4X
		"taa": vp.use_taa = true
	var sh: int = get_v("graficos", "sombras")
	var sizes := [512, 2048, 4096, 8192]
	RenderingServer.directional_shadow_atlas_set_size(sizes[clampi(sh, 0, 3)], true)
	vp.positional_shadow_atlas_size = [256, 1024, 2048, 4096][clampi(sh, 0, 3)]
	var q := [RenderingServer.SHADOW_QUALITY_HARD, RenderingServer.SHADOW_QUALITY_SOFT_LOW, RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM, RenderingServer.SHADOW_QUALITY_SOFT_HIGH]
	RenderingServer.directional_soft_shadow_filter_set_quality(q[clampi(sh, 0, 3)])
	RenderingServer.positional_soft_shadow_filter_set_quality(q[clampi(sh, 0, 3)])


func _apply_audio() -> void:
	var map := {"Master": "general", "Music": "musica", "Ambience": "ambiente", "SFX": "efectos", "Voice": "voces", "UI": "interfaz"}
	for bus_name in map:
		var idx := AudioServer.get_bus_index(bus_name)
		if idx < 0:
			continue
		var v: float = get_v("audio", map[bus_name])
		AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(v, 0.0001)))
		AudioServer.set_bus_mute(idx, v <= 0.001)


func _apply_language() -> void:
	TranslationServer.set_locale(get_v("juego", "idioma"))


## Multiplicador de daño recibido según dificultad.
func damage_taken_mult() -> float:
	match get_v("juego", "dificultad"):
		"cuento": return 0.5
		"pesadilla": return 1.5
	return 1.0


func damage_dealt_mult() -> float:
	match get_v("juego", "dificultad"):
		"cuento": return 1.4
		"pesadilla": return 0.85
	return 1.0
