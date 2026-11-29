"""Importa todos los assets del repositorio (independientes del motor) al proyecto Unreal.

Ejecutar desde la carpeta Unreal/Duermevela:
  "<UE>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" Duermevela.uproject -run=pythonscript ^
      -script="Scripts/importar_assets.py" -unattended -nop4 -nosplash
o dentro del editor: Herramientas > Ejecutar script de Python.

Es idempotente: reimporta y reemplaza lo que ya exista. Content/ se regenera siempre desde aquí.
"""
import os
import unreal

PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
REPO = os.path.normpath(os.path.join(PROJECT, "..", ".."))

# origen (relativo a la raíz del repo) -> destino en Content y extensiones
MAPA = [
    ("assets/models/characters", "/Game/Duermevela/Modelos/Personajes", (".glb",)),
    ("assets/models/npcs", "/Game/Duermevela/Modelos/NPCs", (".glb",)),
    ("assets/models/enemies", "/Game/Duermevela/Modelos/Enemigos", (".glb",)),
    ("assets/models/weapons", "/Game/Duermevela/Modelos/Armas", (".glb",)),
    ("assets/models/nature", "/Game/Duermevela/Modelos/Naturaleza", (".glb",)),
    ("assets/models/props", "/Game/Duermevela/Modelos/Objetos", (".glb",)),
    ("assets/models/landmarks", "/Game/Duermevela/Modelos/Hitos", (".glb",)),
    ("assets/audio/music", "/Game/Duermevela/Audio/Musica", (".ogg", ".wav")),
    ("assets/audio/amb", "/Game/Duermevela/Audio/Ambientes", (".ogg", ".wav")),
    ("assets/audio/sfx", "/Game/Duermevela/Audio/Efectos", (".ogg", ".wav")),
    ("assets/audio/voice", "/Game/Duermevela/Audio/Voces", (".ogg", ".wav")),
    ("assets/textures/ph", "/Game/Duermevela/Texturas/Terreno", (".jpg", ".png")),
    ("assets/fonts", "/Game/Duermevela/Fuentes", (".ttf",)),
]


def importar(src_rel, dst, exts):
    src = os.path.join(REPO, src_rel)
    if not os.path.isdir(src):
        unreal.log_warning(f"[Duermevela] No existe {src}")
        return 0
    tareas = []
    for nombre in sorted(os.listdir(src)):
        if os.path.splitext(nombre)[1].lower() not in exts:
            continue
        t = unreal.AssetImportTask()
        t.filename = os.path.join(src, nombre)
        t.destination_path = dst
        t.automated = True
        t.save = True
        t.replace_existing = True
        tareas.append(t)
    if tareas:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tareas)
    unreal.log(f"[Duermevela] {len(tareas)} archivos importados de {src_rel} -> {dst}")
    return len(tareas)


total = 0
for src_rel, dst, exts in MAPA:
    total += importar(src_rel, dst, exts)
unreal.log(f"[Duermevela] Importación terminada: {total} archivos.")
