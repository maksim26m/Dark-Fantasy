extends Node
## Base de datos de solo lectura cargada desde data/*.json.

var items: Dictionary = {}
var recipes: Dictionary = {}
var enemies: Dictionary = {}
var quests: Dictionary = {}
var lore: Dictionary = {}
var dialogues: Dictionary = {}
var pois: Dictionary = {}
var regions: Dictionary = {}
var quotes: Array = []


func _ready() -> void:
	items = _load("res://data/items.json")
	recipes = _load("res://data/recipes.json")
	enemies = _load("res://data/enemies.json")
	quests = _load("res://data/quests.json")
	lore = _load("res://data/lore.json")
	pois = _load("res://data/pois.json")
	regions = _load("res://data/regions.json")
	var q: Variant = _load_any("res://data/quotes.json")
	quotes = q if q is Array else []
	var dir := DirAccess.open("res://data/dialogues")
	if dir:
		for f in dir.get_files():
			if f.ends_with(".json"):
				dialogues[f.get_basename()] = _load("res://data/dialogues/" + f)


func _load(path: String) -> Dictionary:
	var v: Variant = _load_any(path)
	return v if v is Dictionary else {}


func _load_any(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	var txt := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(txt)
	if parsed == null:
		push_error("JSON inválido: " + path)
	return parsed


func item(id: String) -> Dictionary:
	return items.get(id, {"nombre": id, "tipo": "desconocido", "desc": ""})


func item_name(id: String) -> String:
	return str(item(id).get("nombre", id))


func item_color(id: String) -> Color:
	return Color(str(item(id).get("color", "#BFD3FF")))


func enemy(id: String) -> Dictionary:
	return enemies.get(id, {})


func random_quote() -> Dictionary:
	if quotes.is_empty():
		return {"texto": "La luna te ha visto. No pasa nada.", "autor": ""}
	return quotes[randi() % quotes.size()]
