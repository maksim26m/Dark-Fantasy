extends Node
## Bus global de señales. Desacopla sistemas: cualquiera emite, cualquiera escucha.

# Ajustes y entrada
signal settings_changed
signal input_device_changed(is_gamepad: bool)

# Jugador
signal player_spawned(player: Node3D)
signal player_health_changed(current: float, maximum: float)
signal player_ether_changed(current: float, maximum: float)
signal player_died
signal player_revived
signal player_status_changed(status: String, active: bool)

# Economía e inventario
signal stardust_changed(amount: int)
signal inventory_changed(item_id: String, count: int)
signal recipe_learned(recipe_id: String)
signal selected_potion_changed(item_id: String)
signal selected_spell_changed(spell_id: String)

# Mundo y progreso
signal region_entered(region_id: String)
signal poi_discovered(poi_id: String)
signal vela_lit(vela_id: String)
signal ember_collected(ember_id: String)
signal quest_updated(quest_id: String)
signal flag_changed(key: String, value: Variant)
signal moon_phase_changed(phase: int)
signal bestiary_updated(enemy_id: String)
signal lore_found(lore_id: String)

# Combate
signal combat_state_changed(in_combat: bool)
signal enemy_killed(enemy_id: String, position: Vector3)
signal lock_target_changed(target: Node3D)

# Interfaz
signal notify(text: String, kind: String)            # avisos breves ("Descubierto: ...")
signal big_title(title: String, subtitle: String)    # rótulo grande al entrar en región
signal interact_prompt(text: String, visible: bool)
signal dialogue_started(speaker: Node)
signal dialogue_ended(speaker: Node)
signal request_menu(tab: String)                     # abrir el grimorio en una pestaña
signal hud_visibility(visible: bool)
signal music_now_playing(title: String, source: String)
signal game_saved(slot: int)
