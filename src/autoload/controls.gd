extends Node
## Acciones de entrada para teclado+ratón y mando, reasignables y persistentes.
## Formato serializado de un evento: "key:<Keycode>", "mouse:<n>", "pad:<n>", "axis:<n>:<+|->".

signal binding_changed(action: String)

var using_gamepad := false
var pad_style := "xbox"   # xbox | playstation | generico

## Orden y nombres visibles de las acciones (para el menú de controles).
const ACTIONS := [
	["mover_adelante", "Avanzar"], ["mover_atras", "Retroceder"], ["mover_izq", "Izquierda"], ["mover_der", "Derecha"],
	["mirar_arriba", "Mirar arriba"], ["mirar_abajo", "Mirar abajo"], ["mirar_izq", "Mirar izquierda"], ["mirar_der", "Mirar derecha"],
	["saltar", "Saltar / Planear"], ["correr", "Correr"], ["esquivar", "Esquivar"],
	["atacar", "Atacar"], ["especial", "Habilidad especial"], ["lanzar", "Apuntar y lanzar poción"],
	["pocion_sig", "Poción siguiente"], ["pocion_ant", "Poción anterior"], ["hechizo_sig", "Cambiar hechizo"],
	["curar", "Beber tónico"], ["interactuar", "Interactuar"], ["fijar", "Fijar objetivo"],
	["vista", "Cambiar 1ª / 3ª persona"], ["candil", "Encender / apagar candil"], ["bailar", "Bailar / Gesto"],
	["mapa", "Mapa"], ["pausa", "Grimorio (pausa)"], ["inventario", "Inventario"], ["diario", "Diario"],
	["caja_musica", "Caja de Música"], ["cancion_sig", "Siguiente canción"], ["ocultar_hud", "Ocultar interfaz"],
	["ui_pestana_izq", "Pestaña anterior (menú)"], ["ui_pestana_der", "Pestaña siguiente (menú)"],
]

const DEFAULT_BINDINGS := {
	"mover_adelante": ["key:W", "axis:1:-"],
	"mover_atras": ["key:S", "axis:1:+"],
	"mover_izq": ["key:A", "axis:0:-"],
	"mover_der": ["key:D", "axis:0:+"],
	"mirar_arriba": ["axis:3:-"],
	"mirar_abajo": ["axis:3:+"],
	"mirar_izq": ["axis:2:-"],
	"mirar_der": ["axis:2:+"],
	"saltar": ["key:Space", "pad:0"],
	"correr": ["key:Shift", "pad:7"],
	"esquivar": ["key:Ctrl", "pad:1"],
	"atacar": ["mouse:1", "pad:10"],
	"especial": ["mouse:2", "axis:5:+"],
	"lanzar": ["key:Q", "axis:4:+"],
	"pocion_sig": ["mouse:5", "pad:14"],
	"pocion_ant": ["mouse:4", "pad:13"],
	"hechizo_sig": ["key:Tab", "pad:9"],
	"curar": ["key:R", "pad:3"],
	"interactuar": ["key:E", "pad:2"],
	"fijar": ["mouse:3", "key:Z", "pad:8"],
	"vista": ["key:V"],
	"candil": ["key:L", "pad:12"],
	"bailar": ["key:G", "pad:11"],
	"mapa": ["key:M", "pad:4"],
	"pausa": ["key:Escape", "pad:6"],
	"inventario": ["key:I"],
	"diario": ["key:J"],
	"caja_musica": ["key:B"],
	"cancion_sig": ["key:Period"],
	"ocultar_hud": ["key:F1"],
	"ui_pestana_izq": ["key:Q", "pad:9"],
	"ui_pestana_der": ["key:E", "pad:10"],
}

const DEADZONE := 0.22


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_actions()
	Input.joy_connection_changed.connect(_on_joy_changed)
	_detect_pad_style()


func _build_actions() -> void:
	var saved: Dictionary = Settings.get_v("controles", "bindings")
	for a in ACTIONS:
		var action: String = a[0]
		if InputMap.has_action(action):
			InputMap.erase_action(action)
		InputMap.add_action(action, DEADZONE)
		var list: Array = saved.get(action, DEFAULT_BINDINGS.get(action, []))
		for s in list:
			var ev := deserialize(s)
			if ev:
				InputMap.action_add_event(action, ev)
	# Acciones de interfaz de Godot: añadimos el mando y WASD a la navegación.
	_add_if_missing("ui_accept", ["pad:0", "key:E"])
	_add_if_missing("ui_cancel", ["pad:1"])
	_add_if_missing("ui_up", ["pad:11", "axis:1:-"])
	_add_if_missing("ui_down", ["pad:12", "axis:1:+"])
	_add_if_missing("ui_left", ["pad:13", "axis:0:-"])
	_add_if_missing("ui_right", ["pad:14", "axis:0:+"])


func _add_if_missing(action: String, list: Array) -> void:
	for s in list:
		var ev := deserialize(s)
		if ev and not InputMap.action_has_event(action, ev):
			InputMap.action_add_event(action, ev)


## Reasigna una acción. slot 0 = teclado/ratón, slot 1 = mando.
func rebind(action: String, ev: InputEvent) -> void:
	var is_pad := ev is InputEventJoypadButton or ev is InputEventJoypadMotion
	var keep: Array[InputEvent] = []
	for old in InputMap.action_get_events(action):
		var old_pad := old is InputEventJoypadButton or old is InputEventJoypadMotion
		if old_pad != is_pad:
			keep.append(old)
	InputMap.action_erase_events(action)
	for k in keep:
		InputMap.action_add_event(action, k)
	InputMap.action_add_event(action, ev)
	_store(action)
	binding_changed.emit(action)


func reset_bindings() -> void:
	Settings.data["controles"]["bindings"] = {}
	_build_actions()
	Settings.save_settings()
	for a in ACTIONS:
		binding_changed.emit(a[0])


func _store(action: String) -> void:
	var b: Dictionary = Settings.data["controles"]["bindings"]
	var arr: Array = []
	for ev in InputMap.action_get_events(action):
		var s := serialize(ev)
		if s != "":
			arr.append(s)
	b[action] = arr
	Settings.save_settings()


func serialize(ev: InputEvent) -> String:
	if ev is InputEventKey:
		var kc: Key = ev.physical_keycode if ev.physical_keycode != KEY_NONE else ev.keycode
		return "key:" + OS.get_keycode_string(kc)
	if ev is InputEventMouseButton:
		return "mouse:%d" % ev.button_index
	if ev is InputEventJoypadButton:
		return "pad:%d" % ev.button_index
	if ev is InputEventJoypadMotion:
		return "axis:%d:%s" % [ev.axis, "+" if ev.axis_value > 0 else "-"]
	return ""


func deserialize(s: String) -> InputEvent:
	var p := s.split(":")
	match p[0]:
		"key":
			var e := InputEventKey.new()
			e.physical_keycode = OS.find_keycode_from_string(p[1])
			return e
		"mouse":
			var m := InputEventMouseButton.new()
			m.button_index = int(p[1]) as MouseButton
			return m
		"pad":
			var b := InputEventJoypadButton.new()
			b.button_index = int(p[1]) as JoyButton
			return b
		"axis":
			var j := InputEventJoypadMotion.new()
			j.axis = int(p[1]) as JoyAxis
			j.axis_value = 1.0 if p[2] == "+" else -1.0
			return j
	return null


func _input(event: InputEvent) -> void:
	var pad: bool = event is InputEventJoypadButton or (event is InputEventJoypadMotion and absf(event.axis_value) > 0.5)
	var kbm: bool = event is InputEventKey or event is InputEventMouseButton or (event is InputEventMouseMotion and event.relative.length() > 2.0)
	if pad and not using_gamepad:
		using_gamepad = true
		Events.input_device_changed.emit(true)
	elif kbm and using_gamepad:
		using_gamepad = false
		Events.input_device_changed.emit(false)


func _on_joy_changed(_device: int, _connected: bool) -> void:
	_detect_pad_style()


func _detect_pad_style() -> void:
	var pads := Input.get_connected_joypads()
	if pads.is_empty():
		return
	var n := Input.get_joy_name(pads[0]).to_lower()
	if "ps" in n or "dualsense" in n or "dualshock" in n or "sony" in n or "playstation" in n:
		pad_style = "playstation"
	elif "xbox" in n or "xinput" in n or "microsoft" in n:
		pad_style = "xbox"
	else:
		pad_style = "generico"


## Texto corto del control asignado a una acción, según el dispositivo en uso.
func prompt(action: String) -> String:
	if not InputMap.has_action(action):
		return "?"
	for ev in InputMap.action_get_events(action):
		var is_pad := ev is InputEventJoypadButton or ev is InputEventJoypadMotion
		if is_pad == using_gamepad:
			return event_label(ev)
	var evs := InputMap.action_get_events(action)
	return event_label(evs[0]) if evs.size() > 0 else "—"


func event_label(ev: InputEvent) -> String:
	if ev is InputEventKey:
		var kc: Key = ev.physical_keycode if ev.physical_keycode != KEY_NONE else ev.keycode
		var s := OS.get_keycode_string(DisplayServer.keyboard_get_keycode_from_physical(kc)) if DisplayServer.get_name() != "headless" else OS.get_keycode_string(kc)
		return {"Space": "Espacio", "Shift": "Mayús", "Ctrl": "Ctrl", "Escape": "Esc", "Tab": "Tab", "Period": "."}.get(s, s)
	if ev is InputEventMouseButton:
		return {1: "Clic izq.", 2: "Clic der.", 3: "Rueda (clic)", 4: "Rueda ↑", 5: "Rueda ↓"}.get(ev.button_index, "Ratón %d" % ev.button_index)
	if ev is InputEventJoypadButton:
		var xb := {0: "A", 1: "B", 2: "X", 3: "Y", 4: "View", 5: "Guía", 6: "Menú", 7: "L3", 8: "R3", 9: "LB", 10: "RB", 11: "↑", 12: "↓", 13: "←", 14: "→"}
		var ps := {0: "✕", 1: "○", 2: "□", 3: "△", 4: "Share", 5: "PS", 6: "Options", 7: "L3", 8: "R3", 9: "L1", 10: "R1", 11: "↑", 12: "↓", 13: "←", 14: "→"}
		return (ps if pad_style == "playstation" else xb).get(ev.button_index, "Botón %d" % ev.button_index)
	if ev is InputEventJoypadMotion:
		if ev.axis == JOY_AXIS_TRIGGER_LEFT:
			return "L2" if pad_style == "playstation" else "LT"
		if ev.axis == JOY_AXIS_TRIGGER_RIGHT:
			return "R2" if pad_style == "playstation" else "RT"
		return "Stick izq." if ev.axis <= 1 else "Stick der."
	return "?"


func rumble(weak: float, strong: float, duration: float) -> void:
	if not Settings.get_v("controles", "vibracion"):
		return
	for p in Input.get_connected_joypads():
		Input.start_joy_vibration(p, weak, strong, duration)
