extends Node
## Audio global: buses, música contextual con fundidos, ambientes, efectos 2D/3D,
## voces "gibberish" y la Caja de Música (playlists del jugador).

const SFX_DIR := "res://assets/audio/sfx"
const MUSIC_DIR := "res://assets/audio/music"
const AMB_DIR := "res://assets/audio/amb"
const VOICE_DIR := "res://assets/audio/voice"
const MUSIC_EXTS := ["ogg", "mp3", "wav"]

var _sfx_index: Dictionary = {}      # nombre base -> Array[String] rutas
var _voice_index: Dictionary = {}
var _cache: Dictionary = {}

var _music_a: AudioStreamPlayer
var _music_b: AudioStreamPlayer
var _music_cur: AudioStreamPlayer
var _amb_a: AudioStreamPlayer
var _amb_b: AudioStreamPlayer
var _amb_cur: AudioStreamPlayer
var _pool2d: Array[AudioStreamPlayer] = []
var _pool3d: Array[AudioStreamPlayer3D] = []

var context_track := ""       # música que pide el mundo (región)
var override_track := ""      # combate / jefe / cinemática
var _playing_id := ""
var _music_tween: Tween
var _amb_tween: Tween

# --- Caja de Música
var playlists: Dictionary = {}       # nombre -> Array[{"titulo","ruta","origen"}]
var playlist_name := ""
var playlist_index := 0
var shuffle := false
var repeat_mode := "todas"           # ninguna | todas | una
var box_active := false              # la Caja de Música está sonando
var box_paused := false
var _shuffle_order: Array = []


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_make_buses()
	_music_a = _player("Music"); _music_b = _player("Music"); _music_cur = _music_a
	_amb_a = _player("Ambience"); _amb_b = _player("Ambience"); _amb_cur = _amb_a
	_music_a.finished.connect(_on_music_finished.bind(_music_a))
	_music_b.finished.connect(_on_music_finished.bind(_music_b))
	for i in 24:
		_pool2d.append(_player("SFX"))
	for i in 32:
		var p := AudioStreamPlayer3D.new()
		p.bus = "SFX"
		p.unit_size = 6.0
		p.max_distance = 70.0
		p.attenuation_filter_cutoff_hz = 6000.0
		p.attenuation_filter_db = -18.0
		add_child(p)
		_pool3d.append(p)
	_index_dir(SFX_DIR, _sfx_index)
	_index_dir(VOICE_DIR, _voice_index)
	scan_music()
	Settings.apply.call_deferred()


func _make_buses() -> void:
	for n in ["Music", "Ambience", "SFX", "Voice", "UI"]:
		if AudioServer.get_bus_index(n) < 0:
			AudioServer.add_bus()
			var idx := AudioServer.bus_count - 1
			AudioServer.set_bus_name(idx, n)
			AudioServer.set_bus_send(idx, "Master")
	# Un toque de reverb onírica en efectos y voces.
	var sfx := AudioServer.get_bus_index("SFX")
	if AudioServer.get_bus_effect_count(sfx) == 0:
		var rv := AudioEffectReverb.new()
		rv.room_size = 0.6; rv.damping = 0.5; rv.wet = 0.12; rv.dry = 1.0
		AudioServer.add_bus_effect(sfx, rv)
	var voice := AudioServer.get_bus_index("Voice")
	if AudioServer.get_bus_effect_count(voice) == 0:
		var rv2 := AudioEffectReverb.new()
		rv2.room_size = 0.4; rv2.wet = 0.15
		AudioServer.add_bus_effect(voice, rv2)
	# Filtro para "bajo el agua" / aturdido (desactivado por defecto).
	var master := AudioServer.get_bus_index("Master")
	if AudioServer.get_bus_effect_count(master) == 0:
		var lp := AudioEffectLowPassFilter.new()
		lp.cutoff_hz = 900.0
		AudioServer.add_bus_effect(master, lp)
		AudioServer.set_bus_effect_enabled(master, 0, false)


func set_muffled(on: bool) -> void:
	AudioServer.set_bus_effect_enabled(AudioServer.get_bus_index("Master"), 0, on)


func _player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


func _list(dir: String) -> PackedStringArray:
	if ClassDB.class_has_method("ResourceLoader", "list_directory"):
		return ResourceLoader.list_directory(dir)
	var d := DirAccess.open(dir)
	return d.get_files() if d else PackedStringArray()


func _index_dir(dir: String, into: Dictionary) -> void:
	for f in _list(dir):
		var name := f.replace(".import", "").replace(".remap", "")
		if not name.ends_with(".ogg") and not name.ends_with(".wav"):
			continue
		var base := name.get_basename()
		# quitar sufijo de variante _N
		var parts := base.rsplit("_", true, 1)
		var key := base
		if parts.size() == 2 and parts[1].is_valid_int():
			key = parts[0]
		if not into.has(key):
			into[key] = []
		var path := dir + "/" + name
		if not path in into[key]:
			into[key].append(path)


func _get_stream(path: String) -> AudioStream:
	if _cache.has(path):
		return _cache[path]
	var s: AudioStream = load(path) if ResourceLoader.exists(path) else null
	_cache[path] = s
	return s


func has_sfx(name: String) -> bool:
	return _sfx_index.has(name)


# ---------------------------------------------------------------- efectos
## Reproduce un efecto por nombre base (elige variante aleatoria).
## Si pos != null, en 3D. Devuelve el reproductor (o null).
func sfx(name: String, pos: Variant = null, vol_db := 0.0, pitch_var := 0.06, pitch := 1.0) -> Node:
	var list: Array = _sfx_index.get(name, [])
	if list.is_empty():
		return null
	var stream := _get_stream(list[randi() % list.size()])
	if stream == null:
		return null
	var pv := pitch * (1.0 + randf_range(-pitch_var, pitch_var))
	if pos is Vector3:
		var p3 := _free3d()
		p3.stream = stream
		p3.global_position = pos
		p3.volume_db = vol_db
		p3.pitch_scale = pv
		p3.play()
		return p3
	var p := _free2d()
	p.stream = stream
	p.volume_db = vol_db
	p.pitch_scale = pv
	p.bus = "SFX"
	p.play()
	return p


func ui(name: String, vol_db := 0.0) -> void:
	var list: Array = _sfx_index.get(name, [])
	if list.is_empty():
		return
	var p := _free2d()
	p.stream = _get_stream(list[randi() % list.size()])
	p.volume_db = vol_db
	p.pitch_scale = 1.0
	p.bus = "UI"
	p.play()


func voice(speaker: String, pitch := 1.0) -> void:
	var list: Array = _voice_index.get(speaker, [])
	if list.is_empty():
		list = _voice_index.get("gnomo", [])
	if list.is_empty():
		return
	var p := _free2d()
	p.stream = _get_stream(list[randi() % list.size()])
	p.volume_db = -2.0
	p.pitch_scale = pitch * randf_range(0.94, 1.06)
	p.bus = "Voice"
	p.play()


func _free2d() -> AudioStreamPlayer:
	for p in _pool2d:
		if not p.playing:
			return p
	return _pool2d[randi() % _pool2d.size()]


func _free3d() -> AudioStreamPlayer3D:
	for p in _pool3d:
		if not p.playing:
			return p
	return _pool3d[randi() % _pool3d.size()]


## Bucle 3D ligado a un nodo (pasos de escoba, caldero…). El llamador lo libera.
func make_loop_3d(name: String, parent: Node3D, vol_db := 0.0) -> AudioStreamPlayer3D:
	var list: Array = _sfx_index.get(name, [])
	if list.is_empty():
		return null
	var p := AudioStreamPlayer3D.new()
	p.bus = "SFX"
	p.stream = _get_stream(list[0])
	p.volume_db = vol_db
	p.unit_size = 5.0
	p.max_distance = 50.0
	parent.add_child(p)
	return p


# ---------------------------------------------------------------- música
## La región/escena pide su música. "" = silencio.
func set_context_music(track_id: String) -> void:
	context_track = track_id
	_refresh_music()


## Música prioritaria (combate, jefe, cinemática). "" la retira.
func set_override_music(track_id: String) -> void:
	override_track = track_id
	_refresh_music()


func _wanted_track() -> String:
	var mode: String = Settings.get_v("audio", "modo_musica")
	if override_track != "" and (mode != "playlist" or not box_active):
		return override_track
	if box_active and mode != "banda":
		return "__caja__"
	return context_track


func _refresh_music() -> void:
	var want := _wanted_track()
	if want == "__caja__":
		if _playing_id.begins_with("__caja__"):
			return
		_play_box_current()
		return
	if want == _playing_id:
		return
	_playing_id = want
	if want == "":
		_fade_music_to(null)
		return
	var path := "%s/%s.ogg" % [MUSIC_DIR, want]
	var s := _get_stream(path)
	_fade_music_to(s)


func _fade_music_to(stream: AudioStream, fade := 2.5) -> void:
	var old := _music_cur
	var nxt := _music_b if _music_cur == _music_a else _music_a
	if _music_tween:
		_music_tween.kill()
	_music_tween = create_tween().set_parallel(true)
	if stream:
		nxt.stream = stream
		nxt.volume_db = -40.0
		nxt.play()
		_music_tween.tween_property(nxt, "volume_db", 0.0, fade).set_trans(Tween.TRANS_SINE)
		_music_cur = nxt
	_music_tween.tween_property(old, "volume_db", -60.0, fade).set_trans(Tween.TRANS_SINE)
	_music_tween.chain().tween_callback(old.stop)


func _on_music_finished(p: AudioStreamPlayer) -> void:
	if p != _music_cur:
		return
	if _playing_id.begins_with("__caja__"):
		box_next(true)
	elif _playing_id != "":
		p.play()   # bucle de la banda sonora


## Stinger corto que no interrumpe la música (vela, descubrimiento…).
func sting(track_id: String, vol_db := -2.0) -> void:
	var s := _get_stream("%s/%s.ogg" % [MUSIC_DIR, track_id])
	if s == null:
		return
	var p := _free2d()
	p.stream = s
	p.volume_db = vol_db
	p.pitch_scale = 1.0
	p.bus = "Music"
	p.play()
	# baja la música un momento
	var t := create_tween()
	t.tween_property(_music_cur, "volume_db", -14.0, 0.4)
	t.tween_interval(maxf(1.0, s.get_length() - 1.0))
	t.tween_property(_music_cur, "volume_db", 0.0, 1.5)


# ---------------------------------------------------------------- ambiente
func set_ambience(amb_id: String, fade := 3.0) -> void:
	var s: AudioStream = null
	if amb_id != "":
		s = _get_stream("%s/%s.ogg" % [AMB_DIR, amb_id])
	if _amb_cur.stream == s and _amb_cur.playing:
		return
	var old := _amb_cur
	var nxt := _amb_b if _amb_cur == _amb_a else _amb_a
	if _amb_tween:
		_amb_tween.kill()
	_amb_tween = create_tween().set_parallel(true)
	if s:
		if s is AudioStreamOggVorbis:
			(s as AudioStreamOggVorbis).loop = true
		nxt.stream = s
		nxt.volume_db = -40.0
		nxt.play()
		_amb_tween.tween_property(nxt, "volume_db", 0.0, fade)
		_amb_cur = nxt
	_amb_tween.tween_property(old, "volume_db", -60.0, fade)
	_amb_tween.chain().tween_callback(old.stop)


# ---------------------------------------------------------------- Caja de Música
## Carpetas donde el jugador puede poner su música. Cada subcarpeta = una playlist.
func music_folders() -> Array:
	var out: Array = []
	var exe_dir := OS.get_executable_path().get_base_dir() + "/musica"
	if OS.has_feature("editor"):
		exe_dir = ProjectSettings.globalize_path("res://").path_join("musica")
	out.append(exe_dir)
	out.append(ProjectSettings.globalize_path("user://musica"))
	return out


func ensure_music_folder() -> String:
	var p: String = ProjectSettings.globalize_path("user://musica")
	DirAccess.make_dir_recursive_absolute(p)
	var readme := p.path_join("LEEME.txt")
	if not FileAccess.file_exists(readme):
		var f := FileAccess.open(readme, FileAccess.WRITE)
		if f:
			f.store_string("Pon aquí tus canciones (.ogg, .mp3 o .wav).\nCada subcarpeta se convierte en una playlist dentro de la Caja de Música.\nLos archivos sueltos van a la playlist «Mi música».\n")
			f.close()
	return p


func scan_music() -> void:
	playlists.clear()
	# Banda sonora del juego
	var ost: Array = []
	for f in _list(MUSIC_DIR):
		var n := f.replace(".import", "").replace(".remap", "")
		if n.ends_with(".ogg") and not n.begins_with("sting_"):
			ost.append({"titulo": _pretty(n.get_basename()), "ruta": MUSIC_DIR + "/" + n, "origen": "juego"})
	if not ost.is_empty():
		playlists["Banda sonora de Duermevela"] = ost
	ensure_music_folder()
	for folder in music_folders():
		_scan_user_folder(folder)
	if playlist_name == "" or not playlists.has(playlist_name):
		playlist_name = playlists.keys()[0] if playlists.size() > 0 else ""


func _scan_user_folder(folder: String) -> void:
	var d := DirAccess.open(folder)
	if d == null:
		return
	var loose: Array = _audio_files(folder)
	if not loose.is_empty():
		_append_playlist("Mi música", loose)
	for sub in d.get_directories():
		var files := _audio_files(folder.path_join(sub))
		if not files.is_empty():
			_append_playlist(sub, files)


func _audio_files(folder: String) -> Array:
	var out: Array = []
	var d := DirAccess.open(folder)
	if d == null:
		return out
	var names := Array(d.get_files())
	names.sort()
	for f in names:
		if f.get_extension().to_lower() in MUSIC_EXTS:
			out.append({"titulo": _pretty(f.get_basename()), "ruta": folder.path_join(f), "origen": "usuario"})
	return out


func _append_playlist(name: String, files: Array) -> void:
	if not playlists.has(name):
		playlists[name] = []
	for f in files:
		var dup := false
		for e in playlists[name]:
			if e.ruta == f.ruta:
				dup = true
		if not dup:
			playlists[name].append(f)


func _pretty(s: String) -> String:
	return s.replace("_", " ").replace("-", " ").strip_edges().capitalize() if not " " in s else s


func _load_user_stream(path: String) -> AudioStream:
	if path.begins_with("res://"):
		return _get_stream(path)
	if _cache.has(path):
		return _cache[path]
	var s: AudioStream = null
	match path.get_extension().to_lower():
		"ogg": s = AudioStreamOggVorbis.load_from_file(path)
		"mp3": s = AudioStreamMP3.load_from_file(path)
		"wav": s = AudioStreamWAV.load_from_file(path)
	_cache[path] = s
	return s


func current_playlist() -> Array:
	return playlists.get(playlist_name, [])


func current_song() -> Dictionary:
	var pl := current_playlist()
	if pl.is_empty():
		return {}
	return pl[clampi(_order_index(playlist_index), 0, pl.size() - 1)]


func _order_index(i: int) -> int:
	if shuffle and _shuffle_order.size() == current_playlist().size():
		return _shuffle_order[i % _shuffle_order.size()]
	return i


func box_play(pl_name := "", index := 0) -> void:
	if pl_name != "":
		playlist_name = pl_name
	playlist_index = index
	_rebuild_shuffle()
	box_active = true
	box_paused = false
	_playing_id = ""
	_refresh_music()


func box_stop() -> void:
	box_active = false
	box_paused = false
	_playing_id = ""
	_refresh_music()


func box_toggle_pause() -> void:
	if not box_active:
		box_play()
		return
	box_paused = not box_paused
	_music_cur.stream_paused = box_paused


func box_next(auto := false) -> void:
	var pl := current_playlist()
	if pl.is_empty():
		return
	if auto and repeat_mode == "una":
		pass
	else:
		playlist_index += 1
		if playlist_index >= pl.size():
			if auto and repeat_mode == "ninguna":
				box_stop()
				return
			playlist_index = 0
			_rebuild_shuffle()
	box_active = true
	_play_box_current()


func box_prev() -> void:
	var pl := current_playlist()
	if pl.is_empty():
		return
	if _music_cur.get_playback_position() > 4.0:
		_play_box_current()
		return
	playlist_index = (playlist_index - 1 + pl.size()) % pl.size()
	_play_box_current()


func set_shuffle(on: bool) -> void:
	shuffle = on
	_rebuild_shuffle()


func _rebuild_shuffle() -> void:
	_shuffle_order = range(current_playlist().size())
	_shuffle_order.shuffle()


func _play_box_current() -> void:
	var song := current_song()
	if song.is_empty():
		box_active = false
		_playing_id = ""
		_refresh_music()
		return
	var s := _load_user_stream(song.ruta)
	if s == null:
		Events.notify.emit("No se pudo abrir: " + str(song.titulo), "error")
		return
	if s is AudioStreamOggVorbis:
		(s as AudioStreamOggVorbis).loop = false
	elif s is AudioStreamMP3:
		(s as AudioStreamMP3).loop = false
	_playing_id = "__caja__" + str(song.ruta)
	_fade_music_to(s, 1.2)
	box_paused = false
	Events.music_now_playing.emit(str(song.titulo), playlist_name)


func box_position() -> float:
	return _music_cur.get_playback_position() if box_active else 0.0


func box_length() -> float:
	return _music_cur.stream.get_length() if (box_active and _music_cur.stream) else 0.0
