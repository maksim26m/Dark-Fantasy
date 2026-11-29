# DUERMEVELA — Convenciones técnicas (obligatorias para todo el equipo/agentes)

Lee también `docs/GDD.md` (biblia de diseño y estética). Proyecto Godot en `/home/user/duermevela`.

## Herramientas instaladas
- `godot` (4.7.2, Forward+). Renderiza aquí con Vulkan por software: usar `xvfb-run -a`.
- `blender` (5.3), en modo fondo: `blender -b --python script.py`.
- Python 3.13 con numpy, scipy, soundfile y pillow. `ffmpeg` con libvorbis y libopus.
- Visor de modelos: `tools/preview/preview.sh <modelo.glb> <salida.png>` genera una hoja con 4 vistas, con la iluminación lunar del juego, en un proyecto temporal aislado. **Úsalo siempre para revisar tu trabajo**: mira la imagen y corrige.

## Reglas de trabajo en paralelo
- Cada agente escribe **solo en sus carpetas asignadas**. No toques `src/`, `scenes/` ni `project.godot` salvo que se te asigne.
- **No hagas `git commit`**; lo hace el director.
- No ejecutes `godot --import` sobre el proyecto principal; usa el visor, que trabaja en una carpeta temporal.
- Cada asset generado debe tener su **script generador reproducible** en `tools/...`. Así podemos regenerarlo o ajustarlo después.

## Modelos 3D (Blender → glTF .glb)
- **Unidades:** metros. **Origen:** en el suelo, en el centro de la base (pies). **Frente del modelo hacia −Y en Blender** (al exportar a glTF y Godot queda mirando a +Z, que es el "MODEL_FRONT" de Godot).
- **Exportación:** `bpy.ops.export_scene.gltf(filepath=..., export_format='GLB', export_apply=True)`, en Y-up (por defecto).
- **Materiales:** Principled BSDF con **Base Color en el nodo** (no `diffuse_color`, que no se exporta). El juego reemplaza o realza materiales **por nombre**, así que usa estos nombres exactos de rol:
  - **Básicos:** `skin`, `cloth_main`, `cloth_alt`, `cloth_trim`, `hair` (barbas y pelo), `metal`, `metal_dark`, `leather`, `wood`, `stone`, `bark`, `plant`, `mushroom_cap`, `mushroom_stem`, `bone`, `eye`.
  - **Que brillan:** `glow_<color>` con Emission (por ejemplo `glow_pink`, `glow_cyan`, `glow_green`, `glow_warm`, `glow_blue`, `glow_red`). Pon el color de emisión y una fuerza de 2 a 6.
  - **Especiales:** `glitter` (túnicas estrelladas; el juego añade destellos) y `crystal` (semitransparente o brillante).
  - Puedes añadir un sufijo de variante: `cloth_main.001` es válido, el juego compara por prefijo.
- **Texturas:** opcionales y de 1024 px como máximo, incrustadas en el glb. El shader del juego añade ruido de detalle, halo de borde (rim) y purpurina según el rol, así que **los colores base bien elegidos son lo más importante**.
- **Polígonos:**

  | Tipo | Triángulos |
  |---|---|
  | Personaje jugable | 5k–15k |
  | NPC | 3k–10k |
  | Enemigo | 2k–8k |
  | Jefe | 10k–25k |
  | Prop pequeño | <1.5k |
  | Planta o seta de dispersión (se instancia miles de veces) | **<400** |
  | Hito grande | <40k |

- **Sombreado:** suave (shade smooth) con bordes duros solo donde haga falta.

### Esqueleto humanoide (personajes, NPCs, enemigos bípedos)
- Objeto armature llamado `Armature`. Las mallas, skinneadas con pesos automáticos o manuales limpios.
- **Pose de reposo:** pose A (brazos colgando a unos 40° del cuerpo), piernas rectas y mirando a −Y.
- **Nombres de hueso EXACTOS** (el código de animación procedural los busca):
  - `root` (en el origen), `hips`, `spine`, `chest`, `neck`, `head`.
  - `upper_arm.L`, `lower_arm.L`, `hand.L`, `upper_arm.R`, `lower_arm.R`, `hand.R`.
  - `upper_leg.L`, `lower_leg.L`, `foot.L`, `upper_leg.R`, `lower_leg.R`, `foot.R`.
- **Huesos opcionales** (movimiento secundario estilizado, con resortes en el juego):
  - `jaw`, para hablar o morder.
  - Cadenas numeradas desde 1, de la raíz a la punta: `cape.1…cape.4` (desde `chest`, por la espalda), `hat.1…hat.4` (desde `head`, para sombreros y gorros largos), `beard.1…beard.3` (desde `jaw` o `head`), `hair.1…`, `tail.1…`, `skirt.1…` (falda o túnica), `ear.L` y `ear.R`, `wing.L` y `wing.R`.
- **Ojos:** si son mallas aparte, llámalas `eye.L` y `eye.R`, con parent al hueso `head`.
- **Arma o prop en la mano:** objeto llamado `weapon` con parent de hueso a `hand.R` (o `hand.L` para escudos: `shield`).

### Criaturas no humanoides
- Mismas reglas de origen, frente y materiales. Huesos mínimos con nombres claros (`root`, `body`, `head`, `wing.L`, `wing.R`, `leg.FL`…). Documéntalos en el script.

### Props y escenario estático
- Origen en la base y frente hacia −Y.
- **Colisión:** añade objetos proxy simples con sufijo `-colonly` (Godot crea solo la colisión) o pon el sufijo `-col` a la malla visible para usar su trimesh como colisión. Los props diminutos de dispersión no llevan colisión.
- Los objetos que deban brillar llevan el material `glow_*`.

### Carpetas
- **Personajes jugables:** `assets/models/characters/<id>.glb`. Los ids son `peregrino`, `caballero`, `gnomo`, `bruja`.
- **Primera persona:** `assets/models/characters/fp_<id>.glb`. El origen es el ojo de la cámara y la cámara mira hacia **+Y en Blender** (lo que está delante tiene Y positiva). Sin esqueleto: tres objetos rígidos separados, `arm_L`, `arm_R` (antebrazo con mano y manga o guantelete) y `weapon`. El arma tiene su origen en la empuñadura y no lleva parent. En pose de reposo "listo", la mano derecha queda abajo a la derecha y a unos 0,35–0,5 m por delante.
- **NPCs, enemigos y armas:** `assets/models/npcs/`, `assets/models/enemies/` y `assets/models/weapons/` (en las armas, el origen está en la empuñadura y el arma apunta hacia +Z en Blender).
- **Props y paisaje:** `assets/models/props/`, `assets/models/nature/` y `assets/models/landmarks/`.
- **Scripts generadores:** `tools/blender/<categoria>/<id>.py`. Previews en `tools/blender/previews/<id>.png`.

## Audio
- **Formato final:** `.ogg` (Vorbis) a 44.1 kHz. Efectos en mono salvo que sean ambientes. Música y ambientes en estéreo con bucle limpio.
- **Carpetas:** `assets/audio/sfx/<grupo>_<nombre>[_N].ogg`, `assets/audio/music/<id>.ogg`, `assets/audio/amb/<id>.ogg` y `assets/audio/voice/<personaje>_<n>.ogg` (murmullos de voz "gibberish").
- **Generadores:** en `tools/audio/`. Normaliza a −1 dBFS de pico. Los efectos sin silencio inicial.

## Código (GDScript)
- **Estilo:** tipado estático, `snake_case`, tabs. Comentarios en español.
- **Autoloads:** `Events` (bus de señales), `Settings`, `Controls`, `Game` (estado y guardado), `Audio` (música, ambientes, efectos y Caja de Música) y `Loader` (transiciones).
- **Escenas construidas por código** cuando sea razonable, para evitar `.tscn` frágiles.
- **Datos de juego** (objetos, recetas, enemigos, diálogos, misiones, POIs) en `data/*.json`.
