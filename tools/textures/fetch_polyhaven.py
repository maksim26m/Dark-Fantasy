"""Descarga texturas CC0 de Poly Haven (1k) para el terreno y materiales del juego.
Uso: python3 tools/textures/fetch_polyhaven.py  (desde la raiz del proyecto)"""
import json, os, urllib.request
OUT = "assets/textures/ph"
# alias_en_juego: id_polyhaven
TEX = {
    "hierba": "leafy_grass",
    "bosque": "forest_leaves_02",
    "roca": "lichen_rock",
    "acantilado": "cliff_side",
    "adoquin": "cobblestone_floor_04",
    "barro": "brown_mud_02",
    "grava": "gravel_ground_01",
    "piedra_castillo": "castle_brick_07",
    "corteza": "bark_willow",
    "madera": "dark_planks",
}
MAPS = {"Diffuse": "albedo", "nor_gl": "normal", "Rough": "rough", "AO": "ao", "Displacement": "height"}
os.makedirs(OUT, exist_ok=True)
opener = urllib.request.build_opener(); opener.addheaders = [("User-Agent", "game-asset-fetch/1.0")]
urllib.request.install_opener(opener)
for alias, pid in TEX.items():
    files = json.load(urllib.request.urlopen(f"https://api.polyhaven.com/files/{pid}"))
    for key, short in MAPS.items():
        if key not in files: continue
        res = files[key].get("1k", {})
        fmt = "jpg" if "jpg" in res else ("png" if "png" in res else None)
        if not fmt: continue
        url = res[fmt]["url"]
        dst = f"{OUT}/{alias}_{short}.{fmt}"
        urllib.request.urlretrieve(url, dst)
        print("ok", dst)
