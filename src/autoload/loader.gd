extends CanvasLayer
## Transiciones oníricas entre escenas: fundido encadenado (crossfade) del último
## fotograma sobre la escena nueva, fundidos a índigo y pantalla de carga con cita.

signal transition_finished

const INDIGO := Color("#0A0826")

var _shot: TextureRect
var _veil: ColorRect
var _loading: Control
var _quote: Label
var _author: Label
var _spinner: Label
var busy := false
var _t := 0.0


func _ready() -> void:
	layer = 100
	process_mode = Node.PROCESS_MODE_ALWAYS
	_shot = TextureRect.new()
	_shot.set_anchors_preset(Control.PRESET_FULL_RECT)
	_shot.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_shot.stretch_mode = TextureRect.STRETCH_SCALE
	_shot.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shot.visible = false
	add_child(_shot)
	_veil = ColorRect.new()
	_veil.color = INDIGO
	_veil.set_anchors_preset(Control.PRESET_FULL_RECT)
	_veil.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_veil.modulate.a = 0.0
	add_child(_veil)
	_build_loading()


func _build_loading() -> void:
	_loading = Control.new()
	_loading.set_anchors_preset(Control.PRESET_FULL_RECT)
	_loading.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_loading.visible = false
	add_child(_loading)
	var bg := ColorRect.new()
	bg.color = INDIGO
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	_loading.add_child(bg)
	var box := VBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER)
	box.custom_minimum_size = Vector2(1100, 0)
	box.position = Vector2(-550, -80)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	_loading.add_child(box)
	_quote = Label.new()
	_quote.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_quote.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_quote.add_theme_font_override("font", load("res://assets/fonts/IMFeENit28P.ttf"))
	_quote.add_theme_font_size_override("font_size", 34)
	_quote.add_theme_color_override("font_color", Color("#BFD3FF"))
	box.add_child(_quote)
	_author = Label.new()
	_author.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_author.add_theme_font_override("font", load("res://assets/fonts/IMFeENrm28P.ttf"))
	_author.add_theme_font_size_override("font_size", 24)
	_author.add_theme_color_override("font_color", Color("#8F7FD1"))
	box.add_child(_author)
	_spinner = Label.new()
	_spinner.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_spinner.position = Vector2(-260, -90)
	_spinner.add_theme_font_override("font", load("res://assets/fonts/CinzelDecorative-Regular.ttf"))
	_spinner.add_theme_font_size_override("font_size", 26)
	_spinner.add_theme_color_override("font_color", Color("#6E5BB5"))
	_spinner.text = "Soñando…"
	_loading.add_child(_spinner)


func _process(delta: float) -> void:
	if _loading.visible:
		_t += delta
		_spinner.modulate.a = 0.5 + 0.5 * sin(_t * 2.0)


func _capture() -> void:
	var img := get_viewport().get_texture().get_image()
	if img:
		_shot.texture = ImageTexture.create_from_image(img)
		_shot.modulate.a = 1.0
		_shot.visible = true


## Cambia de escena con fundido encadenado de sueño. Si loading=true muestra cita.
func change_scene(path: String, loading := false, fade_time := 2.2) -> void:
	if busy:
		return
	busy = true
	get_tree().paused = false
	_capture()
	if loading:
		var q := DB.random_quote()
		_quote.text = "«%s»" % q.get("texto", "")
		_author.text = str(q.get("autor", ""))
		_loading.modulate.a = 0.0
		_loading.visible = true
		var tw := create_tween()
		tw.tween_property(_loading, "modulate:a", 1.0, 0.8)
		await tw.finished
	ResourceLoader.load_threaded_request(path)
	while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		await get_tree().process_frame
	var packed: PackedScene = ResourceLoader.load_threaded_get(path)
	if loading:
		await get_tree().create_timer(0.6).timeout
	get_tree().change_scene_to_packed(packed)
	# Esperamos a que la escena nueva haga su _ready (puede ser pesado).
	for i in 4:
		await get_tree().process_frame
	if loading:
		_shot.visible = false
		var t2 := create_tween()
		t2.tween_property(_loading, "modulate:a", 0.0, fade_time)
		await t2.finished
		_loading.visible = false
	else:
		var t3 := create_tween()
		t3.tween_property(_shot, "modulate:a", 0.0, fade_time).set_trans(Tween.TRANS_SINE)
		await t3.finished
	_shot.visible = false
	busy = false
	transition_finished.emit()


## Fundido encadenado dentro de la misma escena (viaje rápido, despertar…).
## `action` se ejecuta con la imagen congelada en pantalla.
func dream_cut(action: Callable, fade_time := 2.0) -> void:
	_capture()
	await get_tree().process_frame
	action.call()
	for i in 3:
		await get_tree().process_frame
	var t := create_tween()
	t.tween_property(_shot, "modulate:a", 0.0, fade_time).set_trans(Tween.TRANS_SINE)
	await t.finished
	_shot.visible = false


func fade_out(time := 1.0, color := INDIGO) -> void:
	_veil.color = color
	var t := create_tween()
	t.tween_property(_veil, "modulate:a", 1.0, time)
	await t.finished


func fade_in(time := 1.0) -> void:
	var t := create_tween()
	t.tween_property(_veil, "modulate:a", 0.0, time)
	await t.finished
