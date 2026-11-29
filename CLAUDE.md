# DUERMEVELA — Instrucciones para Claude (léelo entero antes de hacer nada)

## Quién es el usuario y cómo trabajar con él
- **Idioma:** habla SIEMPRE en español, sin cambiar de idioma a mitad de tarea (es su preferencia explícita). Los términos técnicos en inglés están bien. El código lleva identificadores en inglés y comentarios en español.
- **Ritmo:** quiere el MAYOR resultado posible, no rapidez. Tiene un mes. "Trabaja muchísimo en cada detalle, dame el juego bastante después." Nada a medias, nada de placeholders olvidados.
- **Decisiones:** pregúntale solo lo que de verdad cambie el estilo del juego. El resto lo decides tú como director creativo y técnico.
- **Agentes:** puedes usar varios agentes en paralelo si de verdad conviene, con tareas y carpetas bien separadas para que no se mezcle la información.

## El juego
**DUERMEVELA**, una aventura de mundo abierto GIGANTE en estética "dark fantasy" nostálgica: el CGI de fantasía de los 90/2000, noche eterna azul-violeta, luna con cara de calavera que sonríe, setas que brillan, gnomos, duendes y magos. Es un cuento onírico y caprichoso con inquietud ligera, sin gore ni sustos.

Documentos (la fuente de verdad):
- `docs/GDD.md`: diseño completo (pilares, estética con paleta en hex, 4 Soñadores jugables, combate de sortilegio, alquimia, UI, ajustes, Caja de Música).
- `docs/MUNDO.md`: el mundo de 8×8 km, sus 25 regiones, las 7 Brasas, más de 330 puntos de interés, encuentros y rarezas.
- `docs/TECH.md`: convenciones de assets (orientación, huesos, nombres de material, carpetas, audio).
- `docs/INVESTIGACION.md`: resumen de la investigación sobre la estética y el diseño de juego.
- **`docs/ESTRELLA_POLAR.md`: las 2 referencias FAVORITAS del usuario (luna de purpurina y camino de tormenta). Mandan sobre todo lo demás en lo visual.**
- `docs/CIELO.md`: especificación OBLIGATORIA del cielo. El primero era un fallo: plano y apagado comparado con las referencias.
- `docs/referencias/`: fotogramas de los vídeos de referencia del usuario. **Compara cada captura con ellos.**
- `docs/MUSICA.md`: la música sintetizada NO le convence. Lo único salvable es el tema principal hacia el 2:18 (coro, caja de música, misterio en dórico). Sigue el plan de ese documento.
- `docs/ARQUITECTURA_UNREAL.md`: cómo se traduce cada sistema del GDD a clases y plugins de Unreal (síguelo).
- `docs/GUION.md` y `data/*.json`: historia, diálogos, misiones, lore, objetos, recetas y bestiario.
- `Unreal/LEEME.md`: primer arranque del proyecto Unreal (compilar, importar assets y montar el terreno).

## Decisiones firmes del usuario
1. **Aventura de exploración** en un mundo abierto **gigante con muchísimos sitios**, muchos biomas (inventados, no copiados de sus ejemplos) y algo que mirar en todas partes.
2. **Combate solo en ciertos lugares** y en **encuentros aleatorios** al pasear (pandillas raras). Es un combate "de sortilegio": pociones, maldiciones, rituales e ingenio, no solo golpes.
3. **4 personajes a elegir**, cada uno con jugabilidad realmente distinta (tamaño, vida, defensa, velocidad, rutas, utilidades): el Peregrino, el Caballero Hueco, Pimpollo el Gnomo y Nerea la Bruja.
4. **Primera y tercera persona**, que se cambian en Ajustes y con una tecla.
5. **Animación estilizada, no realista**: stop-motion a unos 12 fps en personajes y movimiento secundario minimalista en capas, barbas y gorros.
6. **Juego de PC de verdad** (.exe), con **teclado + ratón y mando**. NO navegador.
7. **Caja de Música**: playlists dentro del juego. El usuario pasará sus canciones más adelante y se cargan desde la carpeta `musica/`.
8. **Todo el juego** (menús incluidos) en el estilo dark fantasy.

## Motor
- **El usuario quiere Unreal Engine 5.9.** Unreal solo puede correr en SU PC (tiene GPU), no en un contenedor de la nube.
- **PC del usuario (confirmado):** RTX 5080, Ryzen 7 9800X3D, 32 GB DDR5-6000 CL30. Es potente: Lumen, Nanite, sombras virtuales y vegetación densa sin miedo; objetivo de 1440p/4K a 60 fps o más en Épico.
- **Ya ha instalado:** UE 5.9, Visual Studio 2022, Git + Git LFS y la app de escritorio de Claude.
- **Si eres una sesión LOCAL en el PC del usuario,** tu trabajo es montar el proyecto Unreal siguiendo el "Plan Unreal" de abajo.
- **Prototipo Godot 4.7:** existe en `src/`, `scenes/` y `project.godot`. Es la alternativa si Unreal no fuera viable. No lo borres sin preguntar.

## Plan Unreal (para la sesión local)
1. **Proyecto:** `Unreal/Duermevela/Duermevela.uproject`, plantilla Blank en C++. Módulo C++ `Duermevela`.
2. **Plugins:** PCG, Water, Niagara, Python Editor Script Plugin, Editor Scripting Utilities, Remote Control API, Movie Render Queue, Interchange (importación glTF), Gameplay Abilities (GAS) y Enhanced Input.
3. **Mundo:** World Partition. El terreno se crea con Landscape desde `assets/world/` (heightmap de 16 bits, que genera `tools/terrain/`). Los biomas son capas de material de Landscape más grafos PCG por región, con densidad desde los mapas de bioma.
4. **Importación de assets por script de Python** (`Unreal/Scripts/import_assets.py`): los glb de `assets/models/` (Interchange), los ogg de `assets/audio/` y las texturas. **Content/ se regenera con scripts**; no subas a git uassets grandes que puedan regenerarse.
5. **Jugabilidad en C++:**
   - personajes con `ACharacter` y un componente por Soñador;
   - GAS para atributos (Vida, Éter), hechizos, pociones y estados;
   - Enhanced Input con contextos de teclado y mando reasignables;
   - cámara de 1.ª y 3.ª persona;
   - IA con StateTree o Behavior Tree;
   - guardado con `USaveGame`.
6. **Animación:** procedural (AnimInstance en C++ o Control Rig) con tiempo escalonado de 12 fps. El movimiento secundario usa resortes muestreados al mismo ritmo.
7. **Verificación:** compila por línea de comandos (UnrealBuildTool / `Build.bat`), construye niveles con `UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=<script>`, lanza el juego con `-game` y saca capturas (`HighResShot`, Movie Render Queue). **Mira siempre las capturas antes de dar algo por bueno.**
8. **Empaquetado:** `RunUAT BuildCookRun` para generar el .exe de Windows.

## ⚠️ Modelos 3D: RECHAZADOS por el usuario
Los modelos de `assets/models/` (hechos por script en Blender) **NO se parecen a sus referencias**: tienen un aspecto de dibujos animados. Úsalos solo como provisionales o para medidas, nunca como finales. Hay que rehacerlos en la sesión de Unreal con el aspecto de las referencias:
- un CGI de fantasía rico y casi pictórico, con texturas detalladas;
- iluminación nocturna azul-violeta, brillos y materiales con profundidad;
- criaturas de proporciones creíbles, no de juguete.

Antes de producir en serie, enséñale al usuario una prueba de un solo modelo y espera su aprobación.

## Pipeline de assets (independiente del motor)
- **Modelos:** scripts de Blender 5.3 en `tools/blender/{characters,creatures,env,landmarks}/` exportan .glb a `assets/models/`. Las previews están en `tools/blender/previews/`. El visor es `tools/preview/preview.sh` (Godot, para revisar con luz lunar).
- **Audio:** síntesis en Python (`tools/audio/`), que exporta .ogg a `assets/audio/{music,amb,sfx,voice}`.
- **Texturas:** CC0 de Poly Haven (`tools/textures/fetch_polyhaven.py`) en `assets/textures/ph/`.
- **Fuentes:** OFL de Google Fonts en `assets/fonts/`.
- **Mundo:** `tools/terrain/generate_world.py`, con datos en `data/regions.json` y `data/pois.json`.
- **Datos del juego** (objetos, recetas, enemigos, diálogos, misiones, lore): JSON en `data/`, en español.

## Git
- Repo privado en GitHub (el usuario lo facilitará). Usa Git LFS para binarios grandes (ver `.gitattributes`).
- Mensajes de commit en español.

## Estado actual
Ver `docs/PROGRESO.md`, que se actualiza al final de cada bloque de trabajo.
