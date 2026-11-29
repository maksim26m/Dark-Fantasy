extends Node
## Estado de la partida: personaje, inventario, progreso, mundo. Guardado en JSON.

const SAVE_DIR := "user://partidas"
const SLOTS := 3
const AUTOSAVE_SLOT := 0   # 0 = autoguardado; 1..3 manuales

var character_id := "peregrino"
var hp := 100.0
var hp_max := 100.0
var ether := 100.0
var ether_max := 100.0
var stardust := 0
var inventory: Dictionary = {}          # item_id -> int
var recipes_known: Array = []
var flags: Dictionary = {}
var quests: Dictionary = {}             # quest_id -> {"etapa": int, "hecha": bool}
var discovered_pois: Dictionary = {}    # poi_id -> true
var lit_velas: Array = []
var last_vela := ""
var embers: Array = []
var bestiary: Dictionary = {}           # enemy_id -> {"visto": bool, "derrotados": int}
var lore_found: Array = []
var nana_notes: Array = []
var map_markers: Array = []             # [{x, z, sello}]
var lost_dust: Dictionary = {}          # {"x","y","z","cantidad"}
var upgrades: Dictionary = {}           # mejora_id -> nivel
var amulets: Array = []
var equipped_amulets: Array = []
var selected_potion := ""
var moon_time := 0.0                    # segundos de juego para las fases lunares
var play_time := 0.0
var player_pos := Vector3.ZERO
var player_yaw := 0.0
var has_position := false
var map_fog: PackedByteArray = PackedByteArray()   # niebla del mapa (256x256)
var current_slot := 1
var playing := false                     # true mientras hay partida en curso

const MOON_PHASE_SECONDS := 360.0
const MAP_FOG_RES := 256


func _process(delta: float) -> void:
	if playing and not get_tree().paused:
		play_time += delta
		var prev := moon_phase()
		moon_time += delta
		if moon_phase() != prev:
			Events.moon_phase_changed.emit(moon_phase())


## 0 = luna nueva … 4 = luna llena … 7
func moon_phase() -> int:
	return int(moon_time / MOON_PHASE_SECONDS) % 8


func new_game(char_id: String) -> void:
	character_id = char_id
	var def: Dictionary = CharacterDefs.get_def(char_id)
	hp_max = def.vida
	hp = hp_max
	ether_max = def.eter
	ether = ether_max
	stardust = 15
	inventory = {"tonico_rocio": 3, "frasco_nana": 2, "frasco_luz": 1}
	recipes_known = ["tonico_rocio", "frasco_nana", "frasco_luz"]
	flags = {}
	quests = {}
	discovered_pois = {}
	lit_velas = []
	last_vela = ""
	embers = []
	bestiary = {}
	lore_found = []
	nana_notes = []
	map_markers = []
	lost_dust = {}
	upgrades = {}
	amulets = []
	equipped_amulets = []
	selected_potion = "frasco_nana"
	moon_time = MOON_PHASE_SECONDS * 4.2   # empieza con luna casi llena
	play_time = 0.0
	has_position = false
	map_fog = PackedByteArray()
	map_fog.resize(MAP_FOG_RES * MAP_FOG_RES)
	start_quest("despertar_al_sol")


# ---------------------------------------------------------------- inventario
func add_item(id: String, count := 1, silent := false) -> void:
	inventory[id] = int(inventory.get(id, 0)) + count
	Events.inventory_changed.emit(id, inventory[id])
	if not silent:
		var n := DB.item_name(id)
		Events.notify.emit(("+%d  %s" % [count, n]) if count > 1 else ("+ " + n), "objeto")
	if selected_potion == "" and DB.item(id).get("tipo", "") == "pocion" and DB.item(id).get("lanzable", false):
		selected_potion = id


func remove_item(id: String, count := 1) -> bool:
	var have := int(inventory.get(id, 0))
	if have < count:
		return false
	have -= count
	if have <= 0:
		inventory.erase(id)
	else:
		inventory[id] = have
	Events.inventory_changed.emit(id, have)
	return true


func count(id: String) -> int:
	return int(inventory.get(id, 0))


func has_item(id: String, n := 1) -> bool:
	return count(id) >= n


func add_stardust(n: int) -> void:
	stardust = maxi(0, stardust + n)
	Events.stardust_changed.emit(stardust)


func throwable_potions() -> Array:
	var out: Array = []
	for id in inventory:
		var it := DB.item(id)
		if it.get("tipo", "") == "pocion" and it.get("lanzable", false) and int(inventory[id]) > 0:
			out.append(id)
	out.sort()
	return out


func cycle_potion(dir: int) -> void:
	var list := throwable_potions()
	if list.is_empty():
		selected_potion = ""
	else:
		var i := list.find(selected_potion)
		i = (i + dir + list.size()) % list.size() if i >= 0 else 0
		selected_potion = list[i]
	Events.selected_potion_changed.emit(selected_potion)


func learn_recipe(id: String) -> void:
	if id in recipes_known:
		return
	recipes_known.append(id)
	Events.recipe_learned.emit(id)
	Events.notify.emit("Receta aprendida: " + DB.item_name(DB.recipes.get(id, {}).get("resultado", id)), "receta")


# ---------------------------------------------------------------- progreso
func set_flag(key: String, value: Variant = true) -> void:
	flags[key] = value
	Events.flag_changed.emit(key, value)


func get_flag(key: String, default: Variant = false) -> Variant:
	return flags.get(key, default)


func start_quest(id: String) -> void:
	if quests.has(id):
		return
	quests[id] = {"etapa": 0, "hecha": false}
	Events.quest_updated.emit(id)
	var q: Dictionary = DB.quests.get(id, {})
	if not q.is_empty():
		Events.notify.emit("Nueva historia: " + str(q.get("titulo", id)), "mision")


func advance_quest(id: String, stage: int) -> void:
	if not quests.has(id):
		quests[id] = {"etapa": 0, "hecha": false}
	if stage <= int(quests[id].etapa):
		return
	quests[id].etapa = stage
	Events.quest_updated.emit(id)
	Events.notify.emit("Diario actualizado", "mision")


func complete_quest(id: String) -> void:
	if not quests.has(id):
		quests[id] = {"etapa": 0, "hecha": false}
	if quests[id].hecha:
		return
	quests[id].hecha = true
	Events.quest_updated.emit(id)
	var q: Dictionary = DB.quests.get(id, {})
	Events.notify.emit("Historia terminada: " + str(q.get("titulo", id)), "mision")
	var reward: Dictionary = q.get("recompensa", {})
	if reward.has("polvo"):
		add_stardust(int(reward.polvo))
	for it in reward.get("objetos", {}):
		add_item(it, int(reward.objetos[it]))


func quest_stage(id: String) -> int:
	return int(quests.get(id, {}).get("etapa", -1))


func quest_done(id: String) -> bool:
	return bool(quests.get(id, {}).get("hecha", false))


func discover_poi(id: String) -> bool:
	if discovered_pois.has(id):
		return false
	discovered_pois[id] = true
	Events.poi_discovered.emit(id)
	return true


func light_vela(id: String) -> void:
	if not id in lit_velas:
		lit_velas.append(id)
	last_vela = id
	Events.vela_lit.emit(id)


func collect_ember(id: String) -> void:
	if id in embers:
		return
	embers.append(id)
	Events.ember_collected.emit(id)


func see_enemy(id: String) -> void:
	if not bestiary.has(id):
		bestiary[id] = {"visto": true, "derrotados": 0}
		Events.bestiary_updated.emit(id)


func defeat_enemy(id: String) -> void:
	see_enemy(id)
	bestiary[id].derrotados = int(bestiary[id].derrotados) + 1
	Events.bestiary_updated.emit(id)


func find_lore(id: String) -> void:
	if id in lore_found:
		return
	lore_found.append(id)
	Events.lore_found.emit(id)
	Events.notify.emit("Página encontrada: " + str(DB.lore.get(id, {}).get("titulo", id)), "lore")


func reveal_map(world_x: float, world_z: float, radius_m: float, world_size: float) -> void:
	if map_fog.size() != MAP_FOG_RES * MAP_FOG_RES:
		map_fog.resize(MAP_FOG_RES * MAP_FOG_RES)
	var px := (world_x / world_size + 0.5) * MAP_FOG_RES
	var pz := (world_z / world_size + 0.5) * MAP_FOG_RES
	var r := radius_m / world_size * MAP_FOG_RES
	var r2 := r * r
	for y in range(int(pz - r), int(pz + r) + 1):
		if y < 0 or y >= MAP_FOG_RES:
			continue
		for x in range(int(px - r), int(px + r) + 1):
			if x < 0 or x >= MAP_FOG_RES:
				continue
			var d2 := (x - px) * (x - px) + (y - pz) * (y - pz)
			if d2 <= r2:
				var v := int(255.0 * clampf(1.6 - sqrt(d2) / r * 1.6 + 0.6, 0.0, 1.0))
				var i := y * MAP_FOG_RES + x
				if v > map_fog[i]:
					map_fog[i] = v


# ---------------------------------------------------------------- guardado
func slot_path(slot: int) -> String:
	return "%s/ranura_%d.json" % [SAVE_DIR, slot]


func save_game(slot := -1) -> bool:
	if slot < 0:
		slot = current_slot
	DirAccess.make_dir_recursive_absolute(SAVE_DIR)
	var d := {
		"version": 1,
		"fecha": Time.get_datetime_string_from_system(false, true),
		"personaje": character_id,
		"hp": hp, "hp_max": hp_max, "eter": ether, "eter_max": ether_max,
		"polvo": stardust, "inventario": inventory, "recetas": recipes_known,
		"flags": flags, "misiones": quests, "pois": discovered_pois,
		"velas": lit_velas, "ultima_vela": last_vela, "brasas": embers,
		"bestiario": bestiary, "lore": lore_found, "nana": nana_notes,
		"marcas": map_markers, "polvo_perdido": lost_dust, "mejoras": upgrades,
		"amuletos": amulets, "amuletos_equipados": equipped_amulets,
		"pocion_sel": selected_potion, "luna": moon_time, "tiempo": play_time,
		"pos": [player_pos.x, player_pos.y, player_pos.z], "yaw": player_yaw,
		"niebla_mapa": Marshalls.raw_to_base64(map_fog),
		"region": _current_region_name(),
	}
	var f := FileAccess.open(slot_path(slot), FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(JSON.stringify(d, "\t"))
	f.close()
	Events.game_saved.emit(slot)
	return true


func load_game(slot: int) -> bool:
	if not FileAccess.file_exists(slot_path(slot)):
		return false
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(slot_path(slot)))
	if not d is Dictionary:
		return false
	character_id = d.get("personaje", "peregrino")
	hp = d.get("hp", 100.0); hp_max = d.get("hp_max", 100.0)
	ether = d.get("eter", 100.0); ether_max = d.get("eter_max", 100.0)
	stardust = int(d.get("polvo", 0))
	inventory = _int_dict(d.get("inventario", {}))
	recipes_known = d.get("recetas", [])
	flags = d.get("flags", {})
	quests = d.get("misiones", {})
	discovered_pois = d.get("pois", {})
	lit_velas = d.get("velas", [])
	last_vela = d.get("ultima_vela", "")
	embers = d.get("brasas", [])
	bestiary = d.get("bestiario", {})
	lore_found = d.get("lore", [])
	nana_notes = d.get("nana", [])
	map_markers = d.get("marcas", [])
	lost_dust = d.get("polvo_perdido", {})
	upgrades = d.get("mejoras", {})
	amulets = d.get("amuletos", [])
	equipped_amulets = d.get("amuletos_equipados", [])
	selected_potion = d.get("pocion_sel", "")
	moon_time = d.get("luna", 0.0)
	play_time = d.get("tiempo", 0.0)
	var p: Array = d.get("pos", [0, 0, 0])
	player_pos = Vector3(p[0], p[1], p[2])
	player_yaw = d.get("yaw", 0.0)
	has_position = true
	map_fog = Marshalls.base64_to_raw(d.get("niebla_mapa", ""))
	if map_fog.size() != MAP_FOG_RES * MAP_FOG_RES:
		map_fog = PackedByteArray(); map_fog.resize(MAP_FOG_RES * MAP_FOG_RES)
	current_slot = slot if slot > 0 else current_slot
	return true


func slot_info(slot: int) -> Dictionary:
	if not FileAccess.file_exists(slot_path(slot)):
		return {}
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(slot_path(slot)))
	if not d is Dictionary:
		return {}
	return {
		"personaje": d.get("personaje", ""), "fecha": d.get("fecha", ""),
		"tiempo": d.get("tiempo", 0.0), "brasas": (d.get("brasas", []) as Array).size(),
		"region": d.get("region", ""),
	}


func latest_slot() -> int:
	var best := -1
	var best_time := ""
	for s in range(0, SLOTS + 1):
		var info := slot_info(s)
		if info.is_empty():
			continue
		if str(info.fecha) > best_time:
			best_time = str(info.fecha)
			best = s
	return best


func delete_slot(slot: int) -> void:
	if FileAccess.file_exists(slot_path(slot)):
		DirAccess.remove_absolute(slot_path(slot))


func _int_dict(d: Dictionary) -> Dictionary:
	var out := {}
	for k in d:
		out[k] = int(d[k])
	return out


func _current_region_name() -> String:
	var w := get_tree().get_first_node_in_group("world")
	if w and w.has_method("region_name_at"):
		return w.region_name_at(player_pos)
	return ""


static func format_time(seconds: float) -> String:
	var s := int(seconds)
	return "%d:%02d" % [s / 3600, (s / 60) % 60]
