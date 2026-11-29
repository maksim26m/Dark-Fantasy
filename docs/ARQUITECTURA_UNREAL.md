# Arquitectura técnica en Unreal Engine 5.9

Traducción del GDD a sistemas concretos. Todo el gameplay va en C++ (módulo `Duermevela`). Los Blueprints solo se usan para datos y ajustes visuales.

**Convenciones:**
- Prefijos de clase en español corto: `ADV` (actor) y `UDV` (objeto). Por ejemplo, `ADVSonador`.
- Comentarios en español.

## 1. Mundo
- **Un único mapa** `L_Duermevela` con **World Partition** (celdas de 256 m, carga a 768 m) y **Landscape** de 8129² a 1 m.
- **Material del terreno** `M_Terreno`, con 10 capas: hierba, hojarasca, roca, acantilado, adoquín, barro, grava, arena, nieve y coral.
  - **Adoquín:** las juntas emiten cian (`#7FE3FF`), en pulso lento, a partir de la altura de la textura.
  - **Hierba:** rocío con destellos de 4 puntas a menos de 30 m de la cámara.
  - **Gradación lunar:** desaturación ~0.62 y tinte índigo.
- **PCG por bioma:** un grafo por región, que lee la región en `biomas.png` (textura de datos) y la pendiente.
  - **Árboles, setas gigantes y rocas:** puntos de Poisson, con exclusión de caminos (spline) y explanadas.
  - **Hierba, flores y setas pequeñas:** instancias HISM con un shader de viento escalonado (12 Hz).
  - **Atrezzo por región:** juguetes en el Bosque de Juguetes, lápidas en el Cementerio, corales en el Arrecife…
- **Agua (plugin Water):**
  - el Lago de las Estrellas (nivel 38 m), la Ciénaga (9,2 m) y la Marisma (5,4 m);
  - los ríos, desde `rios.json` (splines con la altura del agua);
  - un material de agua propio: turquesa que brilla en la ciénaga y espejo estrellado en el lago.
- **Mar de Nubes:** plano de nubes volumétricas (nube heterogénea o material) a −180 m, más el **VolumetricCloud** del cielo.
- **Cielo:** `ADVCieloNocturno`, que agrupa:
  - **SkyAtmosphere** en modo noche y **SkyLight** en tiempo real;
  - una **DirectionalLight** de luna (`#BFD3FF`, 0,3–0,6 lux de aspecto, sombras virtuales);
  - **ExponentialHeightFog** con niebla volumétrica lavanda;
  - un material de cielo propio con estrellas, destellos y nubes.
  - La Luna Risueña es un actor real que sigue a la cámara a gran distancia: mira al jugador, parpadea y cambia de expresión con el progreso.
  - Los ojos del cielo son actores con su propio material.
- **Lugares:** `UDVSubsistemaLugares` (WorldSubsystem) lee `data/pois.json` y coloca actores según el tipo, a través de un `UDataTable` que asigna tipo → clase de actor. Los lugares únicos se colocan a mano después, en sus celdas.
- **Regiones:** `UDVSubsistemaRegiones` consulta `biomas.png` (cacheado en CPU) para saber la región actual. Al cambiar de región:
  - rótulo grande con fundido;
  - música y ambiente con crossfade;
  - color de niebla con interpolación de 4 s;
  - tabla de encuentros.

## 2. Jugador: los cuatro Soñadores
- `ADVSonador : ACharacter` es la base común. `UDVDatosSonador` (DataAsset) define por personaje:
  - tamaño de cápsula, velocidades, salto, gravedad y saltos extra;
  - vida, éter y defensa;
  - mallas de 3.ª y 1.ª persona;
  - habilidades, voz y sonidos de pasos.
- **Movilidad propia** (componentes):
  - `UDVPlaneo` (Peregrino): la capa planea con caída lenta y control. Se activa manteniendo saltar en el aire.
  - `UDVPasoDeFondo` (Caballero): en agua profunda se hunde y camina por el fondo. Usa un post-proceso submarino y audio filtrado.
  - `UDVGnomo`: doble salto, cápsula pequeña (cabe por madrigueras y puertas de gnomo con colisión propia), sigilo.
  - `UDVEscoba` (Bruja): montar y desmontar. Vuelo bajo a altura fija sobre el suelo o el agua, rápido y con inercia.
- **Cámara** `UDVCamara`:
  - **3.ª persona:** brazo con colisión, desplazamiento lateral leve y FOV del ajuste.
  - **1.ª persona:** viewmodel (`fp_*.glb`) en su propia capa de render y FOV.
  - Se cambia con la tecla V o en Ajustes, con un fundido corto.
  - Fijar objetivo suave o duro.
- **Entrada:** Enhanced Input con dos Mapping Contexts (exploración y menú), reasignables desde Ajustes y guardados en `UDVAjustes`. Iconos de mando según el dispositivo: Xbox, PlayStation o genérico.

## 3. Habilidades, atributos y estados (GAS)
- **Atributos** (`UDVAtributos`): Vida, VidaMax, Eter, EterMax, Defensa, MultDañoPociones y Velocidad.
- **Habilidades:**
  - Peregrino: `GA_Baston` (combo de 3), `GA_Chispa`, `GA_LuzDeLuna` y `GA_Rafaga`.
  - Caballero: `GA_Espada`, `GA_Bloqueo` y `GA_Embestida` (rompe muros con la etiqueta `Muro.Agrietado`).
  - Gnomo: `GA_Tirachinas`, `GA_Cascabel` y `GA_Sigilo`.
  - Bruja: `GA_Varita`, `GA_Ranita` y `GA_MalDeOjo`.
  - Comunes: `GA_LanzarPocion`, `GA_Beber`, `GA_Esquivar` (variante por personaje) y `GA_Bailar` (gesto que resuelve encuentros).
- **Estados** (`GameplayEffects` con etiquetas):
  - `Estado.Dormido`: ronca, burbujas Zzz, despierta al recibir daño.
  - `Estado.Congelado`, `Estado.Quemando` (quema zarzas), `Estado.Encogido` (escala 0,4, voz aguda, huye) y `Estado.Rana` (cambia la malla).
  - `Estado.Aturdido`, `Estado.Maldito` (×2 de daño de pociones), `Estado.Iluminado` y `Estado.Asustado`.
- **Naturalezas de enemigo:** sombra, hueso, hongo, duende, agua, fuego, constructo, bestia y espíritu. Una tabla `naturaleza × efecto` (desde `data/enemies.json`) dice qué reacción caprichosa se dispara.
- **Pociones** (`ADVPocionLanzada`): proyectil con arco y trayectoria visible al apuntar. Se rompe y crea un área de efecto, con Niagara y sonido.

## 4. Enemigos, encuentros y jefes
- `ADVEnemigo : ACharacter`, con datos de `enemies.json` (DataTable).
- **IA con StateTree:**
  - estados: patrulla, curiosidad, alerta, ataque, huida, aturdido y comportamiento especial (bailar, robar, seguir la procesión…);
  - **fichas de ataque** (`UDVSubsistemaCombate`): como máximo 2 atacan a la vez;
  - telegrafiado de 500–700 ms (y de 700–900 ms en ataques pesados de jefe).
- **Director de encuentros** (`UDVDirectorEncuentros`):
  - cada 45–90 s fuera de las zonas seguras tira dado con la probabilidad de la región (multiplicada por el ajuste);
  - aparece una pandilla fuera de la vista y la quita al alejarse;
  - las pandillas son `UDVDatosPandilla`: composición, comportamiento y solución ingeniosa.
- **Jefes:** `ADVJefe` con fases y mecánica ritual propia (`UDVRitual`): calderos, espejos, campanas, cajas de música, relojes y números de feria.

## 5. Progreso y sistemas de apoyo
- **Estado de la partida** (`UDVPartida : USaveGame`):
  - inventario, polvo de estrella, recetas, flags y misiones;
  - lugares descubiertos, velas encendidas, Brasas y bestiario;
  - lore, notas de la nana, rarezas, niebla del mapa, marcas, mejoras, amuletos y fase lunar;
  - 3 ranuras más autoguardado.
- **Velas de Vigilia** (`ADVVela`): encenderla guarda, cura y desbloquea el viaje rápido (fundido de sueño). Algunas tienen caldero.
- **Muerte:** "despiertas" en la última vela. El polvo de estrella se queda como gnomo-fantasma dormido (`ADVSuenoPerdido`) para recuperarlo.
- **Alquimia:** caldero con UI de ingredientes y minijuego de remover (ritmo), con recetas de `recipes.json`.
- **Diálogo** (`UDVDialogo`): lee `data/dialogues/*.json` (nodos, opciones, condiciones y efectos), con texto letra a letra y voces "gibberish" con pitch por personaje.
- **Misiones:** `UDVSubsistemaMisiones`, con datos de `quests.json` y diario en 2.ª persona.
- **Fases lunares:** 8 fases de unos 6 min. Algunos lugares solo aparecen con luna llena o nueva.

## 6. Interfaz (CommonUI, navegable con mando)
- **Título en 3D:** el Claro de noche con la Luna Risueña, travelling lento y fundidos entre vistas del reino.
  - Si no tocas nada, la luna abre un ojo.
  - Opciones: Continuar, Nueva partida, Cargar, Ajustes, Caja de Música, Créditos y Salir.
- **Selección de Soñador:** diorama con los 4 personajes, cada uno con su pose y su ficha.
- **Grimorio** (pausa): Inventario, Alquimia, Mapa (pergamino con niebla y sellos), Diario, Bestiario, Lore, Rarezas, Caja de Música y Ajustes.
- **HUD mínimo:** vela-vida, cristal-éter y poción seleccionada; solo en combate o al cambiar.
- **Pantallas de carga** con citas de `quotes.json`.
- **Muerte:** la vela se apaga y aparece «Duermes…».
- **Ajustes:** todos los del GDD, incluidos 1.ª/3.ª persona, animación stop-motion/fluida, presets gráficos, Lumen on/off, TSR/FSR/DLSS, volúmenes por canal y modo de música.

## 7. Caja de Música (playlists del jugador)
- **Carga en tiempo de ejecución:** se necesita el plugin **RuntimeAudioImporter** (gratuito, MIT, de GitHub o Fab) para leer mp3, ogg, wav y flac desde disco.
- **Carpetas que se leen:** `<juego>/musica/` y `%APPDATA%/Duermevela/musica/`. Cada subcarpeta es una playlist.
- **Funciones:** playlists, aleatorio, repetir, siguiente y anterior, y un aviso "Ahora suena…".
- **Modos:** banda sonora, playlist o mezcla (en mezcla, los jefes usan la banda sonora).
- **Banda sonora del juego:** está en `assets/audio/music`.

## 8. Animación "dark fantasy"
- **AnimInstance propio** (`UDVAnimSonador`): pose procedural (paseo, respiración, mirada e inclinación) evaluada a **12 Hz** con pose mantenida (stop-motion), mientras la cápsula y la cámara van a 60+ fps.
  - Los enemigos inquietantes van a 8 Hz.
  - Ajuste "Fluida" para quien prefiera la animación suave.
- **Movimiento secundario:** cadenas `cape.*`, `hat.*`, `beard.*` y `hair.*` con resortes de segundo orden (f, ζ, r), muestreados al mismo ritmo escalonado.
- **Squash & stretch** del 5–15 % en aterrizajes, lanzamientos y setas.
- **Entorno vivo:** hierba, flores, faroles y humo también escalonados a 12 Hz.

## 9. Rendimiento
- **Objetivo:** 1080p a 60 fps en preset Medio con RTX 2070.
- **Nanite** en rocas, hitos y troncos. Lumen con preset por calidad. Sombras virtuales.
- **HLOD** de World Partition para las regiones lejanas, y **visibilidad por distancia** en el atrezzo pequeño.
- **Escalado:** TSR, más FSR o DLSS si están disponibles.
