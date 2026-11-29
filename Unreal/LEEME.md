# Proyecto Unreal de Duermevela

Esta carpeta contiene el proyecto de **Unreal Engine 5.9** (C++). Los assets fuente (modelos, audio, texturas, datos y terreno) viven fuera, en la raíz del repo, y se importan con scripts. Así `Content/` se puede regenerar siempre.

## Primer arranque (sesión local de Claude en el PC del usuario)
1. **Generar la solución de Visual Studio y compilar el editor.** Haz clic derecho en `Duermevela.uproject` y elige "Generate Visual Studio project files", o usa la línea de comandos:
   ```
   "<UE>\Engine\Build\BatchFiles\Build.bat" DuermevelaEditor Win64 Development -Project="<ruta>\Duermevela.uproject" -WaitMutex
   ```
2. **Importar los assets:**
   ```
   "<UE>\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "<ruta>\Duermevela.uproject" -run=pythonscript -script="Scripts/importar_assets.py" -unattended -nop4 -nosplash
   ```
3. **Terreno:**
   - Genera los datos con `python tools/terrain/world8k.py`, después `python tools/terrain/place_pois.py` y vuelve a ejecutar `world8k.py` para aplicar las explanadas.
   - Importa el terreno como Landscape con World Partition: `assets/world8k/height_8129.png`, con la escala y la Z de `assets/world8k/meta.json`.
   - Las capas de material están en `assets/world8k/capas/*.png`.
   - Los biomas están en `assets/world8k/biomas.png` y los lugares en `data/pois.json`.
4. **Verificación visual siempre:** lanza el juego con `-game` y saca capturas (`HighResShot 1920x1080`), o usa Movie Render Queue. **Revisa cada captura antes de dar algo por terminado.**

## Requisitos del PC
- UE 5.9 y Visual Studio 2022 (17.14 o superior) con "Desarrollo de juegos con C++", MSVC v143 y Windows 11 SDK.
- Git con LFS.
