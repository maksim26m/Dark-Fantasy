# Progreso de DUERMEVELA

## Hecho
- **Investigación:** la estética del "dark fantasy" nostálgico y el diseño de juego que la evoca. Resumen en `docs/INVESTIGACION.md`.
- **Documentos de diseño:**
  - `GDD.md`, el diseño completo;
  - `MUNDO.md`, con el mundo de 8×8 km, 25 regiones, más de 330 lugares y las 7 Brasas;
  - `TECH.md`, con las convenciones.
- **Herramientas en la nube:** Godot 4.7.2 (con renderizado por Vulkan de software para capturas), Blender 5.3, síntesis de audio y el visor de modelos.
- **Prototipo Godot (alternativa al motor):**
  - **Autoloads:** Events, Settings (ajustes completos y presets), Controls (teclado y mando reasignables), DB, Game (estado y guardado en 3 ranuras), Audio (buses, música contextual, Caja de Música con playlists desde carpetas) y Loader (transiciones con fundido de sueño).
  - **Mundo:** terreno clipmap con shader de capas y caminos de juntas brillantes, cielo nocturno y atmósfera.
- **Generador de mundo v1:** 2 km, ya superado por el diseño de 8 km.
- **Assets en producción (agentes):**
  - los 4 Soñadores, NPCs, enemigos y jefes;
  - naturaleza y props, hitos y la Luna Risueña;
  - toda la música, los ambientes, los efectos y las voces.
- **Texturas CC0 y fuentes** descargadas.

## Pendiente inmediato
1. El usuario crea el repo privado de GitHub y comparte las especificaciones de su PC.
2. El usuario instala UE 5.9, VS2022, Git LFS y la app de Claude, y abre una sesión local que lea `CLAUDE.md`.
3. Generador de mundo v2 a 8×8 km, con mapas de bioma para PCG y Landscape.
4. Colocación de los más de 330 puntos de interés con coordenadas (`data/pois.json`).
5. Guion: diálogos, misiones, lore, bestiario y descripciones (`data/`).
