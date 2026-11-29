"""Empaqueta las capas del terreno en dos atlas verticales para Texture2DArray.
albedo: RGB = color, A = altura de la textura (para mezclas por altura y juntas brillantes)
normal: R,G = normal (formato OpenGL), B = rugosidad, A = oclusión
Uso: python3 tools/textures/build_terrain_arrays.py"""
from PIL import Image
import numpy as np
LAYERS = ["hierba", "bosque", "roca", "acantilado", "adoquin", "barro", "grava"]
S = 1024
src = "assets/textures/ph"
alb_rows, nor_rows = [], []
for L in LAYERS:
    a = np.asarray(Image.open(f"{src}/{L}_albedo.jpg").convert("RGB").resize((S, S)), np.float32)
    try:
        h = np.asarray(Image.open(f"{src}/{L}_height.jpg").convert("L").resize((S, S)), np.float32)
    except FileNotFoundError:
        h = a.mean(axis=2)
    # normalizar altura a todo el rango
    h = (h - h.min()) / max(1.0, h.max() - h.min()) * 255
    alb_rows.append(np.dstack([a, h]))
    n = np.asarray(Image.open(f"{src}/{L}_normal.jpg").convert("RGB").resize((S, S)), np.float32)
    r = np.asarray(Image.open(f"{src}/{L}_rough.jpg").convert("L").resize((S, S)), np.float32)
    try:
        ao = np.asarray(Image.open(f"{src}/{L}_ao.jpg").convert("L").resize((S, S)), np.float32)
    except FileNotFoundError:
        ao = np.full((S, S), 255, np.float32)
    nor_rows.append(np.dstack([n[..., 0], n[..., 1], r, ao]))
Image.fromarray(np.vstack(alb_rows).astype(np.uint8), "RGBA").save("assets/textures/terrain_albedo.png")
Image.fromarray(np.vstack(nor_rows).astype(np.uint8), "RGBA").save("assets/textures/terrain_normal.png")
imp = """[remap]

importer="2d_array_texture"
type="CompressedTexture2DArray"

[deps]

source_file="res://assets/textures/{name}.png"

[params]

compress/mode=2
compress/high_quality=false
compress/lossy_quality=0.7
compress/hdr_compression=1
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
slices/horizontal=1
slices/vertical={n}
"""
for name in ("terrain_albedo", "terrain_normal"):
    open(f"assets/textures/{name}.png.import", "w").write(imp.format(name=name, n=len(LAYERS)))
print("ok", len(LAYERS), "capas")
